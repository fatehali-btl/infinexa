---
covers: 10 design system
paths:
  - "web/src/theme.ts"
  - "web/src/parts.tsx"
  - "web/src/layout.tsx"
  - "web/src/media.ts"
  - "web/src/view/Choices.tsx"
  - "web/src/pages/*.tsx"
  - "web/src/base.css"
  - "web/src/view/Splitter.tsx"
  - "web/src/pages/Showcase.tsx"
checks:
  - npm --prefix web test
  - python scripts/check.py ui
---
# Design system

## Purpose

One set of parts, in every theme, at every size.

## Mandatory

- Fluent UI 9 is the only library of parts. Colours, spacing and type come from its tokens.
- Each accent in `ACCENTS` keeps the contrast of 4.5 in both themes. `units.test.ts` calculates it.
- Panels between which a person divides the room use `Splitter`, which works with mouse and keys.
- A shared part is on `/components` with every state.

- A page takes one of the layouts below. The content uses the room that the window has. Centred with a limit are only the conversation, a dialog and signing in.

### Layouts

| Layout | Made with | For | Pages |
|---|---|---|---|
| Workspace | `Page` | Cards, lists and tables over the whole width | Projects, My Apps, Automations, Activity, Approvals, Templates, Extensions, Connections, Devices, Help, an app, Components |
| Dashboard | `Page layout="dashboard" aside` | A main area, and beside it what needs attention | Home |
| Editor | `Page layout="editor"` | A working area as high as the window, with properties beside it | Technical view of an app |
| Form | `Page layout="form"` | A few fields that belong together, at most 880 pixels | A page that is only a form. None at the moment |
| Settings | `Split` with `Sidebar` | Categories on the left, one of them on the right | Settings |
| List and detail | `Split` with `Sidebar` | One thing, with the others or its parts beside it | One run in Activity, one project, an app of a project |
| Conversation | `Sidebar` with a `Splitter` | Chats, messages, draft. Messages at most 760 pixels, or wide if the person chose it | Chat |

Cards of one size are in `Columns of="cards"`, sections in `Columns`: as many beside each other as fit, at least 280 or 560 pixels wide.

### Sidebar

- It stands directly beside the navigation, from top to bottom, on its own surface (`colorNeutralBackground3`), 296 pixels wide, 232 up to 1100 pixels, and the whole width on a phone.
- From top to bottom: heading, main action if there is one, search with symbol and keys (`Find main`), entries, and at the foot what is needed rarely, such as About and Help.
- Only the entries scroll. Search and foot stay.
- An entry is a `SideItem`: symbol, name on the left, 40 pixels high. The chosen one has a surface, a bar on the left, a bold name and `aria-current`.
- On a phone the list comes first. A chosen entry replaces it and has a way back.

### Symbols

- Fluent icons, regular. Filled only for the chosen place in the navigation, a pin and a state.
- 24 pixels in the navigation, 20 in sidebars, headings and buttons, 16 in small buttons.
- Every place, category of the settings, section and entry of a menu for one thing has a symbol. One meaning has one symbol everywhere.

### Type

| Use | Size | Weight |
|---|---|---|
| Title of a page (`h1`) and of a sidebar | 20 | Semibold |
| Heading of a section or group (`h2`) | 16 | Semibold |
| Text, labels, controls | 14 | Regular |
| Description, time, origin (`Soft`) | 12 | Regular, second colour |

A description is below its label and never in the label.

### Which control

| Choice | Control |
|---|---|
| On or off, at once | `Switch` |
| Several of a list, or agreement in a form | `Checkbox` |
| Two to six that look different | `Choices`, cards with a picture |
| One of a list | `Select` |
| A number in limits | `SpinButton` |
| Views of the same thing | `TabList`. It scrolls by itself when it does not fit |

### Sizes of the window

| Width | What changes |
|---|---|
| up to 760 | Navigation below, one column, a table becomes a list or scrolls in its card. `PHONE` in `media.ts` |
| up to 1100 | Narrow sidebar, dashboard below each other, no list beside a run |
| above | Everything beside each other |

Low windows, up to 840 pixels high, get lower entries. No other limits without a reason beside them.

## Recommended

- Spacing in steps of 4 pixels from the tokens.

## Prohibited

- A fixed colour outside `theme.ts` and the colours of code in `base.css`
- A second library of parts or icons
- `maxWidth` or `margin: auto` around the content of a page

## Shared components and services

- `layout.tsx`: `Page`, `Split`, `Sidebar`, `SideItem`, `Section`, `Columns`, `Heading`, `Find`
- `view/Choices.tsx`: `Choices`
- `parts.tsx`: `Ask`, `Empty`, `Loading`, `StateMark`, `AppState`, `Icon`, `Soft`
- `/components` shows every shared part in the chosen theme
- `theme.ts` for the four themes

## Definition of done

- `looks.spec.ts` passes in light, dark and high contrast
- `sizes.spec.ts` passes, and its pictures were looked at

## Related rules

[09-ui-ux](09-ui-ux.md), [11-accessibility](11-accessibility.md)
