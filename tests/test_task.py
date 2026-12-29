"""The backlog keeps its order, and nothing leaves it without the checks and the roles that saw exactly these files."""

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
import rules  # pyright: ignore[reportMissingImports]
import task  # pyright: ignore[reportMissingImports]

BACKLOG = (
    '# B\n\nNext free numbers: TASK-901, BUG-050 <!-- next -->\n\n| ID | Kind | Prio | What | Accepted when | State |\n|---|---|---|---|---|---|\n'
    '| TASK-800 | feature | P1 | Waits | Never | Blocked: BLOCK-1 |\n| TASK-900 | change | P2 | A title | It works | Open |\n\nThe end.\n'
)


def git(place, *args):
    subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.com', *args], cwd=place, check=True, capture_output=True)


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A repository of its own with the real roles. The checks are simulated: `result` is their exit code."""
    for name, text in {'.gitignore': '.work/\n', 'src/infinexa/app/data.py': 'a = 1\n', 'docs/sdlc/BACKLOG.md': BACKLOG}.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
    git(tmp_path, 'init', '-q')
    git(tmp_path, 'add', '.')
    git(tmp_path, 'commit', '-qm', 'first')
    monkeypatch.setattr(rules, 'ROOT', tmp_path)
    monkeypatch.setattr(task, 'ROOT', tmp_path)
    monkeypatch.setattr(rules, 'problems', lambda _: [])
    monkeypatch.setattr(task.team, 'problems', lambda _: [])
    return tmp_path


@pytest.fixture
def checks(monkeypatch):
    real, ran = subprocess.run, {'code': 0, 'modes': [], 'meanwhile': lambda: None}

    def run(command, **more):
        if 'scripts/check.py' not in command:
            return real(command, **more)
        ran['modes'].append(command[2:])
        ran['meanwhile']()
        return subprocess.CompletedProcess(command, ran['code'])

    monkeypatch.setattr(task.subprocess, 'run', run)
    return ran


def change(project, text='a = 2\n', name='src/infinexa/app/data.py'):
    path = project / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def reviewed():
    for role in ('code-reviewer', 'functional-qa'):
        assert task.main(['review', role, 'pass']) == 0


def test_a_task_goes_from_the_backlog_to_the_commit(project, checks):
    assert task.main(['start', 'TASK-900']) == 0
    change(project)
    assert task.main(['done', 'TASK-900']) == 1
    reviewed()
    assert task.main(['done', 'TASK-900']) == 1, 'without the checks'
    assert task.main(['check']) == 0
    assert task.main(['done', 'TASK-900']) == 0
    assert [r[0] for r in task.rows()] == ['TASK-800']


def test_checks_and_reviews_count_for_these_files_only(project, checks):
    change(project)
    reviewed()
    task.main(['check'])
    assert not task.missing()
    change(project, 'x = 1\n', 'docs/progress/NEW.md')
    assert not task.missing(), 'records are written afterwards'
    change(project, 'a = 3\n')
    assert len(task.missing()) == 3


def test_a_refusal_or_a_failed_check_holds_the_task(project, checks):
    change(project)
    reviewed()
    checks['code'] = 1
    assert task.main(['check']) == 1
    assert len(task.missing()) == 1
    checks['code'] = 0
    task.main(['check'])
    task.main(['review', 'security-engineer', 'fail'])
    assert task.missing() == ['security-engineer refused it']


def test_what_is_committed_and_not_pushed_still_counts(project, checks):
    git(project, 'branch', 'before')
    git(project, 'branch', '--set-upstream-to=before')
    change(project)
    git(project, 'commit', '-qam', 'too early')
    assert task.files() == ['src/infinexa/app/data.py']
    git(project, 'update-ref', 'refs/remotes/origin/main', 'before')
    git(project, 'switch', '-qc', 'new')
    assert task.files() == ['src/infinexa/app/data.py'], 'a branch without an upstream'


def test_a_deleted_file_is_a_change(project):
    (project / 'src/infinexa/app/data.py').unlink()
    assert task.files() == ['src/infinexa/app/data.py']


def test_a_result_does_not_count_when_files_change_meanwhile(project, checks):
    change(project)
    checks['meanwhile'] = lambda: change(project, 'a = 9\n')
    assert task.main(['check']) == 1
    assert not task.gate()['checked']


@pytest.mark.parametrize(
    ('file', 'modes'),
    [
        ('web/src/a.tsx', [['all']]),
        ('packaging/install.ps1', [['all'], ['package']]),
        ('src/infinexa/engine/n8n/client.py', [['all', '--live']]),
    ],
)
def test_the_checks_follow_from_the_files(project, checks, file, modes):
    (project / '.runtime/n8n').mkdir(parents=True)
    change(project, name=file)
    task.main(['check'])
    assert checks['modes'] == modes


def test_a_new_task_gets_a_number_and_its_place(project, capsys):
    assert task.main(['add', 'fault', 'P0', 'It | breaks\nhere', 'It does not']) == 0
    assert task.main(['add', 'ui', 'P2', 'Prettier', 'A picture']) == 0
    assert [r[0] for r in task.rows()] == ['BUG-050', 'TASK-800', 'TASK-900', 'TASK-901']
    text = (project / 'docs/sdlc/BACKLOG.md').read_text(encoding='utf-8')
    assert 'TASK-902, BUG-051' in text
    assert '| It / breaks here |' in text
    assert text.endswith('\n\nThe end.\n')
    assert task.coming().startswith('BUG-050')


def test_the_next_task_is_the_one_in_work_and_never_a_blocked_one(project):
    assert task.coming().startswith('TASK-900')
    task.main(['block', 'TASK-900', 'no', 'account'])
    assert task.coming().startswith('Nothing is open')
    task.main(['start', 'TASK-800'])
    task.main(['add', 'fault', 'P0', 'Worse', 'Better'])
    assert task.coming().startswith('TASK-800')


@pytest.mark.parametrize(
    'given',
    [
        ['add', 'idea', 'P1', 'x', 'y'],
        ['add', 'ui', 'P7', 'x', 'y'],
        ['add', 'ui', 'P1', ' ', 'y'],
        ['add', 'ui', 'P1', 'a TITLE', 'y'],
        ['start', 'TASK-1'],
        ['done', 'TASK-1'],
        ['review', 'nobody', 'pass'],
    ],
)
def test_what_makes_no_sense_is_refused(project, given):
    before = (project / 'docs/sdlc/BACKLOG.md').read_text(encoding='utf-8')
    assert task.main(given) == 1
    assert (project / 'docs/sdlc/BACKLOG.md').read_text(encoding='utf-8') == before


def test_a_broken_line_of_the_backlog_is_found(project):
    with (project / 'docs/sdlc/BACKLOG.md').open('a', encoding='utf-8') as file:
        file.write('| BUG-001 | too short |\n| TASK-900 | change | P2 | Twice | y | Open |\n')
    assert len(task.verify()) == 2
