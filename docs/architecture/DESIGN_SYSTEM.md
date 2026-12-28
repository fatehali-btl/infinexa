# Design system

Fluent UI React 9 with our own accents and infinity sign. The living catalogue is the page `/components`: every shared part, in the theme that is chosen.
Rules: [10](../engineering/10-design-system.md).

| Part | Where | Notes |
|---|---|---|
| Themes | `web/src/theme.ts`, `themeFor` | As the system, light, dark, high contrast |
| Accents | `ACCENTS` | Violet, blue, teal, green, rose. Each with 4.5 contrast in light and dark, calculated in `units.test.ts` |
| Spacing, corners, shadows, type | Tokens of Fluent | Steps of 4 pixels. Density compact makes rows smaller |
| Zoom and movement | `appearance.zoom`, `appearance.motion` | 80 to 200 %. Movement follows the system or is reduced |
| Panels | `view/Splitter.tsx` | Mouse and keys, width is remembered |
| States | `StateMark`, `AppState` | Always sign and word, never colour alone |
| Loading, nothing there, error | `Loading`, `Empty`, message with the next step | On every page |
| Question before an effect | `Ask` | Names the thing. What cannot be undone looks different |
| Text of an assistant, code | `view/Safe.tsx` | No HTML, colours for common languages |
| Charts, tables, diagrams | `view/Chart.tsx`, `AppView.tsx`, `view/Flow.tsx` | A chart always has its table |
| Sizes | up to 760 pixels: navigation at the bottom. Layouts and limits: [10](../engineering/10-design-system.md) | Checked at 375 to 2560 pixels and zoomed |
