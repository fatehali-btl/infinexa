# Deployment

`.\dev.ps1 build` builds the interface with Vite, makes `dist\AutoPilotStudioNext` with PyInstaller from hashed lock files, runs the result with
`--self-check` without Python in its path, and keeps the last good build if that fails. `dist\build.json` holds version, size, hash and report.

| | |
|---|---|
| Install | `install.ps1` in that folder: copies to `%LOCALAPPDATA%\Programs`, adds a start menu entry, needs no administrator |
| Update | The same script of the newer folder. It ends the running program and keeps the version before. If it cannot finish, the version before is put back |
| Roll back | `install.ps1 -Rollback`. If the newer version changed the database, the older one refuses to open it, and says so |
| Remove | `install.ps1 -Uninstall`. Data and keys stay until the user deletes them |
| Check | `scripts/check_install.py` does all of this for real in a folder of its own |

If Windows blocks the script: `powershell -ExecutionPolicy Bypass -File install.ps1`.

| Start | |
|---|---|
| `AutoPilotStudioNext.exe` | Server, agent and a window |
| `--browser`, `--no-window` | In the browser, or only the server. The last one prints the address with its ticket |
| `--quit` | Ends server and agent |
| `--classic` | The first window |
| `--extensions …` | Tools for authors, see [EXTENSIONS](EXTENSIONS.md) |

The server takes port 8765, or a free one when it is taken. Own identity: program name, data folder, credentials, sign-in entry. It runs beside the earlier product.

**Not done**: central server for several computers (TLS, PostgreSQL, pairing), signature, automatic updates, a clean computer, macOS and Linux
(paths, vault and locks have code for them, which never ran).
