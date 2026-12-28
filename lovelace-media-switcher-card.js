// media-switcher-card
// One built-in media player card that switches between several media_player
// entities by rules, instead of stacking one card per player with conditional
// rules and card_mod. It hosts Home Assistant's own `media-control` card, so
// artwork-free playback controls, the progress bar and the media browser stay
// native, and it adds a few things the native card has no options for: power,
// a source picker and volume buttons drawn by this card, and the artwork.
//
//   type: custom:media-switcher-card
//   defaults:                          # for every player that doesn't set its own
//     artwork: right
//   players:                           # first player whose rules match wins
//     - entity: media_player.living_room_appletv
//       when: { state_not: "off" }
//       artwork: full
//     - entity: media_player.spotify
//       when: { attribute: source, state: [Living Room Group] }
//       power: false
//     - entity: media_player.living_room_alexa    # no "when": the fallback
//       power: false
//       artwork: none
//
// Rules (`when`, one condition or a list that must all match):
//   entity       # defaults to the player itself
//   attribute    # compare this attribute instead of the state
//   state        # a value or a list; matches when any equals
//   state_not    # a value or a list; matches when none equals
//
// Player options (also allowed under `defaults`):
//   name                       # the title in the card header
//   icon                       # not used by this card; the tile uses it
//   artwork: right             # right | full | none
//   power: auto                # auto/true: only when the player supports it, false: never
//   source: auto               # the source picker (needs a source list)
//   volume: auto               # volume - and + buttons
//   browse: auto               # false hides the native browse button
//   more_info: true            # the three dots; false hides them
// Card options:
//   transparent: false         # true removes the card background
//   width / height             # px or a CSS length; a height clips, never scrolls
//
// Theme variable: --media-switcher-card-scrim (the overlay for artwork: full).
// The card itself is a normal ha-card, so the theme's card styling applies.

const FEATURE = { VOLUME_SET: 4, TURN_ON: 128, TURN_OFF: 256, VOLUME_STEP: 1024, SELECT_SOURCE: 2048 };
const NO_ART = ["off", "unavailable", "unknown"];
const ENTITY_ID = /^[a-z0-9_]+\.[a-z0-9_]+$/;
const ARTWORK = ["right", "full", "none"];
const OPTION_KEYS = ["name", "icon", "artwork", "power", "source", "volume", "browse", "more_info"];
const CSS_LENGTH = /^-?(?:\d+\.?\d*|\.\d+)(?:px|rem|em|%|vh|vw|dvh|svh|lvh|vmin|vmax)$/;

function cssSize(value, name) {
  if (value === undefined || value === null || value === "") return null;
  const bad = () =>
    new Error(`media-switcher-card: '${name}' must be a number of pixels or a CSS length such as 120, "50%" or "calc(100% - 20px)".`);
  if (typeof value === "number") {
    if (!(value > 0) || !Number.isFinite(value)) throw bad();
    return `${value}px`;
  }
  if (typeof value !== "string") throw bad();
  const t = value.trim();
  if (/^(?:\d+\.?\d*|\.\d+)$/.test(t)) {
    if (!(Number(t) > 0)) throw bad();
    return `${Number(t)}px`;
  }
  if (CSS_LENGTH.test(t) && parseFloat(t) > 0) return t;
  if (t === "auto") return t;
  if (/^(?:calc|var|min|max|clamp)\(.+\)$/.test(t)) return t;
  throw bad();
}

function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

const supports = (st, f) => !!st && ((Number(st.attributes.supported_features) || 0) & f) !== 0;

function tri(v, where) {
  if (v === undefined || v === null) return undefined;
  if (v === true || v === "auto") return true;
  if (v === false) return false;
  throw new Error(`media-switcher-card: ${where} must be true, false or auto.`);
}

function list(v) {
  return Array.isArray(v) ? v : [v];
}

