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
| `swipe` | `false` | Swipe sideways on the card to go to the next or previous player (it wraps around). `true`, or a CSS media query such as `(pointer: coarse)` to swipe only where it matches (a phone or tablet, say). While swipe is active the `switcher` button is hidden; where it is not (the query does not match), the button is back. Drags that start on a button, a slider or the open menu are left alone, and vertical scrolling still works. A swipe is a manual pick, with the same rules as the menu. Needs two or more players. The visual editor has an on/off switch; write a media query in YAML. |
| `dots` | `false` | One dot per player just below the card, the current one marked; tap a dot to pick that player. The dots are drawn outside the card, so its size does not change: leave room below it with `margin`. |
| `transparent` | `false` | `true` removes the card background, shadow, border and backdrop filter. |
| `margin` | none | A CSS margin on the whole card: pixels, or one to four lengths, negatives allowed. `0 -16px 0 0` makes the card bleed 16px to the right. |
| `width` | | A number of pixels or a CSS length. Never wider than its container. |
| `height` | | A number of pixels or a CSS length. The card clips and never scrolls. |

Theme variable: `--media-switcher-card-scrim` is the gradient over `cover` and `full_cover` pictures (replaces the `scrim` option's gradient). `--media-switcher-card-menu-background` is the background of the source menu (default: `--primary-background-color`, so it stays solid when your card background is translucent).

## How it works, and what to expect

The native card is created with Home Assistant's `loadCardHelpers().createCardElement`, kept hidden inside this card's shadow DOM, and re-pointed at the winning player when the rules change, so there is only ever one. This card then injects a small stylesheet into it: the native background and artwork, its own card chrome, its power button and its three dots are hidden, and the text takes the theme colour. The replacements are drawn by this card and call the `media_player` services directly.

That means the card depends on a few names inside Home Assistant's media control card (`.background`, `.more-info`, `.browse-media`, the `action` attribute on the control buttons and its `.controls .start` row). Home Assistant does not publish these, so a frontend update can change them. If that happens, the symptom is a native part showing up next to its replacement, or the volume buttons landing in the wrong place; open an issue with your Home Assistant version.

## Not built yet

- Tiles that follow the same rules (the `players` list is written to be shared with `entity-control-card`).
