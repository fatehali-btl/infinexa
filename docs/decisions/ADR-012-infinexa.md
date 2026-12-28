# ADR-012 The product is called Infinexa

Accepted, 2026-12-28. Decided by the owner.

**Decision.** AutoPilot Studio Next becomes Infinexa, "Describe it. Build it. Automate it." It is the same product, repository and history. Package `infinexa`,
interface `infinexa-web`, program `Infinexa.exe`, data in `%LOCALAPPDATA%\Infinexa`. The logo stays.

| Question | Decision | Why |
|---|---|---|
| Where the name stands | One file, `src/infinexa/brand.json`. `test_brand.py` fails when it stands in code elsewhere | The next change is one file |
| Data | Copied, checked and then put into use in one step ([DATA_ARCHITECTURE](../architecture/DATA_ARCHITECTURE.md#data-of-the-earlier-name)) | Renaming the folder would leave no way back |
| Two programs with the same automations | The earlier data are paused | Otherwise a schedule would start twice |
| Keys | Read under the earlier name when they are missing under the new one. Never listed or copied | Nobody enters a key again, and no secret passes through the move |
| Formats of apps and extensions, header of the agent | The new name is written, both are read | Files, workflows in n8n and programs of others exist |
| Ids of our sample extensions (`autopilot.…`), tables, preferences, webhook paths that n8n already has | Stay | Saved apps contain them, and nobody sees them |
| Publisher, website, support | Empty, and shown nowhere | The owner has not named them |
| Installer | A small program made with PyInstaller around the tested `install.ps1` | Inno Setup and NSIS are not on this computer, and this needs no new tool |

**Limits.** The program is not signed, so Windows warns about it. Work done in Infinexa does not go back into the earlier data when somebody returns to version 0.4.