function normalizeConditions(when, own, where) {
  if (when === undefined || when === null) return [];
  const conds = Array.isArray(when) ? when : [when];
  return conds.map((c, i) => {
    if (!c || typeof c !== "object" || Array.isArray(c)) throw new Error(`media-switcher-card: ${where} rule ${i + 1} must be an object.`);
    const entity = c.entity === undefined ? own : c.entity;
    if (typeof entity !== "string" || !ENTITY_ID.test(entity)) throw new Error(`media-switcher-card: ${where} rule ${i + 1} has an invalid 'entity'.`);
    const hasState = c.state !== undefined && c.state !== null;
    const hasNot = c.state_not !== undefined && c.state_not !== null;
    if (!hasState && !hasNot) throw new Error(`media-switcher-card: ${where} rule ${i + 1} needs 'state' or 'state_not'.`);
    if (c.attribute !== undefined && (typeof c.attribute !== "string" || !c.attribute)) {
      throw new Error(`media-switcher-card: ${where} rule ${i + 1}: 'attribute' must be a name.`);
    }
    return {
      entity,
      attribute: c.attribute,
      state: hasState ? list(c.state).map(String) : undefined,
      state_not: hasNot ? list(c.state_not).map(String) : undefined,
    };
  });
}

function normalizeOptions(o, where) {
  const out = {};
  if (o.name !== undefined && o.name !== null) out.name = String(o.name);
  if (o.icon !== undefined && o.icon !== null) out.icon = String(o.icon);
  if (o.artwork !== undefined && o.artwork !== null) {
    if (!ARTWORK.includes(o.artwork)) throw new Error(`media-switcher-card: ${where} 'artwork' must be right, full or none.`);
    out.artwork = o.artwork;
  }
  for (const k of ["power", "source", "volume", "browse"]) {
    const v = tri(o[k], `${where} '${k}'`);
    if (v !== undefined) out[k] = v;
  }
  if (o.more_info !== undefined && o.more_info !== null) {
    if (typeof o.more_info !== "boolean") throw new Error(`media-switcher-card: ${where} 'more_info' must be true or false.`);
    out.more_info = o.more_info;
  }
  return out;
}

function normalize(config) {
  if (!config || typeof config !== "object") throw new Error("media-switcher-card: invalid configuration.");
  if (!Array.isArray(config.players) || !config.players.length) {
    throw new Error("media-switcher-card: 'players' must be a list with at least one media player.");
  }
  const defaults = normalizeOptions(config.defaults || {}, "'defaults'");
  const players = config.players.map((entry, i) => {
    const p = typeof entry === "string" ? { entity: entry } : entry;
    const where = `player ${i + 1}`;
    if (!p || typeof p !== "object" || typeof p.entity !== "string" || !/^media_player\.[a-z0-9_]+$/.test(p.entity)) {
      throw new Error(`media-switcher-card: ${where} needs a 'entity' that is a media_player.`);
    }
    const own = normalizeOptions(p, where);
    const merged = { artwork: "right", power: true, source: true, volume: true, browse: true, more_info: true, ...defaults, ...own };
    return { entity: p.entity, ...merged, when: normalizeConditions(p.when, p.entity, where) };
  });
  return {
    players,
    transparent: config.transparent === true,
    width: cssSize(config.width, "width"),
    height: cssSize(config.height, "height"),
  };
}

class MediaSwitcherCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._active = -2;
    this._inner = null;
    this._loading = false;
    this._menuOpen = false;
    this._onDocDown = (e) => {
      if (!this._menuOpen) return;
      const path = e.composedPath ? e.composedPath() : [];
      const ui = this.shadowRoot.querySelector(".ui");
      if (ui && !path.includes(ui)) this._closeMenu();
    };
    this.shadowRoot.addEventListener("click", (e) => this._click(e));
    this.shadowRoot.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && this._menuOpen) this._closeMenu();
    });
  }

  static getStubConfig(hass) {
    const id = hass && Object.keys(hass.states).find((e) => e.startsWith("media_player."));
    return { players: [{ entity: id || "media_player.example" }] };
  }

  setConfig(config) {
    this._config = normalize(config);
    this._active = -2;
    this._closeMenu();
    this._render();
    if (this._hass) this.hass = this._hass;
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._config) return;
    const i = this._pick();
    if (i !== this._active) {
      this._active = i;
      this._switch();
    }
    if (this._inner) this._inner.hass = hass;
    this._sync();
  }

  get hass() {
    return this._hass;
  }

  getCardSize() {
    return 3;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }

  disconnectedCallback() {
    document.removeEventListener("pointerdown", this._onDocDown, true);
    if (this._ro) this._ro.disconnect();
    this._ro = null;
  }

  connectedCallback() {
    if (this._menuOpen) document.addEventListener("pointerdown", this._onDocDown, true);
    this._observe();
  }

  // ------------------------------------------------------------------- rules
  _matches(c) {
    const st = this._hass && this._hass.states[c.entity];
    let actual;
    if (st) actual = c.attribute ? st.attributes[c.attribute] : st.state;
    if (c.state && !(actual !== undefined && c.state.includes(String(actual)))) return false;
    if (c.state_not && actual !== undefined && c.state_not.includes(String(actual))) return false;
    return true;
  }

  _pick() {
    const players = this._config.players;
    for (let i = 0; i < players.length; i += 1) {
      if (players[i].when.every((c) => this._matches(c))) return i;
    }
    return -1;
  }

  _player() {
    return this._config && this._active >= 0 ? this._config.players[this._active] : null;
  }

  _state(p) {
    return p && this._hass ? this._hass.states[p.entity] : undefined;
  }

  // --------------------------------------------------------------------- DOM
  _render() {
    const c = this._config;
    const chrome = c.transparent
      ? "background:transparent;box-shadow:none;border:none;backdrop-filter:none;-webkit-backdrop-filter:none;"
      : "";
    const sized = c.height ? "100%" : "auto";
    this.shadowRoot.innerHTML = `
      <style>
        :host{display:block}
        ha-card{${chrome}display:block;position:relative;box-sizing:border-box;overflow:hidden;${c.width ? `width:${c.width};max-width:100%;` : ""}${c.height ? `height:${c.height};` : ""}--msc-bg:var(--ha-card-background, var(--card-background-color, #1c1c1c))}
        .art{position:absolute;inset:0;pointer-events:none;opacity:0;transition:opacity .6s}
        .art.on{opacity:1}
        .art.none{display:none}
        .img{position:absolute;top:0;bottom:0;right:0;background-size:cover;background-position:center;background-repeat:no-repeat}
        .art.right .img{height:100%;aspect-ratio:1/1;max-width:70%;-webkit-mask-image:linear-gradient(to right,transparent,#000 70%);mask-image:linear-gradient(to right,transparent,#000 70%)}
        .art.full .img{left:0}
        .art.full::after{content:"";position:absolute;inset:0;background:var(--media-switcher-card-scrim, linear-gradient(to right,color-mix(in srgb,var(--msc-bg) 88%,transparent),color-mix(in srgb,var(--msc-bg) 50%,transparent)))}
        .inner{position:relative;z-index:1;display:block;height:${sized}}
        .inner>*{display:block;height:${sized}}
        .ui{position:absolute;top:8px;right:8px;z-index:3;display:flex;align-items:center}
        .ui[hidden],.vol[hidden],[hidden]{display:none!important}
        .ib{all:unset;box-sizing:border-box;width:40px;height:40px;display:flex;align-items:center;justify-content:center;border-radius:50%;cursor:pointer;color:var(--primary-text-color);--mdc-icon-size:24px;-webkit-tap-highlight-color:transparent}
        .ib:hover{background:rgba(var(--rgb-primary-text-color,127,127,127),.12)}
        .ib:focus-visible{outline:2px solid var(--primary-color)}
        .ib[disabled]{opacity:.4;pointer-events:none}
        .menu{position:absolute;top:44px;right:0;min-width:180px;max-width:70vw;max-height:260px;overflow:auto;padding:6px 0;border-radius:12px;background:var(--msc-bg);color:var(--primary-text-color);box-shadow:0 4px 18px rgba(0,0,0,.45);z-index:5}
        .mi{all:unset;box-sizing:border-box;display:block;width:100%;padding:10px 16px;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
        .mi:hover{background:rgba(var(--rgb-primary-text-color,127,127,127),.12)}
        .mi.sel{color:var(--primary-color);font-weight:500}
        .vol{position:absolute;z-index:3;display:flex;align-items:center}
      </style>
      <ha-card>
        <div class="art none"><div class="img"></div></div>
        <div class="inner"></div>
        <div class="ui" hidden>
          <button class="ib src" data-act="source" aria-label="Source" aria-haspopup="true" hidden><ha-icon icon="mdi:chevron-down"></ha-icon></button>
          <button class="ib pwr" data-act="power" aria-label="Power" hidden><ha-icon icon="mdi:power"></ha-icon></button>
          <button class="ib more" data-act="more" aria-label="More info" hidden><ha-icon icon="mdi:dots-vertical"></ha-icon></button>
          <div class="menu" role="menu" hidden></div>
        </div>
        <div class="vol" hidden>
          <button class="ib" data-act="vol-down" aria-label="Volume down"><ha-icon icon="mdi:volume-minus"></ha-icon></button>
          <button class="ib" data-act="vol-up" aria-label="Volume up"><ha-icon icon="mdi:volume-plus"></ha-icon></button>
        </div>
      </ha-card>`;
    this._card = this.shadowRoot.querySelector("ha-card");
    if (this._inner) this.shadowRoot.querySelector(".inner").appendChild(this._inner);
    this._observe();
  }

  _observe() {
    if (this._ro || typeof ResizeObserver === "undefined" || !this._card) return;
    this._ro = new ResizeObserver(() => this._placeVolume());
    this._ro.observe(this._card);
  }

  // ----------------------------------------------------------- inner (native)
  _switch() {
    const p = this._player();
    this.style.display = p ? "" : "none";
    if (!p) return;
    this._closeMenu();
    const cfg = { type: "media-control", entity: p.entity };
    if (p.name) cfg.name = p.name;
    if (!this._inner) {
      this._createInner(cfg);
      return;
    }
    try {
      this._inner.setConfig(cfg);
    } catch (e) {
      /* the native card reports its own errors */
    }
    this._applyInnerCss();
  }

  async _createInner(cfg) {
    if (this._loading) return;
    this._loading = true;
    try {
      let el;
      if (window.loadCardHelpers) {
        const helpers = await window.loadCardHelpers();
        el = helpers.createCardElement(cfg);
      } else {
        el = document.createElement("hui-media-control-card");
        el.setConfig(cfg);
      }
      this._inner = el;
      if (this._hass) el.hass = this._hass;
      this.shadowRoot.querySelector(".inner").appendChild(el);
      // The card may have switched while the helpers loaded.
      const p = this._player();
      if (p && p.entity !== cfg.entity) {
        const next = { type: "media-control", entity: p.entity };
        if (p.name) next.name = p.name;
        el.setConfig(next);
      }
      this._applyInnerCssWhenReady();
    } catch (e) {
      console.error("media-switcher-card: could not create the media player card.", e);
    } finally {
      this._loading = false;
    }
  }

  // `!important` on every declaration: the native card sets its colours inline.
  _innerCss(p) {
    const rules = [
      ".background{display:none!important}",
      "ha-card{background:none!important;box-shadow:none!important;border:none!important;backdrop-filter:none!important;-webkit-backdrop-filter:none!important;border-radius:0!important}",
      ".player{color:var(--primary-text-color)!important}",
      "ha-icon-button,.title,.secondary,.top-info,.media-info,hui-marquee{color:var(--primary-text-color)!important}",
      '.more-info,ha-icon-button[action="turn_on"],ha-icon-button[action="turn_off"]{display:none!important}',
    ];
    if (p && p.browse === false) rules.push(".browse-media{display:none!important}");
    return rules.join("\n");
  }

  _applyInnerCss() {
    const root = this._inner && this._inner.shadowRoot;
    if (!root) return false;
    let s = root.querySelector("style[data-media-switcher]");
    if (!s) {
      s = document.createElement("style");
      s.setAttribute("data-media-switcher", "");
      root.appendChild(s);
    }
    const css = this._innerCss(this._player());
    if (s.textContent !== css) s.textContent = css;
    return true;
  }

  _applyInnerCssWhenReady() {
    const attempt = (n) => {
      if (!this._inner || this._applyInnerCss() || n > 600) return;
      requestAnimationFrame(() => attempt(n + 1));
    };
    attempt(0);
  }

  // -------------------------------------------------------------------- sync
  _sync() {
    const p = this._player();
    if (!p || !this._card) return;
    const st = this._state(p);
    this._applyInnerCss() || this._applyInnerCssWhenReady();
    const q = (s) => this.shadowRoot.querySelector(s);

    // artwork
    const art = q(".art");
    const pic = st && (st.attributes.entity_picture_local || st.attributes.entity_picture);
    const show = p.artwork !== "none" && !!pic && !NO_ART.includes(st.state);
    const url = show ? (this._hass.hassUrl ? this._hass.hassUrl(pic) : pic) : "";
    q(".img").style.backgroundImage = show ? `url("${String(url).replace(/"/g, "%22")}")` : "";
    art.className = `art ${p.artwork}${show ? " on" : ""}`;

    // power, source, more-info
    const powerOk = p.power !== false && supports(st, FEATURE.TURN_ON | FEATURE.TURN_OFF);
    const pwr = q(".pwr");
    pwr.hidden = !powerOk;
    pwr.disabled = !st || st.state === "unavailable";
    const sources = st && Array.isArray(st.attributes.source_list) ? st.attributes.source_list : [];
    q(".src").hidden = !(p.source !== false && supports(st, FEATURE.SELECT_SOURCE) && sources.length);
    q(".more").hidden = p.more_info === false;
    const ui = q(".ui");
    ui.hidden = !!([...ui.querySelectorAll(".ib")].every((b) => b.hidden));
    if (q(".src").hidden) this._closeMenu();
    if (this._menuOpen) this._fillMenu();

    // volume
    const volumeOk =
      p.volume !== false && !!st && !NO_ART.includes(st.state) && (supports(st, FEATURE.VOLUME_STEP) || supports(st, FEATURE.VOLUME_SET));
    q(".vol").hidden = !volumeOk;
    this._placeVolume();
    const done = this._inner && this._inner.updateComplete;
    if (done && done.then) done.then(() => requestAnimationFrame(() => this._placeVolume()));
  }

  // The volume buttons sit on the row of the native transport controls, just
  // after them. When the native row is not found they fall back to the bottom.
  _placeVolume() {
    const vol = this.shadowRoot.querySelector(".vol");
    if (!vol || vol.hidden || !this._card) return;
    const root = this._inner && this._inner.shadowRoot;
    const start = root && root.querySelector(".controls .start");
    const card = this._card.getBoundingClientRect();
    if (start) {
      const r = start.getBoundingClientRect();
      vol.style.left = `${Math.round(r.right - card.left + 4)}px`;
      vol.style.right = "auto";
      vol.style.top = `${Math.round(r.top - card.top + r.height / 2)}px`;
      vol.style.bottom = "auto";
      vol.style.transform = "translateY(-50%)";
    } else {
      vol.style.left = "auto";
      vol.style.right = "12px";
      vol.style.top = "auto";
      vol.style.bottom = "12px";
      vol.style.transform = "none";
    }
  }

  // ------------------------------------------------------------------ menu
  _fillMenu() {
    const p = this._player();
    const st = this._state(p);
    const menu = this.shadowRoot.querySelector(".menu");
    const sources = st && Array.isArray(st.attributes.source_list) ? st.attributes.source_list : [];
    const current = st ? st.attributes.source : undefined;
    menu.innerHTML = sources
      .map((s) => `<button class="mi${s === current ? " sel" : ""}" role="menuitem" data-source="${esc(s)}">${esc(s)}</button>`)
      .join("");
  }

  _openMenu() {
    this._menuOpen = true;
    this._fillMenu();
    this.shadowRoot.querySelector(".menu").hidden = false;
    document.addEventListener("pointerdown", this._onDocDown, true);
  }

  _closeMenu() {
    this._menuOpen = false;
    document.removeEventListener("pointerdown", this._onDocDown, true);
    const m = this.shadowRoot && this.shadowRoot.querySelector(".menu");
    if (m) m.hidden = true;
  }

  // ----------------------------------------------------------------- actions
  _click(e) {
    const item = e.target.closest("[data-source]");
    const btn = e.target.closest("[data-act]");
    const p = this._player();
    if (!p || !this._hass) return;
    const st = this._state(p);
    if (item) {
      this._hass.callService("media_player", "select_source", { entity_id: p.entity, source: item.dataset.source });
      this._closeMenu();
      return;
    }
    if (!btn) return;
    const act = btn.dataset.act;
    if (act === "source") {
      if (this._menuOpen) this._closeMenu();
      else this._openMenu();
    } else if (act === "power") {
      this._hass.callService("media_player", st && st.state === "off" ? "turn_on" : "turn_off", { entity_id: p.entity });
    } else if (act === "more") {
      this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: p.entity } }));
    } else if (act === "vol-up" || act === "vol-down") {
      const up = act === "vol-up";
      if (supports(st, FEATURE.VOLUME_STEP)) {
        this._hass.callService("media_player", up ? "volume_up" : "volume_down", { entity_id: p.entity });
      } else if (supports(st, FEATURE.VOLUME_SET)) {
        const now = Number(st.attributes.volume_level);
        const level = Math.min(1, Math.max(0, (Number.isFinite(now) ? now : 0) + (up ? 0.05 : -0.05)));
        this._hass.callService("media_player", "volume_set", { entity_id: p.entity, volume_level: Math.round(level * 100) / 100 });
      }
    }
  }
}

if (!customElements.get("media-switcher-card")) customElements.define("media-switcher-card", MediaSwitcherCard);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "media-switcher-card",
  name: "Media Switcher Card",
  description: "One media player card that switches between several media players by rules.",
});
