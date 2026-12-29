"""Checks an installed copy by really using it, in a data folder of its own. Used for the packaged program.

--self-check <folder> writes report.json there and returns 0 when everything worked.
"""

import json
import os
import sys
import time
import traceback
from collections.abc import Callable
from pathlib import Path

from infinexa.kernel import places


def main(args: list[str]) -> int:
    folder = Path(args[0]).resolve() if args else Path.cwd() / 'self-check'
    home = folder / 'home'
    home.mkdir(parents=True, exist_ok=True)
    os.environ[places.VARIABLE] = str(home)
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    results: dict[str, dict] = {}

    def check(name: str, act: Callable[[], object]) -> None:
        begun = time.perf_counter()
        try:
            detail, good = act(), True
        except Exception:  # noqa: BLE001  The report says what failed.
            detail, good = traceback.format_exc(limit=4), False
        results[name] = {'ok': good, 'ms': round((time.perf_counter() - begun) * 1000), 'detail': str(detail or '')}

    from infinexa.ai.providers import Stop
    from infinexa.app.services import Services
    from infinexa.domain.workflow import Step, Workflow

    services = Services(home)
    source, copies = folder / 'source', folder / 'copies'
    source.mkdir(exist_ok=True)
    copies.mkdir(exist_ok=True)
    (source / 'मेरी फ़ाइल.txt').write_text('नमस्ते', encoding='utf-8')
    run = ''

    def agent() -> str:
        services.agent.ensure()
        return str(services.agent.state())

    def back_up() -> None:
        nonlocal run
        step = Step(id='back_up', capability='files.backup', params={'folder': str(source), 'destination': str(copies), 'keep': 2})
        saved = services.save(Workflow(name='Self check', steps=(step,)))
        services.approve(services.review(saved.id))
        run = services.start(saved.id)
        end = time.monotonic() + 60
        while not services.runs.get(run).finished:
            if time.monotonic() > end:
                raise TimeoutError('The run did not end.')
            time.sleep(0.05)
        if services.runs.get(run).state != 'Completed' or not list(copies.rglob('मेरी फ़ाइल.txt')):
            raise ValueError(str(services.runs.steps(run)))

    def assistant() -> str:
        talk = services.conversations.create()
        services.assistant.say(talk, f'Back up "{source}" to "{copies}" every day at 8 PM', [])
        services.assistant.answer(talk, lambda text: None, Stop())
        draft = services.assistant.draft(talk)
        if draft is None or draft.trigger.kind != 'schedule':
            raise ValueError('No draft was made.')
        return draft.name

    def screens() -> str:
        from PySide6.QtWidgets import QApplication

        from infinexa.ui.toolkit.design import apply_theme
        from infinexa.ui.window import PAGES, Window

        app = QApplication.instance() or QApplication(sys.argv[:1])
        window = Window(services)
        window.show()
        for mode in ('Light', 'Dark'):
            apply_theme(mode)
            for name, _, _ in PAGES:
                window.go(name)
                app.processEvents()
            window.go('builder', new=True)
            window.go('run', run=run)
            app.processEvents()
            window.grab().save(str(folder / f'{mode.lower()}.png'))
        window.hide()
        return f'{len(window.pages)} pages'

    def password() -> None:
        """A backup with a password, made and opened with the OpenSSL that this program carries."""
        from infinexa.persistence import backups, sealed

        if why := sealed.missing():
            raise OSError(why)
        made = backups.keep(services.root, 'only for this check')
        if not made['sealed'] or not sealed.is_sealed(backups.kept_file(services.root, made['name'])):
            raise ValueError('The backup is not encrypted.')

    def providers() -> str:
        # The libraries of the online services must be in the package, although nothing is sent.
        import anthropic
        import langgraph.graph

        return f'anthropic {anthropic.__version__}, {langgraph.graph.__name__}'

    def secrets() -> None:
        services.vault.set('self-check', 'geheim-ß')
        try:
            if services.vault.get('self-check') != 'geheim-ß':
                raise ValueError('A secret was not read back.')
        finally:
            services.vault.remove('self-check')

    def again() -> str:
        # The second start finds what the first one left.
        if not services.agent.quit():
            raise TimeoutError('The background process did not end.')
        return agent()

    def interface() -> str:
        """The real server of this program, asked over HTTP like a browser does, and then ended with everything."""
        import re
        import subprocess

        import httpx

        from infinexa.kernel.itself import command
        from infinexa.server.main import _ask, finish

        server = subprocess.Popen(command('--no-window'), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        limit = time.monotonic() + 40
        while True:
            try:
                found = _ask(home, 'ticket')
                break
            except Exception:
                if time.monotonic() > limit:
                    raise
                time.sleep(0.1)
        with httpx.Client(base_url=found['base'], follow_redirects=True, trust_env=False, timeout=20) as page:
            text = page.get('/open', params={'ticket': found['ticket']}).raise_for_status().text
            script = re.search(r'src="(/assets/[^"]+[.]js)"', text)
            if not script or len(page.get(script[1]).raise_for_status().content) < 100_000:
                raise ValueError('The interface is not in this program.')
            extensions = page.get('/api/extensions').raise_for_status().json()
            if 'Service desk' not in str(extensions):
                raise ValueError('The extensions are not in this program.')
        if finish(home) or server.wait(20):
            raise TimeoutError('The program did not end.')
        return found['base']

    parts = {'agent': agent, 'backup': back_up, 'backup with a password': password, 'secrets': secrets, 'second start': again, 'assistant': assistant}
    parts |= {'providers': providers, 'screens': screens, 'interface': interface}
    for name, act in parts.items():
        check(name, act)
    good = all(r['ok'] for r in results.values())
    (folder / 'report.json').write_text(json.dumps({'ok': good, 'checks': results}, indent=2, ensure_ascii=False), encoding='utf-8')
    return 0 if good else 1
