# Settings

<!-- Made by scripts/catalogue.py. Change the code, then run: python scripts/catalogue.py write -->

Source: `domain/preferences.py`. Order of values: person, then workspace, then computer or default. A test fails when nothing uses one.

| Key | Group | Name | Default | Values | Set for | Needs |
|---|---|---|---|---|---|---|
| `appearance.theme` | Appearance | Theme | Same as the system | Same as the system, Light, Dark, High contrast | person, workspace |  |
| `appearance.density` | Appearance | Density | Comfortable | Comfortable, Compact | person, workspace |  |
| `appearance.zoom` | Appearance | Text and control size | 100 | 80 to 200 | person, workspace |  |
| `appearance.accent` | Appearance | Accent colour | Violet | Violet, Blue, Teal, Green, Rose | person, workspace |  |
| `appearance.code_size` | Appearance | Size of code | 13 | 10 to 22 | person, workspace |  |
| `appearance.motion` | Appearance | Movement | Same as the system | Same as the system, Reduced | person, workspace |  |
| `start.page` | General | Start page | Home | Home, Chat, My Apps, Activity | person, workspace |  |
| `general.dates` | General | Show times as | How long ago | How long ago, Date and time | person, workspace |  |
| `general.clock` | General | Clock | Same as the system | Same as the system, 24 hours, AM and PM | person, workspace |  |
| `navigation.labels` | General | Names in the navigation | on | on, off | person, workspace |  |
| `navigation.order` | General | Order of the navigation (kept by the interface, not on the page) | [] | list | person |  |
| `navigation.hidden` | General | Hidden in the navigation (kept by the interface, not on the page) | [] | list | person |  |
| `chat.send` | Chat | Send a message with | Enter | Enter, Ctrl+Enter | person, workspace |  |
| `chat.width` | Chat | Width of the messages | Easy to read | Easy to read, Wide, Whole window | person, workspace |  |
| `chat.follow` | Chat | Follow the answer | on | on, off | person, workspace |  |
| `chat.memory` | Chat | Use my memory | on | on, off | person |  |
| `chat.list` | Chat | Show the list of chats (kept by the interface, not on the page) | on | on, off | person |  |
| `chat.list_width` | Chat | Width of the list of chats (kept by the interface, not on the page) | 260 | 180 to 480 | person |  |
| `chat.details` | Chat | Show the draft beside the chat (kept by the interface, not on the page) | on | on, off | person |  |
| `chat.details_width` | Chat | Width of the draft (kept by the interface, not on the page) | 440 | 300 to 900 | person |  |
| `chat.suggestions` | Chat | Examples in a new chat | on | on, off | person, workspace |  |
| `apps.view` | Apps | Open an app in | Normal view | Normal view, Technical view | person, workspace |  |
| `apps.sort` | Apps | Order of my apps | Last changed | Last changed, Name | person, workspace |  |
| `apps.confirm` | Apps | Ask before an app runs | off | on, off | person, workspace |  |
| `automation.minutes` | Automation | Time limit of a new step | 10 | 1 to 240 | person, workspace |  |
| `automation.suggestions` | Automation | Suggest automations | off | on, off | person |  |
| `notifications.results` | Notifications | Tell me about results | Only problems | Every finished run, Only problems, Nothing | person, workspace |  |
| `notifications.browser` | Notifications | Also use notifications of the system | off | on, off | person |  |
| `notifications.sound` | Notifications | Play a sound | off | on, off | person |  |
| `notifications.dnd` | Notifications | Do not disturb | off | on, off | person |  |
| `notifications.quiet` | Notifications | Quiet hours | off | on, off | person |  |
| `notifications.quiet_from` | Notifications | Quiet from | 20:00 | a time | person | Quiet hours: on |
| `notifications.quiet_to` | Notifications | Quiet until | 08:00 | a time | person | Quiet hours: on |
| `privacy.drafts` | Privacy | Keep messages that I have not sent | on | on, off | person |  |
| `privacy.keep_runs` | Privacy | Keep the history of runs | For ever | For ever, One year, 90 days, 30 days | computer |  |
| `privacy.keep_chats` | Privacy | Keep chats | For ever | For ever, One year, 90 days, 30 days | computer |  |
| `security.hours` | Privacy | Sign out after | 12 | 1 to 168 | computer |  |
| `developer.on` | Developer | Developer mode | off | on, off | person |  |

Other settings are not preferences, because they concern the computer, the workspace or money, and have their own controls:

| Where | What |
|---|---|
| Settings, Shortcuts | Own keys for each command. Conflicts and keys of the browser are refused |
| Settings, Privacy | Entries of the memory, and where a person is signed in |
| Settings, Assistant | Provider, model, key (vault), consent for paid providers |
| Settings, People | Name, password, workspaces, members and roles |
| Settings, Records | List of approvals, changes and installations |
| Settings, System | Logs, end of the program |
| Devices | Start with Windows |
| Connections, Extensions | Addresses and keys of services |
| Automations | Pause all, stop all |

Protections are not settings: approval, checks of origin and the emergency stop cannot be switched off.
