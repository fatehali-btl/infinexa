# Interface

One React application in `web/`, for browser and desktop window ([ADR-007](../decisions/ADR-007-web-first.md)). Rules: [04](../engineering/04-frontend.md), [09](../engineering/09-ui-ux.md), [11](../engineering/11-accessibility.md).

| Part | Where |
|---|---|
| Frame, navigation, notices, themes | `App.tsx`, `places.ts`, `theme.ts` |
| Commands and shortcuts, one list | `commands.ts`, `pages/Palette.tsx` |
| Server data and changes | `studio.tsx` (`useData`, one stream of events), `api.ts`, `types.ts` |
| Generated interface of an app | `view/AppView.tsx` with `fields.tsx`, `Chart.tsx`, `Flow.tsx` |
| Conversation, activity, approval and runs in the chat, for the page and the panel | `view/Talk.tsx` |
| Answers that are being written, messages on their way, kept text | `writing.ts`, `view/blocks.ts`, `kept.ts` |
| Questions of the assistant (A2UI) | `view/Surface.tsx` |
| Steps in the technical view, undo | `view/Steps.tsx`, `view/history.ts` |
| Review and preview | `view/Review.tsx` |
| Layouts: page, sidebar with content, sections, columns | `layout.tsx`, sizes in `media.ts`. Which page has which: [10](../engineering/10-design-system.md) |
| Choosing by a picture | `view/Choices.tsx` |
| Shared parts, shown under `/components` | `parts.tsx` |

**Pages**: Home, Chat, My Apps, Automations, Activity, Approvals, Templates, Extensions, Connections, Devices, Settings, Help.

**From definition to page**

1. `GET /api/apps/<id>` gives definition, settings, state and what is still missing.
2. `AppView` draws the tabs and blocks of `view`. It knows kinds of blocks and fields, never a use case.
3. Saving sends definition and settings back. The server checks everything again and answers with the new version.
4. Progress arrives as events, and the page asks again only for that run.

**Design.** More in [DESIGN_SYSTEM](DESIGN_SYSTEM.md), keys in [SHORTCUTS](SHORTCUTS.md). Fluent tokens with our violet, own infinity sign, four themes: light, dark, high contrast, or as the system. Up to 760 pixels the
navigation moves to the bottom. Charts have a legend, a pointer that reads all lines, and a table.
