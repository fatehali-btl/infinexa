# Security

| Threat | Protection |
|---|---|
| An AI answer does harm | It is parsed as data. Unknown actions, fields, expressions are refused. Programs, scripts and Git push are never taken from it. Folders the user did not name are asked for |
| Text in files, mail or output gives orders | It is never sent to a planner as an instruction and cannot approve anything |
| Something changes after approval | The approval holds a fingerprint of version, resolved folders, program hash, script text and Git addresses. All are checked again before each step |
| Another web page calls our server | Loopback only. `Host`, `Origin` and an own header are checked, the session is an `HttpOnly`, `SameSite=Strict` cookie, the content policy allows only our own scripts, no page may frame ours |
| Somebody else on this computer opens the page | The program opens it with a ticket that works once and for a short time. Otherwise a password is needed, and guesses are slowed down |
| A person does more than allowed | Six roles, checked on the server for each request, and each question about data names the workspace |
| Something of one project turns up in another | The condition stands where rows are read (`persistence/people.visible`), not in each route. The assistant gets only the project of its chat |
| An extension does more than it says | It has no code. Permissions are computed from its actions. Checksum, fixed hosts and fixed Git commands. New permissions and changed behaviour ask again |
| Somebody finds the file of a backup | It can have a password: established encryption, nothing of our own. Every part is checked before anything of it is used, and the password is in no address, log or error |
| A backup from somebody else starts something or sends a key elsewhere | Its approvals, starts, provider and addresses are dropped, extensions are off and their permissions computed again. Rows only, in a database of our own ([data](DATA_ARCHITECTURE.md)). The texts in it are as trustworthy as whoever gave the file |
| A generated interface carries code | It is a definition with fixed blocks. Text is shown as text |
| Another program or web page calls the agent | Loopback only, random key for each start (sealed with DPAPI in `agent.json`), `Origin` and `Host` checked, one key for the window and another for n8n, only fixed routes with small bodies |
| n8n is changed or taken over | It can only name a step of a running, approved run. Editing the workflow in n8n does not change what happens here |
| A file of a record does harm | Only known kinds, and the content has to fit the name. It is only saved, never shown or run by the program. It is not scanned for malware |
| A request is repeated | The ledger answers with the recorded result. Starts have unique keys |
| Links lead elsewhere | Links and junctions are not followed. Overlapping and system folders are refused |
| Secrets leak | Vault only. Known shapes are removed from logs, results, messages and prompts. The page shows only whether a key exists |
| A script runs away | It runs in a job object. Cancel, time limit and emergency stop end the whole process tree |
| A provider costs money unnoticed | Consent is asked for once per paid provider, billing is shown at the message box, there is no fallback to another |

**Limits.** The publisher of an extension is a claim, not verified. The checksum finds damage, not a forger. Roles separate people who use the page; whoever has the Windows account has everything. An approved script has all rights of the user: there is no sandbox. The database is not encrypted. Redaction knows
shapes of secrets, not every secret. A program that already runs as the same user can do what the user can.
The program is not signed. No independent review took place.
