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
//     artwork: material
//   players:                           # first player whose rules match wins
//     - entity: media_player.living_room_appletv
//       when: { state_not: "off" }
//       artwork: cover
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
//   artwork: material          # none | cover | material | full_cover
//                              #   cover: fills the card at its normal height
//                              #   material: artwork on the right, the card takes its colour
//                              #   full_cover: the card grows to show the whole artwork
//   power: auto                # auto/true: only when the player supports it, false: never
//   source: auto               # the source picker (needs a source list)
//   scrim: 0.6                 # 0-1, how dark the gradient at the bottom of cover/full_cover artwork is
//   volume: auto               # volume - and + buttons
//   browse: auto               # false hides the native browse button
//   more_info: true            # the three dots; false hides them
// Card options:
//   transparent: false         # true removes the card background
//   switcher: false            # true replaces the three dots with a player menu
//   swipe: false               # swipe sideways to change player (wraps around); true, or a CSS media query
//                              # such as "(pointer: coarse)" to swipe only where it matches. While swipe is
//                              # active the switch button is hidden
//   swipe_direction: both      # both, left (finger moves left: the next player) or right (the previous one)
//   conditions: []             # [{condition: screen, min_width / max_width / media_query, options: {swipe, swipe_direction}}]
//   dots: false                # one dot per player just below the card (the card's own size does not change)
//   width / height             # px or a CSS length; a height clips, never scrolls
//   margin                     # px or 1-4 lengths, negatives allowed: `0 -16px 0 0` bleeds 16px to the right
//
// The visual editor covers every option above.
//
// Theme variable: --media-switcher-card-scrim (the gradient over cover and full_cover artwork).
// The card itself is a normal ha-card, so the theme's card styling applies.

const FEATURE = { VOLUME_SET: 4, VOLUME_MUTE: 8, TURN_ON: 128, TURN_OFF: 256, VOLUME_STEP: 1024, SELECT_SOURCE: 2048 };
const NO_ART = ["off", "unavailable", "unknown"];
const ENTITY_ID = /^[a-z0-9_]+\.[a-z0-9_]+$/;
const ARTWORK = ["none", "cover", "material", "full_cover"];
const OPTION_KEYS = ["name", "icon", "artwork", "power", "source", "volume", "browse", "more_info", "scrim"];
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

// A CSS margin: a number of pixels, or one to four lengths (negative allowed),
// or a single calc()/var(). Written like `0 -16px 0 0`.
function cssMargin(value) {
  if (value === undefined || value === null || value === "") return null;
  const bad = () => new Error("media-switcher-card: 'margin' must be a number of pixels or one to four lengths such as \"0 -16px 0 0\".");
  if (typeof value === "number") {
    if (!Number.isFinite(value)) throw bad();
    return `${value}px`;
  }
  if (typeof value !== "string") throw bad();
  const t = value.trim();
  if (/^(?:calc|var|min|max|clamp)\(.+\)$/.test(t)) return t;
  const parts = t.split(/\s+/);
  if (parts.length > 4) throw bad();
  return parts
    .map((p) => {
      if (/^-?(?:\d+\.?\d*|\.\d+)$/.test(p)) return `${Number(p)}${Number(p) === 0 ? "" : "px"}`;
      if (/^-?(?:\d+\.?\d*|\.\d+)(?:px|rem|em|%|vh|vw|dvh|svh|lvh|vmin|vmax)$/.test(p)) return p;
      throw bad();
    })
    .join(" ");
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
    if (!ARTWORK.includes(o.artwork)) throw new Error(`media-switcher-card: ${where} 'artwork' must be none, cover, material or full_cover.`);
    out.artwork = o.artwork;
  }
  if (o.scrim !== undefined && o.scrim !== null) {
    if (typeof o.scrim !== "number" || !(o.scrim >= 0 && o.scrim <= 1)) throw new Error(`media-switcher-card: ${where} 'scrim' must be a number from 0 to 1.`);
    out.scrim = o.scrim;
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

// Zones: volume rows for several other players, shown under the player while a rule matches.
function globRegex(glob) {
  return new RegExp(`^${glob.replace(/[.+^${}()|[\]\\]/g, "\\$&").replace(/\*/g, ".*").replace(/\?/g, ".")}$`);
}

function entityGlobs(v, where) {
  if (v === undefined || v === null) return [];
  return list(v).map((e) => {
    const g = typeof e === "string" ? e : e && typeof e === "object" ? e.entity_id : undefined;
    if (typeof g !== "string" || !/^media_player\.[a-z0-9_*?]+$/.test(g)) {
      throw new Error(`media-switcher-card: ${where} must name media players, for example media_player.*_alexa.`);
    }
    return g;
  });
}

const NAME_TYPES = ["entity", "device", "area", "floor", "text"];

// Composable names, like Home Assistant's own: a type or a list of types joined by spaces.
function normalizeNameParts(v, where) {
  if (v === undefined || v === null) return null;
  const parts = list(v);
  const bad = `media-switcher-card: ${where} zones 'name' must be a list of parts like {type: area}, with type entity, device, area, floor or text (text needs a 'text').`;
  if (!parts.length) throw new Error(bad);
  return parts.map((p) => {
    if (!p || typeof p !== "object" || !NAME_TYPES.includes(p.type)) throw new Error(bad);
    if (p.type === "text" && typeof p.text !== "string") throw new Error(bad);
    return p.type === "text" ? { type: "text", text: p.text } : { type: p.type };
  });
}

function composeName(hass, id, parts) {
  const st = hass.states[id];
  const friendly = (st && st.attributes.friendly_name) || id;
  if (!parts) return friendly;
  const reg = (hass.entities || {})[id] || {};
  const dev = (hass.devices || {})[reg.device_id] || {};
  const devName = dev.name_by_user || dev.name || "";
  const area = (hass.areas || {})[reg.area_id || dev.area_id] || {};
  const floor = (hass.floors || {})[area.floor_id] || {};
  const out = parts.map((p) => {
    if (p.type === "text") return p.text;
    if (p.type === "device") return devName;
    if (p.type === "area") return area.name || "";
    if (p.type === "floor") return floor.name || "";
    // entity: its own name, without the device name in front
    if (reg.name) return reg.name;
    if (devName && friendly === devName) return "";
    return devName && friendly.startsWith(devName + " ") ? friendly.slice(devName.length + 1) : friendly;
  });
  return out.filter((s) => s !== "").join(" ") || friendly;
}

function normalizeZones(z, own, where) {
  if (z === undefined || z === null || z === false) return null;
  if (typeof z !== "object" || Array.isArray(z)) throw new Error(`media-switcher-card: ${where} 'zones' must be an object.`);
  const entities = entityGlobs(z.entities, `${where} zones 'entities'`);
  const f = z.filter === undefined || z.filter === null ? {} : z.filter;
  if (typeof f !== "object" || Array.isArray(f)) throw new Error(`media-switcher-card: ${where} zones 'filter' must have 'include' and 'exclude'.`);
  const include = entityGlobs(f.include, `${where} zones filter 'include'`);
  const exclude = entityGlobs(f.exclude, `${where} zones filter 'exclude'`);
  if (!entities.length && !include.length) throw new Error(`media-switcher-card: ${where} zones needs 'entities' or a filter with 'include'.`);
  for (const k of ["mute", "power"]) {
    if (z[k] !== undefined && typeof z[k] !== "boolean") throw new Error(`media-switcher-card: ${where} zones '${k}' must be true or false.`);
  }
  if (z.duration !== undefined && z.duration !== null && (typeof z.duration !== "number" || !(z.duration >= 0))) {
    throw new Error(`media-switcher-card: ${where} zones 'duration' must be a number of milliseconds, 0 or more.`);
  }
  return {
    duration: typeof z.duration === "number" ? z.duration : undefined,
    name: normalizeNameParts(z.name, where),
    entities,
    include: include.map(globRegex),
    exclude: exclude.map(globRegex),
    mute: z.mute !== false,
    power: z.power !== false,
    when: normalizeConditions(z.when, own, `${where} zones`),
  };
}

function normalizeSwipe(v) {
  if (v === undefined || v === null || v === false) return false;
  if (v === true) return true;
  if (typeof v === "string" && v.trim()) return v.trim();
  throw new Error("media-switcher-card: 'swipe' must be true, false or a CSS media query such as \"(pointer: coarse)\".");
}

const SWIPE_DIRECTIONS = ["both", "left", "right"];

function normalizeDirection(v, where) {
  if (v === undefined || v === null) return "both";
  if (!SWIPE_DIRECTIONS.includes(v)) throw new Error(`media-switcher-card: ${where}'swipe_direction' must be one of ${SWIPE_DIRECTIONS.join(", ")}.`);
  return v;
}

function swipeLength(v, where, key) {
  if (typeof v === "number" && isFinite(v)) return `${v}px`;
  if (typeof v === "string" && /^\s*\d+(\.\d+)?\s*(px|em|rem)?\s*$/.test(v)) return /[a-z]/i.test(v) ? v.trim() : `${v.trim()}px`;
  throw new Error(`media-switcher-card: ${where}: '${key}' must be a number of pixels or a CSS length.`);
}

// `conditions`: [{condition: screen, min_width / max_width / media_query, options: {swipe, swipe_direction}}]
function normalizeConditions2(raw) {
  if (raw === undefined || raw === null) return [];
  if (!Array.isArray(raw)) throw new Error("media-switcher-card: 'conditions' must be a list.");
  return raw.map((c, i) => {
    const where = `Condition ${i + 1}`;
    if (!c || typeof c !== "object" || Array.isArray(c) || c.condition !== "screen") throw new Error(`media-switcher-card: ${where} needs 'condition: screen'.`);
    const parts = [];
    for (const k of ["min_width", "max_width"]) {
      if (c[k] !== undefined && c[k] !== null) parts.push(`(${k.replace("_", "-")}: ${swipeLength(c[k], where, k)})`);
    }
    if (c.media_query) parts.push(String(c.media_query));
    if (!parts.length) throw new Error(`media-switcher-card: ${where} needs 'min_width', 'max_width' or 'media_query'.`);
    const o = c.options;
    if (!o || typeof o !== "object" || Array.isArray(o) || !Object.keys(o).length) throw new Error(`media-switcher-card: ${where} needs 'options'.`);
    const options = {};
    for (const k of Object.keys(o)) {
      if (k === "swipe") options.swipe = normalizeSwipe(o.swipe);
      else if (k === "swipe_direction") options.swipe_direction = normalizeDirection(o.swipe_direction, `${where}: `);
      else throw new Error(`media-switcher-card: ${where}: '${k}' cannot be set by a condition (options: swipe, swipe_direction).`);
    }
    return { query: parts.join(" and "), options };
  });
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
    const merged = { artwork: "material", scrim: 0.6, power: true, source: true, volume: true, browse: true, more_info: true, ...defaults, ...own };
    return { entity: p.entity, ...merged, when: normalizeConditions(p.when, p.entity, where), zones: normalizeZones(p.zones, p.entity, where) };
  });
  return {
    players,
    transparent: config.transparent === true,
    switcher: config.switcher === true,
    swipe: normalizeSwipe(config.swipe),
    swipe_direction: normalizeDirection(config.swipe_direction, ""),
    conditions: normalizeConditions2(config.conditions),
    dots: config.dots === true,
    width: cssSize(config.width, "width"),
    height: cssSize(config.height, "height"),
    margin: cssMargin(config.margin),
  };
}

