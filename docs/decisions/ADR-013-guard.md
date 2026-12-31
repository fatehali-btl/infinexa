# ADR-013 A guard starts a lost background process again

Accepted, 2026-12-28. Adds to [ADR-004](ADR-004-background-process.md).

**Question.** The server starts a lost background process again. When the interface is closed, nobody did, and schedules stood still.

**Decision.** Each background process keeps a second small process of the same program, the guard (`--guard`, `agent/guard.py`). It waits for the end of the
background process with the wait function of Windows, reads its exit code, and starts it again when it was lost. If the guard is lost, the background process
starts another one. If both are lost, the server does it, when it runs.

| Way | Why not |
|---|---|
| Windows service | Needs an administrator, and runs outside of the session of the person, whose files, keys and programs the automations use |
| Task in the Task Scheduler | Stays in Windows when the program is ended or removed. It would start the program on its own, also when the person switched off starting with Windows. Its restart after a failure is meant for tasks that it started itself, and otherwise it looks at most once a minute |
| `RegisterApplicationRestart` | Only after certain crashes, never when a process was killed |
| **A guard that waits for the process** | **Chosen.** No rights, no entry in Windows, back in seconds, and it ends with the program |

**What is a loss**

| End | Loss |
|---|---|
| `--quit`, the setup file, removing the program | No. A mark in the data folder says so before anything ends, and both processes end |
| Exit code 0 and its note taken away | No |
| Windows signs out or shuts down | No. Afterwards only the switch under **Devices** decides whether it starts |
| Gone before the guard's first look, its note still there, no end asked for | Yes. The guard is started after the note is written and every new process takes away an old note, so the note is the one of the process that started this guard. The number may be held by another program now, which holds no lock |
| Any other exit code, a crash, killed | Yes. Windows does not say who killed it, so “End task” on the background process alone counts as a loss |

**Limits.** At most 5 new starts within an hour, after 2, 4, 8, 16 and 32 seconds. The guard and the server share the count (`kernel/losses.py`). Then it stays
ended, the log and the interface say so, and a person starts it by opening the program or with “Start it”. One lock allows one background process, another one guard.

**Not covered.** (Until BUG-150 this also held for a background process that ended in the seconds before its guard first looked.) When background process and guard are killed in the same moment and no interface runs, nothing comes back until the program is opened.
Only Windows has a guard; other systems were never tried.
