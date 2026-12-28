---
covers: 04 frontend
paths:
  - "web/**"
checks:
  - npm --prefix web run check
  - npm --prefix web test
  - python scripts/quiet.py npm --prefix web run e2e
---
# Web interface

## Purpose

One React interface that stays small, typed and safe.

## Mandatory

- React with Fluent UI React v9 and Fluent icons. React Flow only for the picture of a workflow.
- Server data comes through `useData`, changes go through `post`, `put`, `patch`, `remove` in `api.ts`. Types are in `types.ts`.
- Styles use `makeStyles` and Fluent `tokens`. Colours of charts are in `theme.ts`.
- Every page is a `Page`, alone or in a `Split`, with the layout that [10-design-system](10-design-system.md) names for it. A page sets no width of its own.
- Rules about who may do what are decided by the server. The interface only hides what would be refused.
- Unsaved input is registered in `unsaved`, so leaving asks first.
- Every place has an address, so reloading and the back button work.

## Recommended

- Extend a part in `layout.tsx`, `parts.tsx` or `view/` before you make another one, and show it under `/components`.
- Load a heavy part with `lazy`, as the picture of the workflow does.

## Prohibited

- Another library of controls, or CSS frameworks
- `innerHTML`, `dangerouslySetInnerHTML`, `eval` or HTML from a message. eslint refuses them
- Texts, fields or buttons for one use case. They come from the definition of the app
- Waiting for a result without showing that something happens

## Shared components and services

- `layout.tsx`: Page, Split, Sidebar, SideItem, Section, Columns, Heading, Find. `media.ts`: useMedia, PHONE
- `parts.tsx`: Empty, Loading, StateMark, Ask, Soft
- `view/fields.tsx`: Editor, FormFields, ScheduleEditor, TableEditor
- `view/AppView.tsx`, `Surface.tsx`, `Chart.tsx`, `Flow.tsx`, `Review.tsx`

## Definition of done

- A test in `web/e2e` uses the change like a person does
- It was looked at in light, dark and in the five sizes of `sizes.spec.ts`

## Related rules

[09-ui-ux](09-ui-ux.md), [11-accessibility](11-accessibility.md), [24-settings-preferences](24-settings-preferences.md)
