"""Pictures of the real screens with example data: python scripts/screenshots.py <folder> [scale]. Nothing appears on the desktop."""

import os
import sys
import tempfile
from pathlib import Path

import quiet

quiet.ensure()
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tests')]
target = Path(sys.argv[1]).resolve()
scale = sys.argv[2] if len(sys.argv) > 2 else '1'
os.environ['QT_SCALE_FACTOR'] = scale
home = Path(tempfile.mkdtemp(prefix='pictures-', dir=ROOT / '.work'))
os.environ['INFINEXA_HOME'] = str(home / 'data')

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from helpers import approved, finished, repository
from infinexa.agent.executor import Executor
from infinexa.ai.providers import Stop
from infinexa.app.services import Services
from infinexa.domain.workflow import FileTrigger, ScheduleTrigger, Step, Workflow
from infinexa.engine.local import LocalEngine
from infinexa.kernel.vault import MemoryVault
from infinexa.ui.toolkit.design import apply_theme
from infinexa.ui.window import Window


def example(services: Services) -> dict[str, str]:
    work, copies, inbox, checked = (home / n for n in ('Documents', 'Backup', 'Invoices', 'Checked'))
    for folder in (work, copies, inbox, checked):
        folder.mkdir()
    (work / 'notes.txt').write_text('hello', encoding='utf-8')
    one, two = repository(home, 'web-shop'), repository(home, 'payments', conflict=True)
    ex = Executor(services.database, services.vault)
    engine = LocalEngine(ex)
    backup = Workflow(name='Daily backup', trigger=ScheduleTrigger(cron='0 20 * * *'), steps=(
        Step(id='back_up', capability='files.backup', params={'folder': str(work), 'destination': str(copies), 'keep': 7}),))  # fmt: skip
    merge = Workflow(name='Reverse merge my projects', on_failure='continue', steps=tuple(
        Step(id=n, title=n, capability='git.reverse_merge', params={'folder': str(p), 'source': 'main', 'target': 'feature'})
        for n, p in (('web_shop', one), ('payments', two))))  # fmt: skip
    check = Workflow(name='Check invoices that arrive', trigger=FileTrigger(folder=str(inbox), pattern='*.xlsx'), steps=(
        Step(id='check', capability='files.check_table', files_from='trigger', params={'columns': 'Date, Amount'}),
        Step(id='move', capability='files.move', after=('check',), files_from='check', params={'folder': str(checked)}),
        Step(id='sizes', title='Look at the space', capability='system.disk_space', after=('check',), when='failure', params={'folder': str(inbox)}),))  # fmt: skip
    saved = [approved(ex, w) for w in (backup, merge)]
    waiting = services.save(check)
    runs = [engine.start(s, 'Started by you', f'k{n}', []) for n, s in enumerate(saved)]
    for run in runs:
        finished(ex, run)
    talk = services.conversations.create()
    services.assistant.say(talk, 'Every day at 8 PM back up my Documents folder and keep the newest 7 copies', [])
    services.assistant.answer(talk, lambda _: None, Stop())
    return {'waiting': waiting.id, 'run': runs[1], 'talk': talk}


def main() -> None:
    app = QApplication([])
    services = Services(home / 'data', MemoryVault())
    services.agent.ensure = services.agent.quit = lambda *a, **k: True  # No background process for pictures.
    services.agent.state = lambda: {'version': '0.1.0'}
    known = example(services)
    target.mkdir(parents=True, exist_ok=True)
    apply_theme('Light')
    window = Window(services)
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    window.show()
    shots = [('home', 'home', {}), ('assistant', 'chat', {'talk': known['talk']}), ('automations', 'automations', {}), ('approvals', 'approvals', {}),
             ('review', 'review', {'ident': known['waiting']}), ('activity', 'activity', {}), ('result', 'run', {'run': known['run']}),
             ('templates', 'templates', {}), ('integrations', 'integrations', {}), ('credentials', 'credentials', {}), ('settings', 'settings', {}),
             ('diagnostics', 'diagnostics', {}), ('builder', 'builder', {'ident': known['waiting']}), ('diagram', 'builder', {'ident': known['waiting']})]  # fmt: skip
    for mode in ('Light', 'Dark'):
        apply_theme(mode)
        for name, page, about in shots:
            window.go(page, **about)
            if page == 'builder':
                window.pages['builder'].mode.setCurrentIndex(int(name == 'diagram'))
                window.pages['builder'].diagram.select('check')
                window.pages['builder'].diagram.fit()
            for _ in range(40):
                app.processEvents()
                app.thread().msleep(10)
            window.grab().save(str(target / f'{name}-{mode.lower()}.png'))
    window.deleteLater()


main()
