from typing import Any

from PySide6.QtWidgets import QLineEdit, QWidget

from autopilot_next.domain.capabilities import N8N
from autopilot_next.kernel.link import N8N_KEY as KEY
from autopilot_next.ui.parts import Card, Page, quiet
from autopilot_next.ui.toolkit.widgets import button, label, row

LICENCE = (
    'n8n is a separate product with its own licence. This application does not contain it. Its community licence allows use '
    'inside your own organisation. Offering it to your customers through this application needs an agreement with n8n.'
)


class Integrations(Page):
    title = 'Integrations'
    subtitle = 'Work on this computer needs none of this. Business services run through your own n8n.'

    def __init__(self, shell):
        super().__init__(shell)
        self._said, self._good = '', False
        self.address = QLineEdit()
        self.address.setPlaceholderText('http://127.0.0.1:5678')
        self.address.setAccessibleName('Address of n8n')
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setAccessibleName('API key of n8n')

    def opened(self, **about: Any):
        self.address.setText(self.services.settings.get('n8n_address') or 'http://127.0.0.1:5678')
        self.key.clear()
        self._said = ''
        self._shown = None
        if self.services.n8n_known():
            self.shell.run(self.services.agent.check_n8n, self._checked)

    def signature(self):
        return (self._said, self._good, self.services.n8n_known())

    def build(self):
        known = self.services.n8n_known()
        for field in (self.address, self.key):
            field.setParent(None)
            field.show()
        state = label(self._said or ('Checking…' if known else 'Not connected'), 'success' if self._good else 'muted', True)
        card = Card('n8n on this computer', ['Connects business services and keeps their schedules.'], 'cloud', [state])
        card.words.addWidget(label('Address', 'muted'))
        card.words.addWidget(self.address)
        card.words.addWidget(label('API key (n8n: Settings, n8n API, Create an API key)', 'muted', True))
        self.key.setPlaceholderText('Saved. Enter a new one only to replace it.' if known else 'Paste the key')
        card.words.addWidget(self.key)
        acts: list[QWidget | None] = [None]
        if known:
            acts.append(quiet('Disconnect', self.disconnect_n8n, danger=True))
        acts.append(button('Check and connect', self.connect_n8n, True))
        card.words.addWidget(row(*acts))
        self.body.addWidget(card)
        self.body.addWidget(label(LICENCE, 'small', True))
        self.section('Services')
        for c in N8N:
            needs = f'Add its account once in n8n under Credentials ({c.node.credential}).' if c.node and c.node.credential else 'Needs no account.'
            self.body.addWidget(Card(c.title, [c.summary, needs], c.icon))

    def _checked(self, result):
        self._good, self._said = result
        self.refresh()

    def connect_n8n(self):
        address, key = self.address.text(), self.key.text()
        self.key.clear()
        self.shell.run(lambda: self.services.connect_n8n(address, key), self._checked)

    def disconnect_n8n(self):
        if self.shell.sure('Disconnect n8n?', 'Automations that use it can no longer be started. They stay in n8n until you remove them there.', 'Disconnect'):
            self._said = ''
            self.shell.run(self.services.disconnect_n8n, lambda _: self.refresh(force=True))


class Credentials(Page):
    title = 'Credentials'
    subtitle = 'Keys are kept in the Windows Credential Manager. They are never shown again, logged or sent to an AI.'

    def __init__(self, shell):
        super().__init__(shell)
        self._names = [('Claude API key', 'anthropic-api-key'), ('OpenAI key', 'openai-api-key'), ('n8n API key', KEY)]

    def signature(self):
        self._saved = {name: bool(self.services.vault.get(name)) for _, name in self._names}
        return str(self._saved)

    def build(self):
        for title, name in self._names:
            saved = self._saved[name]
            field = QLineEdit()
            field.setEchoMode(QLineEdit.EchoMode.Password)
            field.setAccessibleName(title)
            field.setPlaceholderText('Enter a new key to replace the saved one' if saved else 'Paste the key')
            card = Card(title, [], 'code', [label('Saved' if saved else 'Not saved', 'success' if saved else 'muted')])
            save = button('Save', lambda n=name, f=field: self.save(n, f), True)
            save.setAccessibleName(f'Save {title}')
            acts = [field, save]
            if saved:
                remove = quiet('Remove', lambda n=name, t=title: self.remove(n, t), danger=True)
                remove.setAccessibleName(f'Remove {title}')
                acts.append(remove)
            card.words.addWidget(row(*acts))
            self.body.addWidget(card)
        self.body.addWidget(label('Accounts of Jira, Slack, Teams, Gmail and Outlook are kept by n8n, encrypted there.', 'small', True))

    def save(self, name, field):
        value = field.text().strip()
        field.clear()
        self.services.vault.set(name, value)
        self.shell.toast('Saved.')
        self.refresh(force=True)

    def remove(self, name, title):
        if self.shell.sure(f'Remove the {title}?', 'What uses it stops working until you enter it again.', 'Remove'):
            self.services.vault.remove(name)
            self.refresh(force=True)
