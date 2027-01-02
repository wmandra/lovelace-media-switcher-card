# Media switcher card: theme variables

Set these in a theme (under the theme's name in `themes.yaml`) or with card-mod. Each one falls back to the default shown, so you only set what you want to change. An option on the card wins over a theme variable where one is noted. The menu variables style the source and player menus the card opens; they fall back to Home Assistant's own menu variables, so the menus follow your theme unless you set these.

## Swipe zones

| Variable | Default | What it does |
| --- | --- | --- |
| `--media-switcher-card-zones-duration` | `300ms` | How long the zone rows take to open and close. The `duration` option wins. |
| `--media-switcher-card-zone-height` | `48px` | Height of one zone row. |

## Artwork

| Variable | Default | What it does |
| --- | --- | --- |
| `--media-switcher-card-scrim` | a fade from the page background to transparent | The gradient laid over `cover` and `full_cover` pictures so the text stays readable. Replaces the gradient the `scrim` option would draw. |

## Menus (source and player lists)

| Variable | Default | What it does |
| --- | --- | --- |
| `--media-switcher-card-menu-background` | `--card-background-color` | Background of a menu. |
| `--media-switcher-card-menu-backdrop-filter` | `--ha-card-backdrop-filter` | Backdrop blur of a menu. |
| `--media-switcher-card-menu-border` | `1px solid var(--ha-color-border-neutral-quiet)` | Whole border of a menu. |
| `--media-switcher-card-menu-visible-rows` | `5` | How many rows a menu shows before it scrolls. Accepts fractions (`4.5` shows a half row as a hint to scroll). A menu with fewer options is shorter. |
| `--media-switcher-card-menu-radius` | `--ha-border-radius-md` | Corner radius of a menu. |
| `--media-switcher-card-menu-box-shadow` | `--ha-box-shadow-m` | Shadow of a menu. |
| `--media-switcher-card-menu-text-color` | `--ha-color-on-neutral-normal` | Text color of a menu. |
| `--media-switcher-card-menu-item-hover-background` | `--ha-color-fill-neutral-quiet-hover` | Background of the menu item under the pointer. |
| `--media-switcher-card-menu-item-selected-background` | `--ha-color-fill-primary-quiet-resting` | Background of the selected menu item. |
| `--media-switcher-card-menu-item-selected-text-color` | `--primary-color` | Text color of the selected menu item. |

[Back to the README](README.md)
