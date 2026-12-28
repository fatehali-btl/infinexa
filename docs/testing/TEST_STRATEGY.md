# Test strategy

| Kind | Where | Real or simulated |
|---|---|---|
| Rules, model, editing, borders between parts | `test_domain.py`, `test_editing.py`, `test_architecture.py` | Real |
| Actions, crash, cancel, duplicates | `test_engine.py` | Real files, Git, processes in temporary folders |
| Schedule and files | `test_scheduling.py` | Real, with a clock of the test |
| Background process | `test_process.py` | Real second process that is really killed |
| AI | `test_ai.py` | **Simulated** servers and a stand-in for the Claude Code command |
| Apps and generated interface | `test_apps.py`, `web/e2e` | Real files, Git and browser. No AI |
| Web server | `test_server.py` | Real HTTP, partly a real second process |
| Extensions | `test_extensions.py`, `service.spec.ts` | Packages real. Service desk and Jira are **simulated** servers |
| Web interface | `web/e2e` in Edge, `web/src/units.test.ts` | Real server, agent and browser |
| Accessibility, sizes, themes | `looks.spec.ts` | Real browser with axe |
| Rules and documents | `scripts/rules.py check` | Links, paths and commands |
| First window | `test_ui.py` | Real controls with clicks and keys, without a screen |
| Data, keys, sign-in, whole program | `test_product.py` | Real Credential Manager and registry, under test names |
| n8n | `test_n8n_live.py` | **Real n8n**. Outside sites are simulated and named so |
| Package | `scripts/package.py`, `check_install.py`, `check_window.py`, `check_lifecycle.py` | The real program without Python in its path |
| Performance | `scripts/benchmark.py` | Both products in turn, own data folders |

`.\dev.ps1 test` runs all of this except the live tests, in parts that run at the same time. `unit`, `integration`, `ui` and `package` run one part. Nothing appears on the desktop.

Rules: a failure is investigated, never skipped. No test touches the data of the user. Windows of the tests are thrown away and
Python tidies up after each, because that finds ownership faults. Live tests need `.\dev.ps1 services` once.
