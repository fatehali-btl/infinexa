# Infinexa

**Describe it. Build it. Automate it.**

Describe a task in ordinary language and get an app for it: steps, its own interface, a schedule and a report.
You review and approve every app before it runs.

## Use the program

Install it with `Infinexa-Setup.exe`, or start `Infinexa.exe` from its folder. It opens in a window of Edge or Chrome. With `--browser` it opens in your browser.

1. Describe a task under **Chat**, or choose a template.
2. Fill in what is missing and choose **Save as App**. Look at the preview, and approve.
3. Start it yourself, on a schedule, or when a file arrives. The report is in the app and under **Activity**.
4. Change it later in words, for example “Show failed repositories at the top”.

Closing the window does not end your automations. They go on in the background until the computer is switched off. **Devices** starts them
with Windows, **Automations** pauses or stops all of them. `Infinexa.exe --quit` ends everything.

- **Extensions** add abilities, for example for Excel, Jira Cloud or your own REST service: docs/architecture/EXTENSIONS.md.
- Slack, Teams, Gmail and Outlook need your own [n8n](https://n8n.io). It is not included: its licence does not
  allow that. See **Connections**, and docs/architecture/N8N_INTEGRATION.md for what the licence means for customers.
- The assistant works without any AI at first. It understands simple sentences then. Under **Settings** you can choose Claude Code, Ollama, the Claude API
  or an OpenAI-compatible service. It says before you choose what costs money.
- Your data are in `%LOCALAPPDATA%\Infinexa`. Keys are in the Windows Credential Manager.

### Coming from AutoPilot Studio Next

This product had that name up to version 0.4. The first start ends the earlier program, takes everything over and leaves the earlier data where they were,
with their automations paused. Nothing has to be entered or approved again. If an automation is running at that moment, the start says so and changes nothing.
To go back, run `install.ps1 -Rollback` from the program folder, start the earlier version and resume its automations. What was done in Infinexa stays there.

Verified on Windows 11 only.

## Develop

Python 3.12, git and Node.js 24 are needed, and Edge for the browser tests.

```powershell
.\dev.ps1 install    # Python and web libraries from the lock files, and the interface
.\dev.ps1 start      # the application from source
.\dev.ps1 services   # a separate n8n for development on port 5690
.\dev.ps1 test       # style, types, rules and tests; unit, integration, ui or package for a part, -Live for the real n8n
.\dev.ps1 build      # dist\Infinexa and dist\Infinexa-Setup.exe, checked by using them
```

Start reading with [AGENTS.md](AGENTS.md).
