# Settings

<!-- Made by scripts/catalogue.py. Change the code, then run: python scripts/catalogue.py write -->

Source: `domain/preferences.py`. Order of values: project, then person, then workspace, then computer or default. A test fails when nothing uses one.

| Key | Group | Name | Default | Values | Set for | Needs |
|---|---|---|---|---|---|---|
| `appearance.theme` | Appearance, Colours | Theme | Same as the system | Same as the system, Light, Dark, High contrast | person, workspace |  |
| `appearance.accent` | Appearance, Colours | Accent colour | Violet | Violet, Blue, Teal, Green, Rose | person, workspace |  |
| `appearance.density` | Appearance, Layout | Density | Comfortable | Comfortable, Compact | person, workspace |  |
| `navigation.labels` | Appearance, Layout | Names in the navigation | on | on, off | person, workspace |  |
| `appearance.zoom` | Appearance, Text and movement | Text and control size | 100 | 80 to 200 | person, workspace |  |
| `appearance.code_size` | Appearance, Text and movement | Size of code | 13 | 10 to 22 | person, workspace |  |
| `appearance.motion` | Appearance, Text and movement | Movement | Same as the system | Same as the system, Reduced | person, workspace |  |
| `start.page` | General, Start | Start page | Home | Home, Chat, My Apps, Activity | person, workspace |  |
| `general.dates` | General, Date and time | Show times as | How long ago | How long ago, Date and time | person, workspace |  |
| `general.clock` | General, Date and time | Clock | Same as the system | Same as the system, 24 hours, AM and PM | person, workspace |  |
| `navigation.order` | General,  | Order of the navigation (kept by the interface, not on the page) | [] | list | person |  |
| `navigation.hidden` | General,  | Hidden in the navigation (kept by the interface, not on the page) | [] | list | person |  |
| `chat.send` | Chat, Writing | Send a message with | Enter | Enter, Ctrl+Enter | person, workspace |  |
| `chat.suggestions` | Chat, Writing | Examples in a new chat | on | on, off | person, workspace |  |
| `chat.width` | Chat, Reading | Width of the messages | Easy to read | Easy to read, Wide, Whole window | person, workspace |  |
| `chat.follow` | Chat, Reading | Follow the answer | on | on, off | person, workspace |  |
| `chat.memory` | Chat, Memory | Use my memory | on | on, off | person |  |
| `chat.list` | Chat,  | Show the list of chats (kept by the interface, not on the page) | on | on, off | person |  |
| `chat.list_width` | Chat,  | Width of the list of chats (kept by the interface, not on the page) | 260 | 180 to 480 | person |  |
| `chat.details` | Chat,  | Show the draft beside the chat (kept by the interface, not on the page) | on | on, off | person |  |
| `chat.details_width` | Chat,  | Width of the draft (kept by the interface, not on the page) | 440 | 300 to 900 | person |  |
| `apps.view` | Apps, My apps | Open an app in | Normal view | Normal view, Technical view | person, workspace, project |  |
| `apps.sort` | Apps, My apps | Order of my apps | Last changed | Last changed, Name | person, workspace |  |
| `apps.confirm` | Apps, Running | Ask before an app runs | off | on, off | person, workspace, project |  |
| `automation.minutes` | Automation, New steps | Time limit of a new step | 10 | 1 to 240 | person, workspace, project |  |
| `automation.suggestions` | Automation, Suggestions | Suggest automations | off | on, off | person |  |
| `notifications.results` | Notifications, Messages | Tell me about results | Only problems | Every finished run, Only problems, Nothing | person, workspace |  |
| `notifications.browser` | Notifications, Messages | Also use notifications of the system | off | on, off | person |  |
| `notifications.sound` | Notifications, Messages | Play a sound | off | on, off | person |  |
| `notifications.dnd` | Notifications, Quiet times | Do not disturb | off | on, off | person |  |
| `notifications.quiet` | Notifications, Quiet times | Quiet hours | off | on, off | person |  |
| `notifications.quiet_from` | Notifications, Quiet times | Quiet from | 20:00 | a time | person | Quiet hours: on |
| `notifications.quiet_to` | Notifications, Quiet times | Quiet until | 08:00 | a time | person | Quiet hours: on |
| `privacy.drafts` | Privacy, What is kept | Keep messages that I have not sent | on | on, off | person |  |
| `privacy.keep_runs` | Privacy, What is kept | Keep the history of runs | For ever | For ever, One year, 90 days, 30 days | computer |  |
| `privacy.keep_chats` | Privacy, What is kept | Keep chats | For ever | For ever, One year, 90 days, 30 days | computer |  |
| `privacy.keep_backups` | Privacy, What is kept | Keep backups on this computer | All | All, The newest 10, The newest 5, The newest 3 | computer |  |
| `security.hours` | Privacy, Signing in | Sign out after | 12 | 1 to 168 | computer |  |
| `developer.on` | Developer, Extensions | Developer mode | off | on, off | person |  |

Other settings are not preferences, because they concern the computer, the workspace or money, and have their own controls:

| Where | What |
|---|---|
| Settings, Shortcuts | Own keys for each command. Conflicts and keys of the browser are refused |
| Settings, Privacy | Entries of the memory, and where a person is signed in |
| Settings, Assistant | Provider, model, key (vault), consent for paid providers |
| Settings, People | Name, password, workspaces, members and roles |
| Settings, Records | List of approvals, changes and installations |
| Settings, General | Order of the places in the navigation, and which are shown |
| Settings, System | Way to the background process, end of the interface |
| Settings, About | Version and place of the data |
| Devices | Start with Windows |
| Connections, Extensions | Addresses and keys of services |
| Automations | Pause all, stop all |

Protections are not settings: approval, checks of origin and the emergency stop cannot be switched off.
