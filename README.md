# Media Switcher Card

One media player card for a room that switches between several `media_player` entities by rules. It replaces the usual workaround of stacking one card per player with `conditional` cards, a decluttering template and `card_mod`.

It hosts Home Assistant's own `media-control` card, so playback controls, the progress bar and the media browser (the browse and group buttons) stay native. It adds what the native card has no options for: power, a source picker and volume buttons drawn by this card, the artwork, and a different set of options for each player.

The card is a normal `ha-card`, so your theme's card styling applies. It has a visual editor for every option: card options, the defaults, and a list of players, each with its own options and rules, which you can reorder with Move up and Move down. YAML works too.

## Install

Add `https://github.com/wmandra/lovelace-media-switcher-card` to HACS as a custom repository (type: Dashboard), install it, and reload.

## Example

```yaml
type: custom:media-switcher-card
players:
  - entity: media_player.living_room_appletv
    when:
      state_not: "off"
    artwork: material
  - entity: media_player.spotify
    when:
      attribute: source
      state: [Living Room Group]
    power: false
  - entity: media_player.living_room_alexa   # no "when": the fallback
    power: false
    artwork: none
```

The first player whose rules match is shown. Here that is the Apple TV while it is on, then Spotify while it plays to the Living Room, otherwise Alexa. If no player matches (and none is a fallback) the card hides itself.

## Rules (`when`)

`when` is one rule or a list of rules, and every rule in a list must match.

| Option | Default | Description |
| --- | --- | --- |
| `entity` | the player itself | The entity to test. |
| `attribute` | | Compare this attribute instead of the state. |
| `state` | | A value or a list. Matches when any equals the state or attribute (compared as text). |
| `state_not` | | A value or a list. Matches when none equals it. |

A rule needs `state` or `state_not`. An entity that does not exist fails `state` and passes `state_not`.

The first player whose rules all match is shown. A player with no `when` always matches, so it is the default: put it after the ones with rules. Players listed below the default are never picked by the rules, so they are only reachable through the switcher, the dots or a swipe. For example: Apple TV (when the TV is on), Spotify (when playing), Alexa (the default), then a plain second Spotify entry at the very bottom that you can only choose by hand.

## Zones (volume for other speakers)

Each player can have `zones`: a volume row for every other media player in a group, drawn under the player inside the same card. Every speaker in the list is one zone. The rows show while the `when` rule matches (for example, while Spotify's source is `Everywhere`) and grow in and out of view.

```yaml
players:
  - entity: media_player.spotify
    zones:
      when: { attribute: source, state: Everywhere }   # the entity defaults to the player
      entities: [media_player.kitchen_alexa]            # listed ones come first
      filter:
        include: [{ entity_id: "media_player.*_alexa" }] # * and ? wildcards
        exclude: [{ entity_id: "media_player.everywhere_*" }]
      mute: true        # the mute button (only where the speaker supports it)
      power: true       # the power button (only where it supports turn on/off)
      duration: 300     # milliseconds for the grow-in and fold-away
      name:             # what each row is called (default: the speaker's friendly name)
        - type: area
```

`entities` and `filter.include` take media player ids, and `filter` adds every matching media player (sorted by name, nothing listed twice). `name` is composable, like Home Assistant's own names: a part or a list of parts, joined with spaces. A part is `{type: entity}` (the entity's own name, without the device name in front), `{type: device}`, `{type: area}`, `{type: floor}` or `{type: text, text: "…"}`. For example `[{type: area}]` shows "Kitchen" for each speaker, and `[{type: area}, {type: entity}]` shows "Kitchen Echo". Parts that are empty are skipped, and a row whose name comes out empty falls back to the friendly name. The rows are sorted by the name they show.

A row has the speaker's name and state, a mute button, a volume slider and a power button; a speaker that cannot set its volume shows no slider. The slider sets the volume when you let go.

How the rows fit:
- With no `height`, the card grows to hold them.
- With a `height` and a positive top margin, the card grows up into the margin (it gets taller and its margin shorter, so nothing below it moves). The player keeps its full height and the rows get the margin's worth of room at the bottom; anything taller scrolls.
- With a `height` and no top margin (or a negative one), the player shrinks to make room for the rows, up to half of the card's height; anything taller scrolls.
- With `cover` or `full_cover` artwork, the rows get the picture's colours (the same ones `material` uses) as their background and text colours. With `material` the whole card already has them, and with `none` or `transparent: true` the rows are plain.
- The rows grow in on every change, but not on the card's first update when the page loads.

Theme variables: `--media-switcher-card-zones-duration` (default `300ms`, the `duration` option wins) and `--media-switcher-card-zone-height` (default `48px`, the height of a row).

## Player options

Each entry under `players` takes these, and so does `defaults` for every player that does not set its own.

| Option | Default | Description |
| --- | --- | --- |
| `entity` | required | A `media_player` entity (a plain entity id also works as the whole entry). |
| `when` | none | Rules, see above. No `when` means the player always matches. |
| `name` | the entity name | The title in the header. |
| `artwork` | `material` | `none`; `cover` (the picture fills the card at its normal height); `material` (the picture at the right, fading into a card that takes the picture's colour, with the text colour following, the same way Home Assistant's own media card does); `full_cover` (the card grows to show the whole square picture; a `height` on the card wins). `cover` and `full_cover` get a gradient at the bottom, see `scrim`. |
| `scrim` | `0.6` | The gradient over `cover` and `full_cover` pictures: solid in your theme's background colour over the bottom 30% (where the controls sit), then fading out to clear at the top. `scrim` is how strong it is at the bottom, from `0` (none) to `1`. `material` has no gradient. |
| `power` | `auto` | The power button at the top right. `auto` or `true` show it when the player supports it, `false` never. |
| `source` | `auto` | The source picker (the chevron at the top right). Needs a source list. |
| `volume` | `auto` | Volume − and + buttons next to the playback controls, shown while the player is on. Uses `volume_up` and `volume_down` when the player supports them, otherwise moves `volume_set` by 5%. |
| `browse` | `auto` | `false` hides the native browse button. |
| `more_info` | `true` | The three dots at the top right. `false` hides them. Ignored when the card has `switcher: true`, which takes the same place. |
| `icon` | | Not used by this card. It is kept for tiles that share the same `players` list. |

