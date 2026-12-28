# Pending interactive verification

Only a person at a real desktop can judge these. None of them has been done for any version since 0.2, and no result may say so. They are never started
by `.\dev.ps1 test`. Before anyone does one on a computer that is in use, the person who works there has to agree.

| ID | What | Why not in the background | State |
|---|---|---|---|
| IV-1 | Keyboard focus of the window: opening, switching with Alt+Tab, closing | The hidden desktop has no input and no switching | Pending |
| IV-2 | Taskbar: icon, grouping, pinning | There is no taskbar | Pending |
| IV-3 | Two screens with different scaling | Browser tests change the size of the page, not of a screen | Pending |
| IV-4 | Notifications of the system, and their click | They would appear on the desktop of the user | Pending |
| IV-5 | A screen reader | Needs a person who listens | Pending |
| IV-6 | Copy buttons with the real clipboard | The clipboard belongs to the user | Pending |
| IV-7 | Start with Windows after a real sign-in | Changes the account and needs a new sign-in | Pending |
| IV-8 | Applications that an automation opens in front of other windows | Takes the focus on purpose | Pending |
| IV-9 | Touch on a real phone or tablet | No such device can connect yet | Pending |
| IV-10 | Closing a console window or Windows Terminal by hand after it started the program | Windows makes no console window on the hidden desktop. The terminals of Claude and Visual Studio Code were closed for real | Pending |
| IV-11 | The window comes to the front when a terminal or the setup file opened the program | The hidden desktop has no front | Pending |