// The artwork's colours, picked the way Home Assistant's own media card does
// (and mini-media-player): reduce the picture to 16 colours (median cut), take
// the most common as the background, then the next most common one that has
// enough contrast with it as the text colour (a close shade of a colour that
// fails is tried too), else white or black.
const CONTRAST_RATIO = 4.5;
const SIMILAR = 150;

function palette(data, count = 16) {
  const px = [];
  for (let i = 0; i < data.length; i += 4) px.push([data[i], data[i + 1], data[i + 2]]);
  const range = (box) => {
    const r = [0, 1, 2].map((c) => {
      let lo = 255;
      let hi = 0;
      for (const p of box) {
        if (p[c] < lo) lo = p[c];
        if (p[c] > hi) hi = p[c];
      }
      return hi - lo;
    });
    const big = Math.max(...r);
    return { big, channel: r.indexOf(big) };
  };
  let boxes = [px];
  while (boxes.length < count) {
    let pick = -1;
    for (let i = 0; i < boxes.length; i += 1) {
      if (boxes[i].length > 1 && range(boxes[i]).big > 0 && (pick < 0 || boxes[i].length > boxes[pick].length)) pick = i;
    }
    if (pick < 0) break;
    const box = boxes[pick];
    const { channel } = range(box);
    const sorted = [...box].sort((p, q) => p[channel] - q[channel]);
    let mid = sorted.length >> 1;
    // Never split equal values apart: move the cut to a change in the channel.
    while (mid < sorted.length && mid > 0 && sorted[mid][channel] === sorted[mid - 1][channel]) mid += 1;
    if (mid >= sorted.length) {
      mid = sorted.length >> 1;
      while (mid > 0 && sorted[mid][channel] === sorted[mid - 1][channel]) mid -= 1;
    }
    boxes.splice(pick, 1, sorted.slice(0, mid), sorted.slice(mid));
    boxes = boxes.filter((bx) => bx.length);
  }
  return boxes
    .map((bx) => ({ n: bx.length, rgb: [0, 1, 2].map((c) => Math.round(bx.reduce((t, p) => t + p[c], 0) / bx.length)) }))
    .sort((p, q) => q.n - p.n);
}

function pickColors(data) {
  const colors = palette(data);
  if (!colors.length) return null;
  const bg = colors[0].rgb;
  let fg;
  for (let i = 1; i < colors.length && !fg; i += 1) {
    if (contrast(bg, colors[i].rgb) > CONTRAST_RATIO) {
      fg = colors[i].rgb;
      break;
    }
    for (let j = i + 1; j < colors.length; j += 1) {
      const d = colors[i].rgb.reduce((t, v, k) => t + Math.abs(v - colors[j].rgb[k]), 0);
      if (d <= SIMILAR && contrast(bg, colors[j].rgb) > CONTRAST_RATIO) {
        fg = colors[j].rgb;
        break;
      }
    }
  }
  if (!fg) fg = (bg[0] * 299 + bg[1] * 587 + bg[2] * 114) / 1000 < 200 ? [255, 255, 255] : [0, 0, 0];
  return { bg, fg };
}