## Card options

| Option | Default | Description |
| --- | --- | --- |
| `switcher` | `false` | `true` replaces the three dots with a player menu. It lists every configured player (name, else friendly name, else entity id), marks the current one, and shows an `Automatic` item once you have picked one by hand. A pick holds until you choose `Automatic`, the card is reloaded, or a rule picks a different player than before (then the rules take over again). |
| `swipe` | `false` | Swipe sideways on the card to go to the next or previous player (it wraps around). `true`, or a CSS media query such as `(pointer: coarse)` to swipe only where it matches (a phone or tablet, say). While swipe is active the `switcher` button is hidden; where it is not (the query does not match), the button is back. Drags that start on a button, a slider or the open menu are left alone, and vertical scrolling still works. The card follows your finger one to one while you drag (and springs back if you let go too early). Let go far enough and it slides out of its own box, then the next player slides in from the other side. Nothing fades, and the sliding is clipped at the card's own sides. A swipe is a manual pick, with the same rules as the menu. Needs two or more players. The visual editor has an on/off switch; write a media query in YAML. |
| `swipe_direction` | `both` | Which way a swipe works: `both`, `left` (the finger moves left, to the next player) or `right` (the finger moves right, to the previous player). A drag the other way does nothing and the card does not follow the finger. |
| `conditions` | none | Change `swipe` and `swipe_direction` while the screen matches (below). |
| `dots` | `false` | One dot per player just below the card, the current one marked; tap a dot to pick that player. The dots are drawn outside the card, so its size does not change: leave room below it with `margin`. |
| `transparent` | `false` | `true` removes the card background, shadow, border and backdrop filter. |
| `margin` | none | A CSS margin on the whole card: pixels, or one to four lengths, negatives allowed. `0 -16px 0 0` makes the card bleed 16px to the right. |
| `width` | | A number of pixels or a CSS length. Never wider than its container. |
| `height` | | A number of pixels or a CSS length. The card clips and never scrolls. |

### Swipe conditions

`conditions` changes the swipe settings while a screen condition holds. Each needs `condition: screen`, at least one of `min_width`, `max_width` (pixels or a CSS length) and `media_query` (combined with `and`), and `options` with `swipe` and/or `swipe_direction`. Every condition that holds is applied in order, later ones win, and it follows the window live.

```yaml
swipe: true
conditions:
  - condition: screen
    max_width: 767
    options: { swipe_direction: both }
  - condition: screen
    min_width: 768
    options: { swipe_direction: right }
```

Theme variable: `--media-switcher-card-scrim` is the gradient over `cover` and `full_cover` pictures (replaces the `scrim` option's gradient). The source and player menus read `--media-switcher-card-menu-background` (default `--card-background-color`), `-menu-backdrop-filter` (`--ha-card-backdrop-filter`), `-menu-border` (`1px solid var(--ha-color-border-neutral-quiet)`), `-menu-radius` (`--ha-border-radius-md`), `-menu-box-shadow` (`--ha-box-shadow-m`), `-menu-text-color` (`--ha-color-on-neutral-normal`), `-menu-item-hover-background` (`--ha-color-fill-neutral-quiet-hover`), `-menu-item-selected-background` (`--ha-color-fill-primary-quiet-resting`) and `-menu-item-selected-text-color` (`--primary-color`). Set the background to a solid color if your card background is translucent and the menu must stay readable over artwork.

## Visual editor

Card options are in collapsible **Behavior** and **Appearance** groups, and **Defaults for every player** in a panel below. Each player is a numbered tab (the plus tab adds one; the toolbar moves it before or after, duplicates it or deletes it). A player tab has its entity, name and icon, a **Display** group, a **Rules** panel and a **Zones** panel. In Zones, `filter`, `name` and `when` are YAML fields; a zone needs `entities` or a `filter` with `include` before the card accepts it. The `swipe` media query is YAML only. **Swipe direction** is a dropdown in Behavior, and a **Conditions** panel (below the defaults) has one box per swipe condition. The card shows a sample in the card picker.

## How it works, and what to expect

The native card is created with Home Assistant's `loadCardHelpers().createCardElement`, kept hidden inside this card's shadow DOM, and re-pointed at the winning player when the rules change, so there is only ever one. This card then injects a small stylesheet into it: the native background and artwork, its own card chrome, its power button and its three dots are hidden, and the text takes the theme colour. The replacements are drawn by this card and call the `media_player` services directly.

That means the card depends on a few names inside Home Assistant's media control card (`.background`, `.more-info`, `.browse-media`, the `action` attribute on the control buttons and its `.controls .start` row). Home Assistant does not publish these, so a frontend update can change them. If that happens, the symptom is a native part showing up next to its replacement, or the volume buttons landing in the wrong place; open an issue with your Home Assistant version.

## Not built yet

- Tiles that follow the same rules (the `players` list is written to be shared with `entity-control-card`).
