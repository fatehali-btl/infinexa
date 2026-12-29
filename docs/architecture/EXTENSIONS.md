# Extensions

Why they are like this: [ADR-010](../decisions/ADR-010-extensions.md). Rules: [19-extension-development](../engineering/19-extension-development.md).

## Words

| Word | Means |
|---|---|
| Capability | One action with its fields, risks and permission. Everything below is made of them or brings them |
| Tool | A capability as an AI or another program sees it |
| Extension | An installed package of capabilities, without code |
| Connector | An extension that talks to an outside service with a key |
| MCP server | An outside program whose tools become an extension after a person allowed them |
| Workflow | Steps in an order, each one a capability |
| App | A workflow or records with an interface, versions and approval |
| Template | An app without folders and values of a person, to start from. People save their own under My Apps |
| Skill | How something is done, in words for the assistant. Not there yet: [HUB_REQUIREMENTS](../sdlc/HUB_REQUIREMENTS.md) |
| Agent | The background process that carries out approved steps. It does not decide anything |

## Make one

```powershell
python -m infinexa --extensions new my-service
```
```powershell
python -m infinexa --extensions openapi openapi.json my-service
```
```powershell
python -m infinexa --extensions check my-service
```
```powershell
python -m infinexa --extensions pack my-service
```

`new` makes a small working example. `openapi` turns a description of a REST service into capabilities and names what it left out.
`check` shows the permissions that people will see. `pack` writes `<id>-<version>.apx` into the current folder. Install it under **Extensions**.

## What is in extension.json

| Field | Meaning |
|---|---|
| `id`, `name`, `publisher`, `version`, `api` | Identity. Each change needs a higher version |
| `settings` | `text`, `address` or `secret`. Secrets go to the vault and can only be used to sign in or in a header |
| `hosts` | Fixed addresses that actions may call. An address from a setting needs none |
| `requires` | Other extensions with their lowest version |
| `capabilities` | Title, summary, risk, `verbs` and `objects` by which the assistant finds it, `params`, `outputs`, one `action` |

| Action | Does | Limits |
|---|---|---|
| `http` | One request, values in address and body, answers into outputs | https, or this computer. No redirect to another host |
| `git` | One reading command in a chosen repository | Fixed list of commands and options |
| `table` | `dedupe`, `split`, `filter`, `sort` on Excel and CSV | Writes new files only |

Four examples come with the program: **Git insights**, **Table tools**, **Service desk** (with the simulated server `scripts/service_desk.py`) and **Jira Cloud**
(only tried with a simulated Jira).

## Life of an extension

| Step | What happens |
|---|---|
| Install | Package is checked as a whole → permissions are shown → accepted → capabilities are in the catalogue at once, for assistant, builder and forms |
| Use | The assistant offers an extension that is not installed when a request needs it |
| Update | Only new permissions are asked for. Apps whose step now does something else need a new approval |
| Roll back | To the version before. The last three are kept |
| Switch off, remove | Apps stay, are blocked, and name the missing extension. Removing also deletes its keys |
| Files changed on disk | Not used any more, with the reason |

## MCP servers

Extensions, **Connect MCP server**: a name, an address and, if the server wants one, a key. Its tools are listed, and you agree before anything is added.
Connect the same name again to bring the tools up to date. Tools that need lists or objects as input are left out. Images and files that a tool returns
are not used, only text. See [ADR-010](../decisions/ADR-010-extensions.md).
