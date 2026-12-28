# Deployment

`.\dev.ps1 build` builds the interface with Vite, makes `dist\Infinexa` with PyInstaller from hashed lock files, runs the result with
`--self-check` without Python in its path, and keeps the last good build if that fails. `dist\build.json` holds version, size, hashes and report.
`dist\Infinexa-Setup.exe` is one file that contains exactly this folder and runs its `install.ps1`; it asks at the end whether to open the program. `--quiet` shows nothing, everything else is passed on.

| | |
|---|---|
| Install | `Infinexa-Setup.exe`, or `install.ps1` in that folder: copies to `%LOCALAPPDATA%\Programs\Infinexa`, adds a start menu entry and one under Installed apps, needs no administrator |
| Update | The same script of the newer folder. It ends the running program and keeps the build before in `Infinexa-previous`. That one is given up only when the new one is in place. If it cannot finish, the build before is put back; if it was cut off, the next run puts things in order |
| The same build again | Repairs the program and keeps the build before. `BUILD.txt` tells builds of one version apart; **Settings, About** shows it |
| From the earlier name | The same. `Programs\AutoPilotStudioNext` becomes the version to go back to, and its start menu entry is replaced. Data: [DATA_ARCHITECTURE](DATA_ARCHITECTURE.md#data-of-the-earlier-name) |
| Roll back | `install.ps1 -Rollback`. If the newer version converted the database, the data from before the update are put back, automations are paused, and the newer data are kept in `backups`. When that fails, both builds stay where they were. `DATA.txt` says which data a build can open |
| Remove | Installed apps in Windows, or `install.ps1 -Uninstall`. Data and keys stay until the user deletes them |
| Check | `scripts/check_install.py` does all of this for real in folders of its own. With `--earlier <folder>` it starts from a real build of 0.4, with `--before <folder>` from a real build of the same name |

If Windows blocks the script: `powershell -ExecutionPolicy Bypass -File install.ps1`.

| Start | |
|---|---|
| `Infinexa.exe` | Server, agent and a window |
| `--browser`, `--no-window` | In the browser, or only the server. The last one prints the address with its ticket and ends with its terminal; the agent goes on |
| `--quit` | Ends server, agent and guard |
| `--agent`, `--guard`, `--apart`, `--stay` | Used by the program itself |
| `--classic` | The first window |
| `--extensions …` | Tools for authors, see [EXTENSIONS](EXTENSIONS.md) |

The server takes port 8765, or a free one when it is taken. Own identity: program name, data folder, credentials, sign-in entry. It runs beside AutoPilotStudio.

**Not done**: central server for several computers (TLS, PostgreSQL, pairing), signature, automatic updates, a clean computer, macOS and Linux
(paths, vault and locks have code for them, which never ran).
