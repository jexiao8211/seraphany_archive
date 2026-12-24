# CSS

Plain CSS files, all loaded by `src/index.css`. Every class is global, so two files must never define
the same name for different things.

| Where                      | What belongs there                                                     |
| -------------------------- | ---------------------------------------------------------------------- |
| `src/styles/variables.css` | Colours, spacing, font sizes, shadows                                  |
| `src/styles/global.css`    | Element defaults and the outer layout                                  |
| `src/styles/components/`   | Anything used by more than one page, such as buttons, forms and badges |
| `src/styles/pages/`        | Styles for one page, or one family of pages                            |

- Start a page's class names with the page or component they belong to: `.cart-item`, not `.item`.
- Use `.button` with `primary`, `secondary` or `danger`, and `small` or `block`, rather than a new button.
- Use the shared `.page`, `.page-header` and `.card` before writing new ones.
- Take colours from `variables.css`. A misspelt variable name fails silently: the colour just goes missing.
- Phones are up to 767px wide (`max-width: 767px`); the desktop layout starts at `min-width: 768px`.
