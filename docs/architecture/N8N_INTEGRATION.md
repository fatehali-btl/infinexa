# n8n

Optional. Needed only for steps marked "n8n" in the catalogue. Not included, because its licence does not allow it: [ADR-002](../decisions/ADR-002-n8n-licence.md).

## Set up

1. Install n8n yourself: npm (Node 24) or the official container. Version 2.49.9 was tested.
2. In n8n under Settings › n8n API create a key.
3. In this product open Integrations, enter the address, and the key under Credentials.
4. Connect your accounts (Jira, Teams …) in n8n. Their secrets stay there.

The agent listens on 127.0.0.1 only. An n8n in a container or on another computer cannot reach it, so there only workflows
without local steps would work. That was not tried.

## How it works

The compiler makes an n8n workflow from ours. Local steps become authenticated calls to `/gateway/step`, business steps the
native node. It starts by a webhook with a key, because the public API has no call to start a workflow, or by the
schedule of n8n. Results are read from our ledger and the executions of n8n.

| Capability | Node, version |
|---|---|
| Call a web address | `httpRequest` 4.2 |
| Jira issue | `jira` 1 |
| GitHub, GitLab issue | `github`, `gitlab` 1.1 |
| Slack, Teams | `slack` 2.3, `microsoftTeams` 2 |
| Gmail, Outlook | `gmail` 2.1, `microsoftOutlook` 2 |

Workflows and credentials that were made under the earlier name stay valid: the agent accepts both headers, and an existing credential keeps its name and header.

## What was measured (2.49.9, npm, this computer)

| | |
|---|---|
| Installation | 2,270 packages, about 212,000 files, 2.4 GB, 24 minutes (antivirus active) |
| First start, restart | 10.5 s, 7.5 s |
| Memory idle, after runs | 530 MB, 676 MB in 3 processes |
| Create and publish | median 109 ms, p90 140 ms |
| Start until the step is done | median 141 ms, p90 187 ms (local engine 86 and 109 ms) |
| Outage | A start fails cleanly. A run that was cut off ends as unknown and is not repeated. Local work goes on |

Raw numbers: `poc/n8n_measurements.json`, repeat with `poc/measure_n8n.py`.

## Limits found

- The first API key can only be made in the window of n8n.
- The API does not list node types, so the catalogue is checked in tests against the installed files.
- Publishing is asynchronous, and deleting meanwhile gives an error, which the client waits out.
- n8n announces that running outside a container will not be supported in future.
