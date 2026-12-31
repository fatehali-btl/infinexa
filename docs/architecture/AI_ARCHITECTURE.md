# AI

A provider does one thing: it yields text. Everything after that is ordinary, tested code. Language, intent and generation come from models, local first; the code validates ([ADR-020](../decisions/ADR-020-ai-understands-code-validates.md)).

1. `domain.capabilities.relevant()` picks the few actions that fit the words. Only these are sent, with the draft, what `app/context.py` found for this place ([ADR-014](../decisions/ADR-014-projects.md)), and the home folder as `~`.
2. The answer may end with a block of JSON, hidden while it streams.
3. LangGraph runs write → check → (one correction → check). Only one correction, so costs have a limit.
   Which older words go along is chosen by `ai/recall.py` from the stored messages, with no copy and no model. A pinned message always goes, up to 5,000 letters together.
   Of a chat the newest 20 messages are sent as they are. Before them the person's own older words are sent in short: 400 letters each, 6,000 together, the first message and then the newest. They are cut and
   not retold by a model, so nothing is made up and no further request is made. Measured with simulated chats: of 13 things said once in 101 messages 2 reached the model before and 11 do now, for 43 % more letters. In 181 messages it is 10 of 23, so what must always count belongs in the memory.
4. The draft is cleaned: owner and version from the model are ignored, programs, push and unnamed folders removed.
5. `domain.apps.design` makes the app and its interface from the plan. The model does not write any interface. Missing texts are asked with an A2UI form in the chat, the rest in the form of the app.
6. A wish to change an app gives a new definition. The differences are computed from both, and a person applies them.
7. A person reviews, previews and approves. Then the [agent](DESKTOP_AGENT.md) works without AI.

| Provider | Billing shown | Access |
|---|---|---|
| Built-in guide | None, works offline | `ai/composer.py`: matches words with the capabilities that are installed, also those of extensions. No model, no list of ready-made sentences. Today it still matches words with capabilities and makes simple apps. By [ADR-020](../decisions/ADR-020-ai-understands-code-validates.md) that may not grow (ratchet TASK-434) and goes only after a verified replacement. The target is guidance only: product help, onboarding, examples, choosing a template, manual configuration and setting up a provider, and with no capable AI the four offers of TASK-433 (local model, existing provider, by hand, template) |
| Claude Code | Subscription of the user | Official command line, without tools, in an empty folder |
| Ollama | None, local | Its local address |
| Claude API | For each use | Official `anthropic` library, default `claude-opus-5-6` |
| OpenAI, compatible | For each use | HTTP |

LangChain Core and LangGraph carry the planning steps. Conversations and drafts are stored in our own database rather than a
LangGraph checkpointer, because a draft must also survive without AI ([ADR-005](../decisions/ADR-005-ai-as-text.md)).
Tracing to LangSmith is switched off. The Claude API can pass a refused request on to another model; this is
deliberately not used, because the product promises never to change the model by itself.

**From the provider to the screen.** Nothing on this way waits for the complete answer.

1. A provider yields pieces as they come: server-sent events of the Claude API and of OpenAI, lines of Ollama, and partial messages of the official command line of Claude Code. `streams` says whether it can. The guide cannot, and the chat says so.
2. `ai/planner.py` hides the blocks with an app or proposals and tells each step that it begins (`step`): asking, writing, designing, checking, correcting.
3. `app/answers.py` holds one `Live` for each chat: number, text, steps, end. It is the only place that knows whether something is being written. A copy goes to `unfinished/` every two seconds, and a start of the program turns what is left there into an answer that says it was interrupted.
4. `/api/events` sends each browser only what is new since its last part, with the number of the answer and the place in the text. It wakes when something comes and joins what comes within 25 ms. A browser that comes back starts with all that is there.
5. `web/src/writing.ts` keeps the text outside of React. Only the answer that is written draws itself again, and of it only the last block (`view/blocks.ts`).

**Stop** and the end of an answer meet in `Stop`: exactly one of them wins, so an answer that was stopped never saves a draft. Stop closes the connection or ends the process of the provider.
A provider that stays silent for too long, or whose connection ends without its end mark, is an error, and what came is kept. Numbers: [PERFORMANCE_BASELINE](../testing/PERFORMANCE_BASELINE.md).

**Not covered is said.** Parts of a request that no capability fits are named, an extension that could do it is offered, and nothing similar takes its place.
A wish to be asked first (“after my approval”) always adds that question before the step that reaches others.

**Checked only with simulated servers.** See [BLOCKERS](../progress/BLOCKERS.md).

**A2UI.** The renderer accepts a fixed subset of version 1.0: `createSurface`, `updateDataModel`, `updateComponents` for lists,
`deleteSurface`, and read-only surfaces that grow. It validates a whole message before it changes anything. Functions, unknown
components, handlers and other surfaces are refused. Apps use our own schema ([ADR-009](../decisions/ADR-009-apps-as-data.md)).