function luminance(rgb) {
  const [r, g, b] = rgb.map((v) => {
    const c = v / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

class MediaSwitcherCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._active = -2;
    this._manual = null;
    this._auto = undefined;
    this._menuKind = "source";
    this._colors = new Map();
    this._inner = null;
    this._loading = false;
    this._menuOpen = false;
    this._onDocDown = (e) => {
      if (!this._menuOpen) return;
      const path = e.composedPath ? e.composedPath() : [];
      const ui = this.shadowRoot.querySelector(".ui");
      const menu = this.shadowRoot.querySelector(".menu");
      if (ui && !path.includes(ui) && !path.includes(menu)) this._closeMenu();
    };
    this.shadowRoot.addEventListener("click", (e) => {
      if (this._swiped) {
        this._swiped = false;
        e.stopPropagation();
        return;
      }
      this._click(e);
    });
    this.shadowRoot.addEventListener("change", (e) => this._zoneVolume(e));
    this.shadowRoot.addEventListener("input", (e) => {
      const row = e.target.closest && e.target.closest(".zr");
      if (row) row.dataset.drag = "1";
    });
    this.shadowRoot.addEventListener("pointerdown", (e) => this._swipeStart(e));
    this.shadowRoot.addEventListener("pointermove", (e) => this._swipeMove(e));
    this.shadowRoot.addEventListener("pointerup", (e) => this._swipeEnd(e));
    this.shadowRoot.addEventListener("pointercancel", () => {
      const was = this._drag && this._drag.horizontal;
      this._drag = null;
      if (was) this._settle();
    });
    this.shadowRoot.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && this._menuOpen) this._closeMenu();
    });
  }

  static getConfigElement() {
    return document.createElement("media-switcher-card-editor");
  }

  static getStubConfig(hass) {
    const id = hass && Object.keys(hass.states).find((e) => e.startsWith("media_player."));
    return { players: [{ entity: id || "media_player.example" }] };
  }

  setConfig(config) {
    this._config = normalize(config);
    this._active = -2;
    this._manual = null;
    this._auto = undefined;
    this._closeMenu();
    this._watchSwipe();
    this._render();
    if (this._hass) this.hass = this._hass;
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._config) return;
    // A manual pick (menu, swipe or dot) holds until a rule picks a different player.
    const auto = this._pick();
    if (this._manual !== null && this._auto !== undefined && auto !== this._auto) this._manual = null;
    this._auto = auto;
    const i = this._manual !== null && this._config.players[this._manual] ? this._manual : auto;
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
    this._unwatchSwipe();
    document.removeEventListener("pointerdown", this._onDocDown, true);
    if (this._ro) this._ro.disconnect();
    this._ro = null;
  }

  connectedCallback() {
    this._watchSwipe();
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
        :host{display:block;position:relative;${c.margin ? `margin:${c.margin};` : ""}--msc-text:var(--primary-text-color);--msc-mrow:var(--ha-space-10,40px);--msc-rgb:var(--rgb-primary-text-color,127,127,127)}
        ha-card{${chrome}transition:background-color .6s;display:flex;flex-direction:column;position:relative;box-sizing:border-box;overflow:hidden;${c.width ? `width:${c.width};max-width:100%;` : ""}${c.height ? `height:calc(${c.height} + var(--msc-grow, 0px));` : ""}--msc-bg:var(--ha-card-background, var(--card-background-color, #1c1c1c))}
        .art{position:absolute;inset:0 0 var(--msc-zones, 0px) 0;pointer-events:none;opacity:0;transition:opacity .6s}
        .art.on{opacity:1}
        .art.none{display:none}
        .img{position:absolute;top:0;bottom:0;right:0;background-size:cover;background-position:center;background-repeat:no-repeat}
        .art.cover .img::after,.art.full_cover .img::after{content:"";position:absolute;inset:0;opacity:var(--msc-scrim,.6);background:var(--media-switcher-card-scrim, linear-gradient(to top,var(--primary-background-color,#111) 30%,transparent))}
        .art.cover .img,.art.full_cover .img{left:0}
        .art.material .img{height:100%;aspect-ratio:1/1;max-width:70%;-webkit-mask-image:linear-gradient(to right,transparent,#000 70%);mask-image:linear-gradient(to right,transparent,#000 70%)}
        ha-card.fit{aspect-ratio:1/1}
        ha-card.fit .inner{flex:1 1 0;min-height:0;height:auto}
        ha-card.fit .inner>*{height:100%}
        .inner{position:relative;z-index:1;display:block;${c.height ? "flex:1 1 0;min-height:0;" : "flex:none;"}height:${sized === "100%" ? "auto" : sized}}
        .inner>*{display:block;height:${sized}}
        .ui{position:absolute;top:8px;right:8px;z-index:3;display:flex;align-items:center}
        .ui[hidden],.vol[hidden],[hidden]{display:none!important}
        .ib{all:unset;box-sizing:border-box;width:40px;height:40px;display:flex;align-items:center;justify-content:center;border-radius:50%;cursor:pointer;color:var(--primary-text-color);--mdc-icon-size:24px;-webkit-tap-highlight-color:transparent}
        .ib:hover{background:rgba(var(--rgb-primary-text-color,127,127,127),.12)}
        .ib:focus-visible{outline:2px solid var(--primary-color)}
        .ib[disabled]{opacity:.4;pointer-events:none}
        .menu{position:absolute;top:52px;right:8px;min-width:180px;max-width:70vw;max-height:calc(var(--media-switcher-card-menu-visible-rows,5) * var(--msc-mrow));overflow:auto;padding:var(--ha-space-1) 0;border:var(--media-switcher-card-menu-border,1px solid var(--ha-color-border-neutral-quiet));border-radius:var(--media-switcher-card-menu-radius,var(--ha-border-radius-md));background:var(--media-switcher-card-menu-background,var(--card-background-color));-webkit-backdrop-filter:var(--media-switcher-card-menu-backdrop-filter,var(--ha-card-backdrop-filter));backdrop-filter:var(--media-switcher-card-menu-backdrop-filter,var(--ha-card-backdrop-filter));color:var(--media-switcher-card-menu-text-color,var(--ha-color-on-neutral-normal));box-shadow:var(--media-switcher-card-menu-box-shadow,var(--ha-box-shadow-m));z-index:10}
        .mi{all:unset;box-sizing:border-box;display:block;width:100%;height:var(--msc-mrow);line-height:var(--msc-mrow);padding:0 var(--ha-space-4);font-size:var(--ha-dropdown-font-size,var(--ha-font-size-m));cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
        .mi:hover{background:var(--media-switcher-card-menu-item-hover-background,var(--ha-color-fill-neutral-quiet-hover))}
        .mi.sel{background:var(--media-switcher-card-menu-item-selected-background,var(--ha-color-fill-primary-quiet-resting));color:var(--media-switcher-card-menu-item-selected-text-color,var(--primary-color));font-weight:var(--ha-font-weight-medium)}
        .vol{position:absolute;z-index:3;display:flex;align-items:center}
        .zones{position:relative;z-index:2;flex:none;display:grid;grid-template-rows:1fr;opacity:1;color:var(--primary-text-color);--msc-zdur:var(--media-switcher-card-zones-duration, 300ms);transition:grid-template-rows var(--msc-zdur) ease,opacity var(--msc-zdur) ease,background-color .6s}
        .zones.closed{grid-template-rows:0fr;opacity:0}
        .zw{overflow-x:hidden;overflow-y:auto;min-height:0;max-height:var(--msc-zmax, none);scrollbar-width:thin}
        .zin{padding:4px 16px 12px}
        @media (prefers-reduced-motion:reduce){.zones{transition:none}}
        .zr{display:flex;align-items:center;gap:8px;min-height:var(--media-switcher-card-zone-height, 48px)}
        .zr ha-icon{flex:none;--mdc-icon-size:24px;color:var(--secondary-text-color)}
        .zt{flex:0 1 110px;min-width:0}
        .zn{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
        .zs{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:.85em;color:var(--secondary-text-color);text-transform:capitalize}
        .zv{flex:1 1 80px;min-width:60px;margin:0 4px;accent-color:var(--primary-color);cursor:pointer}
        .zr .ib{width:36px;height:36px;flex:none}
        .wrap{position:relative}
        .wrap.sliding{overflow-x:clip}
        .dots{position:absolute;top:100%;left:0;right:0;height:14px;display:flex;justify-content:center;align-items:center;gap:2px}
        .dots[hidden]{display:none}
        .dot{all:unset;box-sizing:border-box;width:14px;height:14px;display:flex;align-items:center;justify-content:center;cursor:pointer;-webkit-tap-highlight-color:transparent}
        .dot::after{content:"";width:6px;height:6px;border-radius:50%;background:var(--msc-text);opacity:.3;transition:opacity .2s}
        .dot.on::after{opacity:.9}
      </style>
      <div class="wrap"><ha-card>
        <div class="art none"><div class="img"></div></div>
        <div class="inner"></div>
        <div class="ui" hidden>
          <button class="ib src" data-act="source" aria-label="Source" aria-haspopup="true" hidden><ha-icon icon="mdi:chevron-down"></ha-icon></button>
          <button class="ib pwr" data-act="power" aria-label="Power" hidden><ha-icon icon="mdi:power"></ha-icon></button>
          <button class="ib more" data-act="more" aria-label="More info" hidden><ha-icon icon="mdi:dots-vertical"></ha-icon></button>
        </div>
        <div class="vol" hidden>
          <button class="ib" data-act="vol-down" aria-label="Volume down"><ha-icon icon="mdi:volume-minus"></ha-icon></button>
          <button class="ib" data-act="vol-up" aria-label="Volume up"><ha-icon icon="mdi:volume-plus"></ha-icon></button>
        </div>
        <div class="zones" hidden><div class="zw"><div class="zin"></div></div></div>
      </ha-card>
      <div class="dots" hidden></div></div>
      <div class="menu" role="menu" hidden></div>`;
    this._zonesKey = null;
    this._zonesInit = false;
    clearTimeout(this._zhide);
    this._card = this.shadowRoot.querySelector("ha-card");
    if (this._inner) this.shadowRoot.querySelector(".inner").appendChild(this._inner);
    this._observe();
  }

  _observe() {
    if (typeof ResizeObserver === "undefined" || !this._card) return;
    if (!this._ro) {
      this._ro = new ResizeObserver(() => {
        this._placeVolume();
        this._layoutZones();
      });
    }
    this._ro.disconnect();
    this._ro.observe(this._card);
    const z = this.shadowRoot.querySelector(".zones");
    if (z) this._ro.observe(z);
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
    art.style.setProperty("--msc-scrim", String(p.scrim));
    this._card.classList.toggle("fit", show && p.artwork === "full_cover" && !this._config.height);
    // The picture's colours paint the card (material) or, for cover and full_cover, just the speaker rows.
    const paint = show && !this._config.transparent;
    if (paint && p.artwork === "material") this._material(url, "card");
    else if (paint && p.zones && p.artwork !== "none") this._material(url, "zones");
    else this._material("", "card");

    this._syncZones(p);

    // dots, one per player, just below the card
    const dots = q(".dots");
    const showDots = this._config.dots && this._config.players.length > 1;
    dots.hidden = !showDots;
    if (showDots) {
      const n = this._config.players.length;
      if (dots.children.length !== n) {
        dots.innerHTML = this._config.players
          .map((pl, i) => {
            const st = this._state(pl);
            const label = pl.name || (st && st.attributes.friendly_name) || pl.entity;
            return `<button class="dot" data-player="${i}" aria-label="${esc(label)}"></button>`;
          })
          .join("");
      }
      [...dots.children].forEach((d, i) => d.classList.toggle("on", i === this._active));
    }

    // power, source, more-info
    const powerOk = p.power !== false && supports(st, FEATURE.TURN_ON | FEATURE.TURN_OFF);
    const pwr = q(".pwr");
    pwr.hidden = !powerOk;
    pwr.disabled = !st || st.state === "unavailable";
    const sources = st && Array.isArray(st.attributes.source_list) ? st.attributes.source_list : [];
    q(".src").hidden = !(p.source !== false && supports(st, FEATURE.SELECT_SOURCE) && sources.length);
    const more = q(".more");
    const sw = this._config.switcher;
    const swiping = this._swipeOn();
    more.hidden = sw ? swiping : p.more_info === false;
    if (this._card) this._card.style.touchAction = swiping ? "pan-y" : "";
    if (sw && swiping && this._menuOpen && this._menuKind === "player") this._closeMenu();
    more.dataset.act = sw ? "switch" : "more";
    more.setAttribute("aria-label", sw ? "Switch player" : "More info");
    more.setAttribute("aria-haspopup", sw ? "true" : "false");
    more.firstElementChild.setAttribute("icon", sw ? "mdi:swap-horizontal" : "mdi:dots-vertical");
    const ui = q(".ui");
    ui.hidden = !!([...ui.querySelectorAll(".ib")].every((b) => b.hidden));
    if (this._menuOpen && this._menuKind === "source" && q(".src").hidden) this._closeMenu();
    if (this._menuOpen) this._fillMenu();

    // volume
    const volumeOk =
      p.volume !== false && !!st && !NO_ART.includes(st.state) && (supports(st, FEATURE.VOLUME_STEP) || supports(st, FEATURE.VOLUME_SET));
    q(".vol").hidden = !volumeOk;
    this._placeVolume();
    const done = this._inner && this._inner.updateComplete;
    if (done && done.then) done.then(() => requestAnimationFrame(() => this._placeVolume()));
  }

  // `material`: the card takes the artwork's colour (the colour
  // `pickColors` chooses) and the text follows.
  _material(url, where) {
    const card = this._card;
    const target = where === "zones" ? this.shadowRoot.querySelector(".zones") : card;
    const clear = () => {
      for (const el of [card, this.shadowRoot.querySelector(".zones")]) {
        if (!el) continue;
        for (const k of ["background-color", "--primary-text-color", "--secondary-text-color", "--rgb-primary-text-color"]) el.style.removeProperty(k);
      }
    };
    this._materialUrl = url;
    this._materialWhere = where;
    if (!url) return clear();
    const apply = (pair) => {
      if (this._materialUrl !== url || this._materialWhere !== where) return;
      clear();
      if (!pair) return;
      const text = `rgb(${pair.fg.join(", ")})`;
      target.style.setProperty("background-color", `rgb(${pair.bg.join(", ")})`);
      target.style.setProperty("--primary-text-color", text);
      target.style.setProperty("--secondary-text-color", text);
      target.style.setProperty("--rgb-primary-text-color", pair.fg.join(","));
    };
    if (this._colors.has(url)) return apply(this._colors.get(url));
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      let rgb = null;
      try {
        const c = document.createElement("canvas");
        c.width = c.height = 32;
        const x = c.getContext("2d", { willReadFrequently: true });
        x.drawImage(img, 0, 0, 32, 32);
        rgb = pickColors(x.getImageData(0, 0, 32, 32).data);
      } catch (e) {
        rgb = null;
      }
      this._colors.set(url, rgb);
      apply(rgb);
    };
    img.onerror = () => {
      this._colors.set(url, null);
      apply(null);
    };
    img.src = url;
  }

  // The volume buttons sit on the row of the native transport controls, right
  // after the last visible one. (The native `.start` box stretches across the
  // row, so its own edge cannot be used.) When the native row is not found they
  // fall back to the bottom.
  _placeVolume() {
    const vol = this.shadowRoot.querySelector(".vol");
    if (!vol || vol.hidden || !this._card) return;
    const root = this._inner && this._inner.shadowRoot;
    const start = root && root.querySelector(".controls .start");
    const card = this._card.getBoundingClientRect();
    if (start) {
      const shown = [...start.children].filter((el) => el.getClientRects().length);
      const ref = shown.length ? shown[shown.length - 1].getBoundingClientRect() : start.getBoundingClientRect();
      const row = start.getBoundingClientRect();
      vol.style.left = `${Math.round((shown.length ? ref.right : ref.left) - card.left + 4)}px`;
      vol.style.right = "auto";
      vol.style.top = `${Math.round(row.top - card.top + row.height / 2)}px`;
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
    const menu = this.shadowRoot.querySelector(".menu");
    if (this._menuKind === "player") {
      const auto = this._manual === null ? "" : '<button class="mi" role="menuitem" data-player="auto">Automatic</button>';
      menu.innerHTML =
        auto +
        this._config.players
          .map((pl, i) => {
            const st = this._state(pl);
            const label = pl.name || (st && st.attributes.friendly_name) || pl.entity;
            return `<button class="mi${i === this._active ? " sel" : ""}" role="menuitem" data-player="${i}">${esc(label)}</button>`;
          })
          .join("");
      return;
    }
    const p = this._player();
    const st = this._state(p);
    const sources = st && Array.isArray(st.attributes.source_list) ? st.attributes.source_list : [];
    const current = st ? st.attributes.source : undefined;
    menu.innerHTML = sources
      .map((s) => `<button class="mi${s === current ? " sel" : ""}" role="menuitem" data-source="${esc(s)}">${esc(s)}</button>`)
      .join("");
  }

  _openMenu(kind) {
    this._menuKind = kind;
    this._menuOpen = true;
    this._fillMenu();
    const menu = this.shadowRoot.querySelector(".menu");
    menu.hidden = false;
    this._placeMenu(menu);
    document.addEventListener("pointerdown", this._onDocDown, true);
  }

  // Opens below the button. It opens above only when it does not fit below and there is more room above,
  // and the height is limited to the room on the side it opens to (but never under 96px).
  _placeMenu(menu) {
    menu.style.maxHeight = "";
    menu.style.top = "";
    menu.style.bottom = "";
    const cap = parseFloat(getComputedStyle(menu).maxHeight);
    const want = Math.min(menu.scrollHeight, isFinite(cap) ? cap : menu.scrollHeight);
    const host = this.getBoundingClientRect();
    const gap = 8;
    const below = window.innerHeight - (host.top + 52) - gap;
    const above = host.top + 8 - gap;
    const down = below >= want || below >= above;
    const room = Math.max(96, down ? below : above);
    if (isFinite(cap) && room < cap) menu.style.maxHeight = `${Math.floor(room)}px`;
    if (!down) {
      menu.style.top = "auto";
      menu.style.bottom = "calc(100% - 8px)";
    }
  }

  _closeMenu() {
    this._menuOpen = false;
    document.removeEventListener("pointerdown", this._onDocDown, true);
    const m = this.shadowRoot && this.shadowRoot.querySelector(".menu");
    if (m) m.hidden = true;
  }

  // ------------------------------------------------------------------ zones
  _zoneIds(z) {
    const ids = [];
    const add = (id) => {
      if (!ids.includes(id)) ids.push(id);
    };
    z.entities.forEach(add);
    if (z.include.length) {
      const names = (id) => composeName(this._hass, id, z.name);
      Object.keys(this._hass.states)
        .filter((id) => id.startsWith("media_player.") && z.include.some((r) => r.test(id)) && !z.exclude.some((r) => r.test(id)))
        .sort((a, b) => String(names(a)).localeCompare(String(names(b))))
        .forEach(add);
    }
    return ids.filter((id) => !z.exclude.some((r) => r.test(id)));
  }

  _syncZones(p) {
    const box = this.shadowRoot.querySelector(".zones");
    if (!box) return;
    const inner = box.querySelector(".zin");
    const z = p && p.zones;
    const ids = z && this._hass && z.when.every((c) => this._matches(c)) ? this._zoneIds(z) : [];
    const init = this._zonesInit;
    this._zonesInit = true;
    if (z && z.duration !== undefined) box.style.setProperty("--msc-zdur", `${z.duration}ms`);
    else box.style.removeProperty("--msc-zdur");
    if (!ids.length) {
      if (box.hidden || box.classList.contains("closed")) {
        this._layoutZones();
        return;
      }
      const done = () => {
        box.hidden = true;
        box.classList.remove("closed");
        inner.innerHTML = "";
        this._zonesKey = null;
        this._layoutZones();
      };
      const ms = (parseFloat(getComputedStyle(box).transitionDuration) || 0) * 1000;
      if (!ms) {
        done();
        return;
      }
      box.classList.add("closed");
      clearTimeout(this._zhide);
      this._zhide = setTimeout(done, ms + 40);
      this._layoutZones();
      return;
    }
    const key = `${ids.join(",")}|${z.mute}|${z.power}`;
    if (key !== this._zonesKey) {
      this._zonesKey = key;
      inner.innerHTML = ids
        .map(
          (id) => `<div class="zr" data-zone="${esc(id)}">
            <ha-icon class="zi" icon="mdi:speaker"></ha-icon>
            <div class="zt"><div class="zn"></div><div class="zs"></div></div>
            <button class="ib zm" data-zact="mute" aria-label="Mute"><ha-icon icon="mdi:volume-high"></ha-icon></button>
            <input class="zv" type="range" min="0" max="100" step="1" aria-label="Volume">
            <button class="ib zp" data-zact="power" aria-label="Power"><ha-icon icon="mdi:power"></ha-icon></button>
          </div>`
        )
        .join("");
    }
    for (const row of inner.querySelectorAll(".zr")) {
      const id = row.dataset.zone;
      const st = this._hass.states[id];
      const a = st ? st.attributes : {};
      const gone = !st || st.state === "unavailable";
      row.querySelector(".zi").setAttribute("icon", a.icon || "mdi:speaker");
      row.querySelector(".zn").textContent = composeName(this._hass, id, z.name);
      row.querySelector(".zs").textContent = st ? st.state.replace(/_/g, " ") : "unavailable";
      const mute = row.querySelector(".zm");
      mute.hidden = !(z.mute && supports(st, FEATURE.VOLUME_MUTE));
      mute.disabled = gone;
      mute.firstElementChild.setAttribute("icon", a.is_volume_muted ? "mdi:volume-off" : "mdi:volume-high");
      const pwr = row.querySelector(".zp");
      pwr.hidden = !(z.power && supports(st, FEATURE.TURN_ON | FEATURE.TURN_OFF));
      pwr.disabled = gone;
      const vol = row.querySelector(".zv");
      vol.hidden = !supports(st, FEATURE.VOLUME_SET);
      vol.disabled = gone || a.is_volume_muted === true;
      if (!row.dataset.drag) vol.value = String(a.is_volume_muted === true ? 0 : Math.round((Number(a.volume_level) || 0) * 100));
    }
    // Show: the rows grow in (not on the card's first update, which is just the page loading).
    clearTimeout(this._zhide);
    if (box.hidden) {
      box.hidden = false;
      if (init) {
        box.classList.add("closed");
        void box.offsetHeight;
      }
    }
    box.classList.remove("closed");
    this._layoutZones();
  }

  // The rows take their natural height at the bottom. Without a `height` the card just grows. With one:
  // - a positive top margin is grown into: the card gets taller and the margin shorter (nothing below
  //   moves), the player keeps its height, and the rows get at most the margin's worth of room;
  // - with no top margin the player shrinks to make room, up to half of the card's height.
  // Rows that still do not fit scroll vertically.
  _layoutZones() {
    const card = this._card;
    const box = this.shadowRoot.querySelector(".zones");
    if (!card || !box) return;
    const reset = () => {
      card.style.removeProperty("--msc-grow");
      box.style.removeProperty("--msc-zmax");
      this.style.removeProperty("margin-top");
    };
    if (box.hidden) {
      card.style.removeProperty("--msc-zones");
      reset();
      return;
    }
    if (!this._config.height) {
      box.style.removeProperty("--msc-zmax");
      card.style.removeProperty("--msc-grow");
      this.style.removeProperty("margin-top");
      card.style.setProperty("--msc-zones", `${Math.round(box.getBoundingClientRect().height)}px`);
      return;
    }
    const natural = Math.round(box.querySelector(".zin").getBoundingClientRect().height);
    const grown = parseFloat(card.style.getPropertyValue("--msc-grow")) || 0;
    const height = card.getBoundingClientRect().height - grown;
    this.style.removeProperty("margin-top");
    const margin = Math.max(0, parseFloat(getComputedStyle(this).marginTop) || 0);
    const most = Math.min(natural, Math.round(margin > 0 ? margin : height / 2));
    box.style.setProperty("--msc-zmax", `${most}px`);
    const rows = Math.min(most, Math.round(box.getBoundingClientRect().height));
    card.style.setProperty("--msc-zones", `${rows}px`);
    const grow = Math.min(rows, margin);
    if (grow > 0) {
      card.style.setProperty("--msc-grow", `${grow}px`);
      this.style.marginTop = `${margin - grow}px`;
    } else {
      card.style.removeProperty("--msc-grow");
    }
  }

  // ------------------------------------------------------------------ swipe
  _queryMatches(q) {
    try {
      return !!(window.matchMedia && window.matchMedia(q).matches);
    } catch (e) {
      return false;
    }
  }

  // The swipe settings now: the card's own, changed by every condition that holds, in order.
  _swipeState() {
    const c = this._config;
    const st = { swipe: c.swipe, direction: c.swipe_direction };
    for (const cond of c.conditions || []) {
      if (!this._queryMatches(cond.query)) continue;
      if (cond.options.swipe !== undefined) st.swipe = cond.options.swipe;
      if (cond.options.swipe_direction !== undefined) st.direction = cond.options.swipe_direction;
    }
    return st;
  }

  _swipeOn() {
    if (!this._config || this._config.players.length < 2) return false;
    const sw = this._swipeState().swipe;
    if (!sw) return false;
    return sw === true ? true : this._queryMatches(sw);
  }

  // The swipe sizes and media queries in the config, followed live.
  _watchSwipe() {
    this._unwatchSwipe();
    const c = this._config;
    if (!c || !window.matchMedia) return;
    const queries = new Set((c.conditions || []).map((x) => x.query));
    for (const sw of [c.swipe, ...(c.conditions || []).map((x) => x.options.swipe)]) if (typeof sw === "string") queries.add(sw);
    this._mqls = [];
    this._onMql = () => {
      if (this._config) this._sync();
    };
    for (const q of queries) {
      try {
        const m = window.matchMedia(q);
        m.addEventListener("change", this._onMql);
        this._mqls.push(m);
      } catch (e) {
        /* a bad query never matches */
      }
    }
  }

  _unwatchSwipe() {
    for (const m of this._mqls || []) m.removeEventListener("change", this._onMql);
    this._mqls = [];
  }

  // Whether a drag of dx pixels goes the way the swipe direction allows.
  _swipeAllowed(dx) {
    const d = this._swipeState().direction;
    return d === "both" || (d === "left" && dx < 0) || (d === "right" && dx > 0);
  }

  _zoneVolume(e) {
    const inp = e.target;
    const row = inp.closest && inp.closest(".zr");
    if (!row || !inp.classList.contains("zv") || !this._hass) return;
    delete row.dataset.drag;
    this._hass.callService("media_player", "volume_set", { entity_id: row.dataset.zone, volume_level: Number(inp.value) / 100 });
  }

  _step(dir, far) {
    const n = this._config.players.length;
    if (n < 2) return;
    const from = this._active >= 0 ? this._active : dir > 0 ? -1 : n;
    this._manual = (from + dir + n) % n;
    this._closeMenu();
    this.hass = this._hass;
    if (this._card && this._card.animate && !(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches)) {
      // after a swipe the new player slides in from the side the old one left towards
      const px = far ? Math.round(this._card.getBoundingClientRect().width) || 300 : 28;
      const anim = this._card.animate(
        [far ? { transform: `translateX(${dir > 0 ? px : -px}px)` } : { transform: `translateX(${dir > 0 ? px : -px}px)`, opacity: 0.35 }, far ? { transform: "none" } : { transform: "none", opacity: 1 }],
        { duration: far ? 260 : 220, easing: "ease-out" }
      );
      if (far) this._clip(false, anim);
    }
  }

  _swipeStart(e) {
    this._drag = null;
    if (!this._swipeOn()) return;
    if (e.pointerType === "mouse" && e.button !== 0) return;
    const path = e.composedPath ? e.composedPath() : [];
    const menu = this.shadowRoot.querySelector(".menu");
    // Sliders, buttons and the open menu keep their own touches.
    for (const n of path) {
      if (n === menu) return;
      if (!n.tagName) continue;
      const tag = n.tagName.toLowerCase();
      if (tag === "button" || tag === "input" || tag === "a" || tag.includes("slider") || tag === "ha-icon-button") return;
      if (n.getAttribute && n.getAttribute("role") === "slider") return;
    }
    this._drag = { id: e.pointerId, x: e.clientX, y: e.clientY, horizontal: false };
  }

  _swipeMove(e) {
    const d = this._drag;
    if (!d || d.id !== e.pointerId) return;
    const dx = e.clientX - d.x;
    const dy = e.clientY - d.y;
    if (!d.horizontal) {
      if (Math.abs(dy) > 10 && Math.abs(dy) >= Math.abs(dx)) this._drag = null;
      else if (Math.abs(dx) > 10 && Math.abs(dx) > Math.abs(dy) * 1.5) {
        d.horizontal = true;
        try {
          this._card.setPointerCapture(e.pointerId);
        } catch (err) {
          /* the drag still works without capture */
        }
      }
    }
    if (d.horizontal) this._dragVisual(this._swipeAllowed(dx) ? dx : 0);
  }

  // While you drag, the card follows your finger one to one, clipped at its own sides.
  _clip(on, anim) {
    const wrap = this.shadowRoot.querySelector(".wrap");
    if (!wrap) return;
    wrap.classList.toggle("sliding", on);
    if (on || !anim) return;
    // keep clipping until the animation that is running has finished
    wrap.classList.add("sliding");
    const off = () => wrap.classList.remove("sliding");
    anim.finished.then(off, off);
  }

  _dragVisual(dx) {
    const card = this._card;
    if (!card) return;
    this._clip(true);
    card.style.transform = `translateX(${Math.round(dx)}px)`;
  }

  _motionOk() {
    return Boolean(this._card && this._card.animate && !(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches));
  }

  /* A drag that is let go early springs back. */
  _settle() {
    const card = this._card;
    if (!card) return;
    const from = card.style.transform || "none";
    card.style.transform = "";
    if (from !== "none" && this._motionOk()) this._clip(false, card.animate([{ transform: from }, { transform: "none" }], { duration: 160, easing: "ease-out" }));
    else this._clip(false);
  }

  /* A drag that is let go far enough carries on out of view, then the next player slides in from the other side. */
  _commit(dir) {
    const card = this._card;
    if (!card) return;
    const from = card.style.transform || "none";
    card.style.transform = "";
    if (!this._motionOk()) {
      this._clip(false);
      this._step(dir);
      return;
    }
    const w = Math.round(card.getBoundingClientRect().width) || 300;
    const out = card.animate([{ transform: from }, { transform: `translateX(${dir > 0 ? -w : w}px)` }], { duration: 160, easing: "ease-in", fill: "forwards" });
    const done = () => {
      out.cancel();
      this._step(dir, true);
    };
    out.finished.then(done, done);
  }

  _swipeEnd(e) {
    const d = this._drag;
    this._drag = null;
    if (!d || d.id !== e.pointerId || !d.horizontal) return;
    const dx = e.clientX - d.x;
    const min = Math.max(40, (this._card ? this._card.getBoundingClientRect().width : 0) * 0.12);
    if (Math.abs(dx) < min || !this._swipeAllowed(dx)) {
      this._settle();
      return;
    }
    this._swiped = true;
    setTimeout(() => {
      this._swiped = false;
    }, 400);
    this._commit(dx < 0 ? 1 : -1);
  }

  // ----------------------------------------------------------------- actions
  _click(e) {
    const item = e.target.closest("[data-source]");
    const pick = e.target.closest("[data-player]");
    const btn = e.target.closest("[data-act]");
    const zb = e.target.closest("[data-zact]");
    const p = this._player();
    if (!p || !this._hass) return;
    const st = this._state(p);
    if (pick) {
      this._manual = pick.dataset.player === "auto" ? null : Number(pick.dataset.player);
      this._closeMenu();
      this.hass = this._hass;
      return;
    }
    if (item) {
      this._hass.callService("media_player", "select_source", { entity_id: p.entity, source: item.dataset.source });
      this._closeMenu();
      return;
    }
    if (zb) {
      const id = zb.closest(".zr").dataset.zone;
      const zs = this._hass.states[id];
      if (zb.dataset.zact === "mute") this._hass.callService("media_player", "volume_mute", { entity_id: id, is_volume_muted: !(zs && zs.attributes.is_volume_muted) });
      else this._hass.callService("media_player", zs && zs.state === "off" ? "turn_on" : "turn_off", { entity_id: id });
      return;
    }
    if (!btn) return;
    const act = btn.dataset.act;
    if (act === "source" || act === "switch") {
      const kind = act === "switch" ? "player" : "source";
      if (this._menuOpen && this._menuKind === kind) this._closeMenu();
      else this._openMenu(kind);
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


// -------------------------------------------------------------------- editor
const DEFAULT_OPT = { value: "default", label: "Default" };
const SHOW_OPTIONS = [DEFAULT_OPT, { value: "auto", label: "Show when supported" }, { value: "hide", label: "Hide" }];
const MORE_OPTIONS = [DEFAULT_OPT, { value: "show", label: "Show" }, { value: "hide", label: "Hide" }];
const ART_LABELS = { none: "None", cover: "Cover", material: "Material", full_cover: "Full cover" };
const ART_OPTIONS = [DEFAULT_OPT, ...ARTWORK.map((v) => ({ value: v, label: ART_LABELS[v] }))];
const TRI_FIELDS = ["power", "source", "volume", "browse"];
const sel = (name, options) => ({ name, selector: { select: { mode: "dropdown", options } } });

const OPTION_SCHEMA = [
  sel("artwork", ART_OPTIONS),
  { name: "scrim", selector: { number: { min: 0, max: 1, step: 0.05, mode: "box" } } },
  { type: "grid", name: "", schema: [...TRI_FIELDS.map((k) => sel(k, SHOW_OPTIONS)), sel("more_info", MORE_OPTIONS)] },
];
const group = (name, title, icon, schema) => ({ type: "expandable", name, title, icon, flatten: true, schema });
const CARD_SCHEMA = [
  group("behavior", "Behavior", "mdi:tune-variant", [
    { name: "switcher", selector: { boolean: {} } },
    { name: "swipe", selector: { boolean: {} } },
    { name: "swipe_direction", selector: { select: { mode: "dropdown", options: [{ value: "both", label: "Both ways" }, { value: "left", label: "Left only (next player)" }, { value: "right", label: "Right only (previous player)" }] } } },
    { name: "dots", selector: { boolean: {} } },
  ]),
  group("appearance", "Appearance", "mdi:palette-outline", [
    { name: "transparent", selector: { boolean: {} } },
    { name: "width", selector: { text: {} } },
    { name: "height", selector: { text: {} } },
    { name: "margin", selector: { text: {} } },
  ]),
];
const PLAYER_SCHEMA = [
  { name: "entity", required: true, selector: { entity: { domain: "media_player" } } },
  { name: "name", selector: { text: {} } },
  { name: "icon", selector: { icon: {} } },
  group("display", "Display", "mdi:monitor", OPTION_SCHEMA),
];
const COND_SCHEMA = [
  { name: "min_width", selector: { text: {} } },
  { name: "max_width", selector: { text: {} } },
  { name: "media_query", selector: { text: {} } },
  { name: "swipe", selector: { select: { mode: "dropdown", options: [DEFAULT_OPT, { value: "true", label: "On" }, { value: "false", label: "Off" }] } } },
  { name: "swipe_direction", selector: { select: { mode: "dropdown", options: [DEFAULT_OPT, { value: "both", label: "Both ways" }, { value: "left", label: "Left only (next player)" }, { value: "right", label: "Right only (previous player)" }] } } },
];
const COND_HELP = {
  min_width: "Pixels or a CSS length, for example 768.",
  max_width: "Pixels or a CSS length, for example 767.",
  media_query: "For example (orientation: portrait). Combined with the widths.",
  swipe: "Default keeps the card's setting.",
  swipe_direction: "Default keeps the card's setting.",
};
const ZONE_SCHEMA = [
  { name: "entities", selector: { entity: { domain: "media_player", multiple: true } } },
  { type: "grid", name: "", schema: [{ name: "mute", selector: { boolean: {} } }, { name: "power", selector: { boolean: {} } }] },
  { name: "duration", selector: { number: { min: 0, max: 5000, step: 50, mode: "box", unit_of_measurement: "ms" } } },
  { name: "when", selector: { object: {} } },
  { name: "filter", selector: { object: {} } },
  { name: "name", selector: { object: {} } },
];
const RULE_SCHEMA = [
  { name: "entity", selector: { entity: {} } },
  { name: "attribute", selector: { text: {} } },
  { name: "state", selector: { text: { multiple: true } } },
  { name: "state_not", selector: { text: { multiple: true } } },
];
const LABELS = {
  entity: "Entity",
  more_info: "More info (the three dots)",
  scrim: "Artwork gradient (0 to 1)",
  switcher: "Player switcher (replaces the three dots)",
  swipe: "Swipe sideways to change player",
  dots: "Dots below the card (one per player)",
  swipe_direction: "Swipe direction",
  min_width: "Screen at least this wide",
  max_width: "Screen at most this wide",
  media_query: "Or a media query",
  state_not: "State is not",
  state: "State is",
  attribute: "Attribute (instead of the state)",
  entities: "Speakers (listed ones come first)",
  mute: "Mute button",
  power: "Power button",
  duration: "Grow-in time",
  when: "Show while (rules)",
  filter: "Filter (include / exclude, with * wildcards)",
  name: "Name",
};
const HELP = {
  switcher: "A menu to pick the player by hand.",
  swipe: "Swipe sideways to change player. For a phone only, write a media query in YAML.",
  swipe_direction: "Which way a swipe works. Left means the finger moves left.",
  dots: "Leave room under the card with a margin.",
  width: "Pixels or a CSS length.",
  height: "Pixels or a CSS length. The card clips and never scrolls.",
  margin: "CSS margin, negatives allowed, for example 0 -16px 0 0.",
  scrim: "How strong the gradient over cover pictures is at the bottom.",
};
const ZONE_HELP = {
  entities: "Needs these or a filter.",
  when: "Rules, as for a player. Leave empty to always show the rows.",
  filter: "YAML with include and exclude lists of {entity_id: media_player.*_alexa}.",
  name: "YAML list of parts, for example [{type: area}, {type: entity}].",
};
const label = (s) => LABELS[s.name] || (s.name || "").replace(/_/g, " ").replace(/^\w/, (m) => m.toUpperCase());

function clean(obj) {
  const out = {};
  for (const [k, v] of Object.entries(obj)) {
    if (v === undefined || v === null || v === "" || (Array.isArray(v) && !v.length)) continue;
    out[k] = v;
  }
  return out;
}

// Config values to the form's strings, and back. A value that did not change is
// kept as written (true stays true), so editing one field never rewrites another.
function toForm(opts) {
  const o = { ...opts };
  o.artwork = opts.artwork === undefined || opts.artwork === null ? "default" : opts.artwork;
  for (const k of TRI_FIELDS) o[k] = opts[k] === false ? "hide" : opts[k] === undefined || opts[k] === null ? "default" : "auto";
  o.more_info = opts.more_info === false ? "hide" : opts.more_info === true ? "show" : "default";
  return o;
}

function fromForm(value, orig) {
  const form = toForm(orig);
  const out = { ...value };
  for (const k of [...TRI_FIELDS, "artwork", "more_info"]) {
    if (value[k] === form[k]) {
      if (orig[k] === undefined) delete out[k];
      else out[k] = orig[k];
    } else if (value[k] === "default" || value[k] === undefined) delete out[k];
    else if (value[k] === "hide") out[k] = false;
    else if (value[k] === "show") out[k] = true;
    else out[k] = value[k];
  }
  return out;
}

class MediaSwitcherCardEditor extends HTMLElement {
  constructor() {
    super();
    this._built = false;
    this._sig = null;
    this._selected = 0;
  }

  setConfig(config) {
    this._config = config || {};
    if (!this._built) this._build();
    this._refresh();
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._built) return;
    this.querySelectorAll("ha-form").forEach((f) => (f.hass = hass));
  }

  _players() {
    const c = this._config;
    return Array.isArray(c.players) ? c.players.map((p) => (typeof p === "string" ? { entity: p } : p)) : [];
  }

  _rules(p) {
    const w = p && p.when;
    return w === undefined || w === null ? [] : Array.isArray(w) ? w : [w];
  }

  _emit(config) {
    this._config = config;
    this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
  }

  _commit(players) {
    this._emit({ ...this._config, players });
  }

  /* Write a new player list and show the tab `select`. */
  _setPlayers(players, select) {
    if (select !== undefined) this._selected = select;
    this._commit(players);
    this._refresh();
  }

  _build() {
    this._built = true;
    this.innerHTML = `
      <style>
        media-switcher-card-editor ha-form{display:block}
        media-switcher-card-editor ha-form.card{margin-bottom:12px}
        media-switcher-card-editor ha-expansion-panel{display:block;margin:12px 0}
        media-switcher-card-editor .inner{padding:0 8px 8px}
        media-switcher-card-editor h4{margin:12px 0 6px;font-size:13px;font-weight:500;color:var(--secondary-text-color)}
        media-switcher-card-editor .rule{border:1px solid var(--divider-color);border-radius:8px;padding:8px 12px;margin-bottom:8px}
        media-switcher-card-editor .bar{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}
        media-switcher-card-editor .bar button,media-switcher-card-editor .rule button{font:inherit;padding:6px 12px;border-radius:6px;border:1px solid var(--divider-color);background:none;color:var(--primary-text-color);cursor:pointer}
        media-switcher-card-editor p{margin:0 0 8px;font-size:12px;color:var(--secondary-text-color)}
        media-switcher-card-editor .tabs{display:flex;align-items:center;border-bottom:1px solid var(--divider-color);overflow-x:auto}
        media-switcher-card-editor .tab{appearance:none;background:none;border:0;border-bottom:2px solid transparent;color:var(--secondary-text-color);font:inherit;font-weight:500;padding:12px 16px;cursor:pointer;flex:0 0 auto}
        media-switcher-card-editor .tab.active{color:var(--primary-color);border-bottom-color:var(--primary-color)}
        media-switcher-card-editor .tab.add{margin-left:auto;padding:8px 12px}
        media-switcher-card-editor .toolbar{display:flex;align-items:center;justify-content:flex-end;gap:4px;padding:8px 0;color:var(--secondary-text-color)}
        media-switcher-card-editor .iconbtn{appearance:none;background:none;border:0;border-radius:50%;width:40px;height:40px;padding:0;display:inline-flex;align-items:center;justify-content:center;cursor:pointer;color:inherit}
        media-switcher-card-editor .iconbtn:hover{background:var(--secondary-background-color)}
        media-switcher-card-editor .iconbtn[disabled]{opacity:.35;cursor:default;pointer-events:none}
        media-switcher-card-editor .empty{color:var(--secondary-text-color);padding:12px 0}
        media-switcher-card-editor [hidden]{display:none!important}
      </style>
      <ha-form class="card"></ha-form>
      <ha-expansion-panel class="defpanel" outlined header="Defaults for every player">
        <div class="inner"><p>Used by every player that does not set its own.</p><ha-form class="defaults"></ha-form></div>
      </ha-expansion-panel>
      <ha-expansion-panel class="condpanel" outlined header="Conditions">
        <div class="inner"><p>Change the swipe settings while the screen matches, for example swipe both ways on a phone and only right on a desktop. Later conditions win. Each needs a width or a media query and an option.</p><div class="condlist"></div><div class="bar"><button class="addcond">Add a condition</button></div></div>
      </ha-expansion-panel>
      <p>The first player whose rules match is shown. A player without rules is the fallback.</p>
      <div class="tabs"></div>
      <div class="toolbar"></div>
      <div class="empty" hidden>No players yet. Use the plus tab to add one.</div>
      <div class="list"></div>`;
    const card = this.querySelector("ha-form.card");
    card.computeLabel = label;
    card.computeHelper = (s) => HELP[s.name];
    card.schema = CARD_SCHEMA;
    card.addEventListener("value-changed", (e) => {
      e.stopPropagation();
      const next = clean({ ...e.detail.value });
      if (this._config.players !== undefined) next.players = this._config.players;
      if (next.swipe_direction === "both") delete next.swipe_direction;
      if (this._config.defaults !== undefined) next.defaults = this._config.defaults;
      if (this._config.conditions !== undefined) next.conditions = this._config.conditions;
      this._emit(next);
    });
    this.querySelector(".addcond").addEventListener("click", () => {
      this._setConds([...this._condList(), { condition: "screen", max_width: 767, options: { swipe_direction: "both" } }]);
    });
    const defaults = this.querySelector("ha-form.defaults");
    defaults.computeLabel = label;
    defaults.computeHelper = (s) => HELP[s.name];
    defaults.schema = OPTION_SCHEMA;
    defaults.addEventListener("value-changed", (e) => {
      e.stopPropagation();
      const d = clean(fromForm(e.detail.value, this._config.defaults || {}));
      const { defaults: _d, ...rest } = this._config;
      this._emit(Object.keys(d).length ? { ...rest, defaults: d } : rest);
    });
  }

  /* ---- screen conditions for the swipe settings ---- */
  _condList() {
    return Array.isArray(this._config.conditions) ? this._config.conditions : [];
  }

  _setConds(list) {
    const { conditions: _c, ...rest } = this._config;
    this._emit(list.length ? { ...rest, conditions: list } : rest);
    this._refresh();
  }

  _condData(c) {
    const o = c.options && typeof c.options === "object" ? c.options : {};
    const str = (v) => (v === undefined || v === null ? "" : String(v));
    return {
      min_width: str(c.min_width),
      max_width: str(c.max_width),
      media_query: str(c.media_query),
      swipe: o.swipe === true ? "true" : o.swipe === false ? "false" : "default",
      swipe_direction: typeof o.swipe_direction === "string" ? o.swipe_direction : "default",
    };
  }

  /* A field that was not touched keeps the value as written. */
  _condMerge(orig, value) {
    const was = this._condData(orig);
    const out = { ...orig, condition: "screen" };
    const opts = { ...(orig.options && typeof orig.options === "object" ? orig.options : {}) };
    for (const k of ["min_width", "max_width", "media_query"]) {
      if (value[k] === was[k]) continue;
      const t = String(value[k] === undefined || value[k] === null ? "" : value[k]).trim();
      if (t === "") delete out[k];
      else out[k] = k !== "media_query" && /^\d+(\.\d+)?$/.test(t) ? Number(t) : t;
    }
    if (value.swipe !== was.swipe) {
      if (value.swipe === "true") opts.swipe = true;
      else if (value.swipe === "false") opts.swipe = false;
      else delete opts.swipe;
    }
    if (value.swipe_direction !== was.swipe_direction) {
      if (value.swipe_direction === "default" || !value.swipe_direction) delete opts.swipe_direction;
      else opts.swipe_direction = value.swipe_direction;
    }
    out.options = opts;
    return out;
  }

  _renderConds() {
    const list = this._condList();
    const box = this.querySelector(".condlist");
    if (this._condSig !== list.length) {
      this._condSig = list.length;
      box.innerHTML = "";
      list.forEach((_, r) => {
        const b = document.createElement("div");
        b.className = "rule condbox";
        const f = document.createElement("ha-form");
        f.computeLabel = label;
        f.computeHelper = (sc) => COND_HELP[sc.name];
        f.schema = COND_SCHEMA;
        f.addEventListener("value-changed", (e) => {
          e.stopPropagation();
          const cur = this._condList().slice();
          if (!cur[r] || !e.detail || !e.detail.value) return;
          cur[r] = this._condMerge(cur[r], e.detail.value);
          this._config = { ...this._config, conditions: cur };
          this._emit(this._config);
        });
        const rm = document.createElement("button");
        rm.className = "rmcond";
        rm.textContent = "Remove this condition";
        rm.addEventListener("click", () => {
          const cur = this._condList().slice();
          cur.splice(r, 1);
          this._setConds(cur);
        });
        b.append(f, rm);
        box.appendChild(b);
      });
    }
    [...box.querySelectorAll("ha-form")].forEach((f, r) => {
      f.data = this._condData(list[r] || {});
      if (this._hass) f.hass = this._hass;
    });
  }

  _setRules(i, rules) {
    const cur = this._players();
    const { when: _w, ...rest } = cur[i] || {};
    cur[i] = rules.length === 0 ? rest : { ...rest, when: rules.length === 1 ? rules[0] : rules };
    this._commit(cur);
  }

  /* The selected player: its form, then Rules and Zones panels. */
  _buildPlayer(i, list) {
    const box = document.createElement("div");
    box.className = "player";
    const pf = document.createElement("ha-form");
    pf.className = "pform";
    pf.computeLabel = label;
    pf.computeHelper = (s) => HELP[s.name];
    pf.schema = PLAYER_SCHEMA;
    pf.addEventListener("value-changed", (e) => {
      e.stopPropagation();
      const cur = this._players();
      cur[i] = clean(fromForm(e.detail.value, cur[i] || {}));
      this._commit(cur);
    });
    const panel = (cls, header) => {
      const el = document.createElement("ha-expansion-panel");
      el.className = cls;
      el.setAttribute("outlined", "");
      el.setAttribute("header", header);
      el.header = header;
      const inner = document.createElement("div");
      inner.className = "inner";
      el.appendChild(inner);
      return [el, inner];
    };
    const [rulesPanel, rulesIn] = panel("rulespanel", "Rules (all must match)");
    const rules = document.createElement("div");
    rules.className = "rules";
    this._rules(this._players()[i]).forEach((_, r) => {
      const rb = document.createElement("div");
      rb.className = "rule";
      const rf = document.createElement("ha-form");
      rf.computeLabel = label;
      rf.schema = RULE_SCHEMA;
      rf.addEventListener("value-changed", (e) => {
        e.stopPropagation();
        const rs = this._rules(this._players()[i]).slice();
        rs[r] = clean({ ...e.detail.value });
        this._setRules(i, rs);
      });
      const rm = document.createElement("button");
      rm.className = "rm-rule";
      rm.textContent = "Remove this rule";
      rm.addEventListener("click", () => {
        const rs = this._rules(this._players()[i]).slice();
        rs.splice(r, 1);
        this._setRules(i, rs);
        this._refresh();
      });
      rb.append(rf, rm);
      rules.appendChild(rb);
    });
    const bar = document.createElement("div");
    bar.className = "bar";
    const add = document.createElement("button");
    add.className = "add-rule";
    add.textContent = "Add a rule";
    add.addEventListener("click", () => {
      this._setRules(i, [...this._rules(this._players()[i]), {}]);
      this._refresh();
    });
    bar.appendChild(add);
    rulesIn.append(rules, bar);

    const [zonesPanel, zonesIn] = panel("zonespanel", "Zones (volume for other speakers)");
    const zf = document.createElement("ha-form");
    zf.className = "zform";
    zf.computeLabel = label;
    zf.computeHelper = (s) => ZONE_HELP[s.name];
    zf.schema = ZONE_SCHEMA;
    zf.addEventListener("value-changed", (e) => {
      e.stopPropagation();
      const cur = this._players();
      const { zones: _z, ...rest } = cur[i] || {};
      const z = clean({ ...e.detail.value });
      cur[i] = Object.keys(z).length ? { ...rest, zones: z } : rest;
      this._commit(cur);
    });
    zonesIn.append(zf);
    box.append(pf, rulesPanel, zonesPanel);
    list.appendChild(box);
  }

  _refresh() {
    const { players, defaults, conditions, ...rest } = this._config;
    const card = this.querySelector("ha-form.card");
    card.data = { ...rest, swipe_direction: rest.swipe_direction || "both" };
    this._renderConds();
    const dform = this.querySelector("ha-form.defaults");
    dform.data = toForm(defaults || {});
    if (this._hass) {
      card.hass = this._hass;
      dform.hass = this._hass;
    }
    const ps = this._players();
    if (this._selected >= ps.length) this._selected = Math.max(0, ps.length - 1);
    const sel = this._selected;

    const tabs = this.querySelector(".tabs");
    tabs.innerHTML = "";
    ps.forEach((p, i) => {
      const b = document.createElement("button");
      b.className = `tab${i === sel ? " active" : ""}`;
      b.textContent = String(i + 1);
      b.title = p.name || p.entity || "";
      b.addEventListener("click", () => {
        this._selected = i;
        this._refresh();
      });
      tabs.appendChild(b);
    });
    const add = document.createElement("button");
    add.className = "tab add";
    add.title = "Add a player";
    add.innerHTML = '<ha-icon icon="mdi:plus"></ha-icon>';
    add.addEventListener("click", () => this._setPlayers([...ps, { entity: "" }], ps.length));
    tabs.appendChild(add);

    const bar = this.querySelector(".toolbar");
    bar.innerHTML = "";
    bar.hidden = !ps.length;
    this.querySelector(".empty").hidden = !!ps.length;
    const list = this.querySelector(".list");
    if (!ps.length) {
      this._sig = null;
      list.innerHTML = "";
      return;
    }
    const btn = (icon, title, cls, action, disabled) => {
      const b = document.createElement("button");
      b.className = `iconbtn ${cls}`;
      b.title = title;
      b.disabled = !!disabled;
      b.innerHTML = `<ha-icon icon="${icon}"></ha-icon>`;
      b.addEventListener("click", action);
      bar.appendChild(b);
    };
    const swap = (to) => {
      const cur = ps.slice();
      [cur[sel], cur[to]] = [cur[to], cur[sel]];
      this._setPlayers(cur, to);
    };
    btn("mdi:arrow-left", "Move before", "prev", () => swap(sel - 1), sel === 0);
    btn("mdi:arrow-right", "Move after", "next", () => swap(sel + 1), sel === ps.length - 1);
    btn("mdi:content-copy", "Duplicate", "copy", () => {
      const cur = ps.slice();
      cur.splice(sel + 1, 0, { ...ps[sel] });
      this._setPlayers(cur, sel + 1);
    });
    btn("mdi:delete", "Delete", "delete", () => {
      const cur = ps.slice();
      cur.splice(sel, 1);
      this._setPlayers(cur, Math.max(0, sel - 1));
    });

    // Rebuild the player's panel only when the tab or its rule count changes,
    // so typing keeps its focus.
    const p = ps[sel] || {};
    const sig = `${sel}|${this._rules(p).length}`;
    if (sig !== this._sig) {
      this._sig = sig;
      list.innerHTML = "";
      this._buildPlayer(sel, list);
    }
    const box = list.firstElementChild;
    const pf = box.querySelector("ha-form.pform");
    pf.data = toForm(p);
    const zf = box.querySelector("ha-form.zform");
    zf.data = p.zones && typeof p.zones === "object" ? p.zones : {};
    if (this._hass) {
      pf.hass = this._hass;
      zf.hass = this._hass;
    }
    [...box.querySelectorAll(".rule ha-form")].forEach((rf, r) => {
      rf.data = this._rules(p)[r] || {};
      if (this._hass) rf.hass = this._hass;
    });
  }
}

if (!customElements.get("media-switcher-card")) customElements.define("media-switcher-card", MediaSwitcherCard);
if (!customElements.get("media-switcher-card-editor")) customElements.define("media-switcher-card-editor", MediaSwitcherCardEditor);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "media-switcher-card",
  name: "Media Switcher Card",
  description: "One media player card that switches between several media players by rules.",
  preview: true,
});
