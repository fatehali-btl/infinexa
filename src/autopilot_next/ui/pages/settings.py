import platform
import sys
from typing import Any

from PySide6.QtWidgets import QCheckBox, QFileDialog, QLineEdit, QWidget

from autopilot_next import __version__
from autopilot_next.ai.providers import Billing
from autopilot_next.app.agent_client import command
from autopilot_next.kernel import desktop
from autopilot_next.kernel.redaction import clean
from autopilot_next.ui.parts import Card, Page, ago, quiet
from autopilot_next.ui.toolkit.preferences import PreferenceSwitch
from autopilot_next.ui.toolkit.widgets import button, combo, label, row, write_text


class SettingsPage(Page):
    title = 'Settings'

    def __init__(self, shell):
        super().__init__(shell)
        self._ready, self._models = {}, {}

    def opened(self, **about: Any):
        self._shown = None
        self._ready, self._models = {}, {}
        self.shell.run(lambda: {n: p.ready() for n, p in self.services.assistant.providers.items()}, self._known)

    def _known(self, ready):
        self._ready = ready
        self.refresh(force=True)

    def signature(self):
        s = self.services.settings
        return str(
            (self._ready, self._models, *(s.get(n) for n in ('provider', 'model', 'paid_agreed', 'theme', 'notify', 'advanced')), desktop.opens_at_sign_in())
        )

    def build(self):
        s = self.services.settings
        self.section('Appearance')
        theme = combo(['System', 'Light', 'Dark'], s.get('theme'))
        theme.setAccessibleName('Theme')
        theme.textActivated.connect(self.shell.set_theme)
        self.body.addWidget(Card('Theme', ['System follows Windows.'], 'grid', [theme]))
        self.section('Behaviour')
        notify = combo(['All', 'Problems only', 'None'], s.get('notify'))
        notify.setAccessibleName('Notifications')
        notify.textActivated.connect(lambda text: s.set('notify', text))
        self.body.addWidget(Card('Notifications', ['Problems also stay under Activity until you have seen them.'], 'chat', [notify]))
        self.body.addWidget(
            self._switch(
                'Open when I sign in to Windows', 'Automations start by themselves only while this application runs.', desktop.opens_at_sign_in(), self.sign_in
            )
        )
        self.body.addWidget(
            self._switch('Open the editor in advanced mode', 'Shows the steps as a diagram.', s.get('advanced'), lambda on: s.set('advanced', on))
        )
        self.section('Assistant')
        self.body.addWidget(label('Only the one you choose is used. This application never changes to another one by itself.', 'muted', True))
        for name, provider in self.services.assistant.providers.items():
            self.body.addWidget(self._provider(name, provider))

    def _switch(self, title, text, on, act):
        box = QCheckBox()
        box.setChecked(on)
        box.setAccessibleName(title)
        PreferenceSwitch(box)
        box.toggled.connect(act)
        return Card(title, [text], '', [box])

    def sign_in(self, on):
        self.shell.run(lambda: desktop.open_at_sign_in(on, command('--background')), lambda _: self.refresh(force=True))

    def _provider(self, name, provider):
        s, chosen = self.services.settings, self.services.settings.get('provider') == name
        ready = self._ready.get(name)
        lines = [str(provider.billing), ready.text if ready else 'Checking…']
        right: list[QWidget] = [label('✓  In use', 'success')] if chosen else []
        if not chosen:
            use = button('Use', lambda: self.use(name, provider))
            use.setAccessibleName(f'Use {provider.title}')
            use.setEnabled(bool(ready and ready.ok))
            right.append(use)
        if provider.key_name and not self.services.vault.get(provider.key_name):
            right.insert(0, button('Add key', lambda: self.shell.go('credentials')))
        card = Card(provider.title, lines, 'computer' if provider.billing in (Billing.LOCAL, Billing.NONE) else 'cloud', right)
        if name in ('openai', 'ollama'):
            field = QLineEdit(s.get(f'{name}_address'))
            field.setAccessibleName(f'Address of {provider.title}')
            save = button('Save address', lambda: self.address(name, field.text()))
            card.words.addWidget(row(field, save))
        if chosen and name != 'guide':
            models = self._models.get(name)
            if models is None:
                card.words.addWidget(
                    row(label(f'Model: {s.get("model") or "standard"}', 'muted'), button('Choose model', lambda: self.load(name, provider)), None)
                )
            else:
                box = combo(models, s.get('model'), editable=True)
                box.setAccessibleName('Model')
                card.words.addWidget(row(box, button('Save model', lambda: self.model(name, box.currentText())), None))
        if name in s.get('paid_agreed'):
            card.words.addWidget(row(label('You agreed that each message is charged.', 'warning'), quiet('Withdraw', lambda: self.withdraw(name)), None))
        return card

    def use(self, name, provider):
        if provider.billing is Billing.PAID and not self.shell.sure(
            f'Use {provider.title}?', 'Each message is charged to your account by the provider. This application does not know the price.', 'Use it'
        ):
            return
        if provider.billing is Billing.PAID:
            self.services.assistant.agree_to_cost(name)
        self.services.assistant.choose(name)
        self.refresh()

    def withdraw(self, name):
        self.services.assistant.agree_to_cost(name, False)
        self.refresh()

    def address(self, name, text):
        self.services.settings.set(f'{name}_address', text.strip().rstrip('/'))
        self.opened()
        self.shell.toast('Saved.')

    def load(self, name, provider):
        def loaded(models):
            self._models[name] = models
            self.refresh(force=True)

        self.shell.run(provider.models, loaded)

    def model(self, name, text):
        self._models.pop(name, None)
        self.services.assistant.choose(name, text.strip())
        self.refresh()


class Diagnostics(Page):
    title = 'Diagnostics'
    subtitle = 'For finding out what is wrong. Nothing is sent anywhere.'

    def __init__(self, shell):
        super().__init__(shell)
        self._facts: list[tuple[str, str, bool]] = []
        self.head.addWidget(quiet('Check again', self.check))
        self.head.addWidget(button('Save report…', self.export))

    def opened(self, **about: Any):
        self.check()

    def check(self):
        self.shell.run(self._look, self._found)

    def _found(self, facts):
        self._facts = facts
        self.refresh(force=True)

    def _look(self):
        s = self.services
        facts = [('Version', f'{__version__}, Python {platform.python_version()}', True), ('System', f'{platform.system()} {platform.version()}', True)]
        try:
            state = s.agent.state()
            facts.append(('Background process', f'Runs, version {state["version"]}', state['version'] == __version__))
        except ValueError as error:
            facts.append(('Background process', str(error), False))
        broken = s.integrity()
        facts.append(('Data', broken or 'In order', not broken))
        if s.n8n_known():
            good, text = s.agent.check_n8n()
            facts.append(('n8n', text, good))
        else:
            facts.append(('n8n', 'Not connected. Only business services need it.', True))
        provider = s.assistant.provider
        ready = provider.ready()
        facts.append((f'Assistant: {provider.title}', ready.text, ready.ok))
        facts.append(('Starts when you sign in', 'Yes' if desktop.opens_at_sign_in() else 'No', True))
        return facts

    def signature(self):
        return str(self._facts)

    def build(self):
        if not self._facts:
            self.empty('Checking…')
        for title, text, good in self._facts:
            self.body.addWidget(Card(title, [text], '', [label('✓  Good' if good else '!  Look here', 'success' if good else 'danger')]))
        if (self.services.root / 'logs').is_dir():
            self.body.addWidget(row(quiet('Open logs folder', lambda: desktop.show_folder(self.services.root / 'logs')), None))
        entries = self.services.audit(40)
        if entries:
            self.section('What was decided')
            for at, event, detail in entries:
                self.body.addWidget(label(f'{ago(at)}  ·  {event}  {detail}', 'small', True))

    def report(self):
        lines = [f'{title}: {text}' for title, text, _ in self._facts]
        for name in ('window.log', 'agent.log'):
            path = self.services.root / 'logs' / name
            if path.exists():
                lines += ['', f'--- {name}', *path.read_text(encoding='utf-8', errors='replace').splitlines()[-300:]]
        return clean('\n'.join(lines))

    def export(self):
        path = QFileDialog.getSaveFileName(self, 'Save report', 'autopilot-report.txt', 'Text (*.txt)')[0]
        if path:
            write_text(path, self.report())
            self.shell.toast('Saved. Read it before you send it to somebody.')


if sys.platform != 'win32':
    SettingsPage.subtitle = 'Starting at sign-in is available only on Windows.'
