"""The guard of the agents and the claims of files: what one agent may write, and what none may do."""

import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
import team  # pyright: ignore[reportMissingImports]
import usage  # pyright: ignore[reportMissingImports]


@pytest.fixture
def roles(tmp_path, monkeypatch):
    monkeypatch.setattr(team, 'CLAIMS', tmp_path / 'claims.json')
    return {r.name: r for r in team.load()}


def test_a_file_has_one_writer(roles):
    assert not team.claim('backend-engineer', ['src/infinexa/app/**'])
    assert 'backend-engineer is writing' in team.claim('ai-engineer', ['src/infinexa/app/context.py'])
    assert 'backend-engineer is writing' in team.claim('database-engineer', ['src/infinexa/app/not_there_yet.py']), 'a new file counts as well'
    assert 'backend-engineer is writing' in team.claim('ai-engineer', ['src/**'])
    assert not team.claim('frontend-engineer', ['web/src/**'])
    assert not team.claim('backend-engineer', ['tests/test_server.py']), 'more for the same role'
    assert list(team.claims()) == ['backend-engineer', 'frontend-engineer'], 'what was refused is not kept'


def test_an_agent_writes_only_what_it_was_given(roles):
    team.claim('backend-engineer', ['src/infinexa/app/studio.py'])
    write = lambda role, path: team.refused(roles[role], 'Edit', {'file_path': path})  # noqa: E731
    for path in ('src/infinexa/app/studio.py', str(team.ROOT / 'src/infinexa/app/studio.py'), '.work/qa/probe.py'):
        assert not write('backend-engineer', path), path
    for path in (
        'src/infinexa/app/data.py',
        '../elsewhere.txt',
        'src/infinexa/app/../server/api.py',
        'C:/Windows/x',
        '.work/team/claims.json',
        '.git/config',
        '',
    ):
        assert write('backend-engineer', path), path
    assert write('frontend-engineer', 'src/infinexa/app/studio.py')


@pytest.mark.parametrize(
    'command',
    [
        'git commit -m x',
        'git -c user.name=x push',
        'git --no-pager stash',
        'cd web && git checkout .',
        'gh pr create',
        'pip install x',
        'npm --prefix web ci || npm install left-pad',
        'curl https://example.com/x.exe',
        'taskkill /im infinexa.exe',
        'powershell -c "Remove-Item x"',
        'ls D:/Utilities/AutoPilotStudio',
        'python -m pytest tests',
        'npx playwright test',
        'echo x > src/infinexa/app/data.py',
        'sed -i s/a/b/ src/infinexa/app/data.py',
        'rm -rf src',
        'cp a.txt docs/x.md',
        'echo x | tee -a README.md',
        'cat a >> AGENTS.md',
        'python scripts/team.py claim functional-qa src/x.py',
        'python scripts/task.py review code-reviewer pass',
        '.venv/Scripts/python.exe scripts/task.py done TASK-318',
        'python scripts/clean.py --hours 0 --del',
        'echo x > .work/team/gate.json',
        'cat > web/src/new.ts <<E\nx\nE',
        'cat > .work/x.py <<E\na > b\nE\nrm README.md',
        'echo x > "docs/a b.md"',
        'echo "x" > README.md && echo "done"',
        'sed -i "s/a/b/" src/infinexa/app/data.py && echo "ok"',
        "sed 's/a/b/' -i README.md",
        "sed -e 's/a/b/' -i README.md",
        'sed --in-place s/a/b/ README.md',
        'for f in a b; do rm src/$f; done',
        'if true; then rm README.md; fi',
        'ls src | xargs rm',
        'find src -name "*.py" -delete',
        'F=src; rm -rf $F',
        '.venv/Scripts/python.exe -m ruff format src',
        'npx eslint web/src --fix',
        'python scripts/rules.py write',
        'curl -o README.md http://127.0.0.1:8000/',
        'git -C "a b" commit -m x',
        'git update-index --assume-unchanged x',
        'git diff --output=README.md',
        'git branch new',
        'git tag v1',
        'npm --prefix web install x',
        'cmd //c del README.md',
        'echo $(git push)',
        'cd docs && mkdir .work',
        'ls\nrm README.md',
        "echo 'not closed",
        'python -m pytest tests; echo "scripts/quiet.py"',
        '(cd web && npx tsc --noEmit) && touch src/new.ts',
        'npx --prefix web eslint --fix src',
        'D=.work/a; D=$(pwd)/src; rm -rf $D',
        'npx --no-install eslint --fix src',
        'npx --prefix web playwright test',
        'python -u -m pytest tests',
        'python -X utf8 -m pytest tests',
        'env -u X rm README.md',
        'timeout -k 5 10 rm README.md',
        'python scripts/quiet.py --windows-ok rm README.md',
        'diff <(git stash) x',
        """echo "$(git commit -m 'a (b)')\"""",
        'ruff check --fix-only src',
        'sort x -o README.md',
        'python -m json.tool a.json README.md',
        'node web/node_modules/eslint/bin/eslint.js --fix src',
        'find . -name "*.md" -exec rm {} \\;',
        'git config user.name x',
        'git branch --list && git branch x',
    ],
)
def test_the_shell_is_no_way_around(roles, command):
    for name in ('functional-qa', 'backend-engineer'):
        assert team.refused(roles[name], 'Bash', {'command': command}), command


@pytest.mark.parametrize(
    'command',
    [
        'git status --short',
        'git diff HEAD~1 -- src',
        'git --no-pager log -3',
        'git show HEAD:src/infinexa/app/data.py',
        'grep -rn "x" src 2>/dev/null | head',
        'grep pytest pyproject.toml',
        '.venv/Scripts/python.exe scripts/quiet.py .venv/Scripts/python.exe -m pytest tests/test_server.py -q -n 6 > .work/qa/out.txt 2>&1',
        'python scripts/rules.py for changed',
        'mkdir -p .work/qa && cat > .work/qa/probe.py <<E',
        'python .work/qa/probe.py',
        "cat > .work/qa/p.py <<'E'\nprint(1 > x)\nrm(y)\nE\npython .work/qa/p.py",
        'python scripts/team.py claims',
        'curl http://127.0.0.1:8000/api/state',
        'python -c "print(1 if 2 > 1 else 0)"',
        'git merge-base main HEAD',
        'git branch --show-current',
        'git stash list',
        'git config --get user.name',
        'git remote -v',
        'git worktree list',
        'git tag -l',
        'grep -rn "git commit" docs',
        'grep -n "x>y" README.md',
        "awk '$1>5' README.md",
        "sed -n '1,20p' README.md",
        'cd .work/qa && echo x > out.txt',
        'cd web && grep -rn "a" src',
        'for f in a b; do echo $f; done',
        '.venv/Scripts/python.exe -m ruff check src',
        '.venv/Scripts/python.exe -m ruff format --check src',
        'cat README.md | head -3 && echo "a; b"',
        'grep ">" README.md',
        'find src -name "*.py" -exec grep -l foo {} \\;',
        'git branch --list "x*"',
        'git branch -a --sort=-committerdate',
        'git branch --no-merged',
        'git tag --sort=-creatordate',
        'git config user.name',
        'unzip -l a.zip',
        'tar -czf .work/a.tgz src',
        'D=.work/q; mkdir -p "$D"',
        'git ls-files | xargs sed -n 1p',
        "ls # don't stop",
        '(cd web && ls) && echo x > .work/x.txt',
    ],
)
def test_reading_and_own_probes_are_allowed(roles, command):
    assert not team.refused(roles['functional-qa'], 'Bash', {'command': command}), command


def test_a_folder_that_was_entered_counts(roles):
    team.claim('frontend-engineer', ['web/src/**'])
    run = lambda command: team.refused(roles['frontend-engineer'], 'Bash', {'command': command})  # noqa: E731
    assert not run('cd web && touch src/view/New.tsx')
    assert not run('cd web; cd src && touch view/New.tsx')
    assert run('cd web && touch package.json')
    assert run('cd web && rm -rf ../src')


def test_the_guard_refuses_what_it_cannot_read(roles, monkeypatch, capsys):
    for text, name in (('nonsense', 'code-reviewer'), (json.dumps({'tool_name': 'Bash', 'tool_input': {'command': 'ls'}}), 'nobody'), ('{}', 'code-reviewer')):
        monkeypatch.setattr(sys, 'stdin', io.StringIO(text))
        assert team.guard(name) == 2
        assert 'could not read' in capsys.readouterr().err
    call = json.dumps({'tool_name': 'Bash', 'tool_input': {'command': 'ls'}})
    monkeypatch.setattr(sys, 'stdin', io.StringIO(call))
    assert team.guard('code-reviewer') == 0

    def broken():
        raise SystemExit('a role has no head')

    monkeypatch.setattr(team, 'load', broken)
    monkeypatch.setattr(sys, 'stdin', io.StringIO(call))
    assert team.guard('code-reviewer') == 2


def test_a_change_finds_who_has_to_look_at_it(roles):
    assert set(team.reviewers(['docs/progress/STATUS.md'])) == set()
    assert set(team.reviewers(['src/infinexa/app/context.py'])) == {'code-reviewer', 'functional-qa', 'security-engineer'}
    assert 'visual-qa' in team.reviewers(['web/src/pages/Home.tsx'])
    all_roles = list(roles.values())
    for file, name in (
        ('src/infinexa/app/context.py', 'ai-engineer'),
        ('src/infinexa/app/studio.py', 'backend-engineer'),
        ('web/src/App.tsx', 'frontend-engineer'),
    ):
        found = team.owner(all_roles, file)
        assert found
        assert found.name == name


def test_only_writers_can_write_and_everybody_with_a_shell_has_a_guard(roles):
    for role in roles.values():
        made = team.agent(role)
        assert ('Edit' in made.split('---')[1]) == (role.access == 'write')
        assert 'hooks:' not in made
        assert 'bypassPermissions' not in made
    hooks = json.loads(team.settings())
    assert list(hooks) == ['hooks'], 'nothing is allowed by it'
    [one] = hooks['hooks']['PreToolUse']
    assert set(one['matcher'].split('|')) >= {'Bash', 'Edit', 'Write'}
    assert one['hooks'][0]['command'].endswith('team.py" guard')


def test_each_role_names_its_own_model_and_the_strongest_is_the_exception(roles):
    models = {name: role.model for name, role in roles.items()}
    assert set(models.values()) <= {'haiku', 'sonnet', 'opus'}, 'none is inherited, and no version is named'
    assert sum(m == 'opus' for m in models.values()) <= 3
    for name, role in roles.items():
        assert f'\nmodel: {models[name]}\n' in team.agent(role)


def test_usage_counts_an_answer_once_and_shows_no_text(tmp_path):
    part = {'message': {'id': 'a', 'model': 'm', 'usage': {'output_tokens': 5, 'input_tokens': 2}, 'content': 'private'}}
    whole = {'message': part['message'] | {'usage': {'output_tokens': 9, 'input_tokens': 2, 'cache_read_input_tokens': None}}}
    file = tmp_path / 'agent.jsonl'
    file.write_text('\n'.join([json.dumps(part), json.dumps(whole), json.dumps({'message': 'x'}), '[]', '{"mess']), encoding='utf-8')
    found = usage.measure(file)
    assert found == {'m': {'requests': 1, 'output_tokens': 9, 'input_tokens': 2, 'cache_creation_input_tokens': 0, 'cache_read_input_tokens': 0}}


@pytest.mark.parametrize(
    ('who', 'command', 'code'),
    [
        ('functional-qa', 'git stash', 2),
        ('functional-qa', 'echo x > src/probe.txt', 2),
        ('functional-qa', 'mkdir -p .work/qa && echo ok > .work/qa/a.txt', 0),
        (None, 'git stash', 0),
        ('general-purpose', 'git stash', 0),
        ('../roles', 'git stash', 0),
    ],
)
def test_the_hook_of_the_project_holds_our_agents_and_nobody_else(roles, monkeypatch, who, command, code):
    call = {'tool_name': 'Bash', 'tool_input': {'command': command}} | ({'agent_type': who} if who else {})
    monkeypatch.setattr(sys, 'stdin', io.StringIO(json.dumps(call)))
    assert team.guard() == code


def test_the_hook_of_the_project_never_locks_out_the_main_session(monkeypatch):
    monkeypatch.setattr(sys, 'stdin', io.StringIO('nonsense'))
    assert team.guard() == 0
    monkeypatch.setattr(sys, 'stdin', io.StringIO('{"agent_type": "code-reviewer" cut off'))
    assert team.guard() == 2


def test_an_agent_only_looks_at_the_parallel_work(roles):
    said = lambda command: team.refused(roles['functional-qa'], 'Bash', {'command': command})  # noqa: E731
    assert not said('python scripts/parallel.py board')
    for command in ('python scripts/parallel.py new TASK-001', 'python scripts/parallel.py integrate TASK-001', 'python scripts/parallel.py release TASK-001'):
        assert said(command) == 'Only the lead takes, frees and integrates tasks.'


def test_the_gate_and_the_kit_are_looked_at_by_three_roles(roles):
    for file in ('kit/engine.py', 'devkit.toml', 'scripts/hooks/pre-push', '.claude/settings.json', 'scripts/team.py', 'scripts/task.py'):
        assert set(team.reviewers([file])) == {'code-reviewer', 'functional-qa', 'security-engineer'}, file


def test_the_tables_of_an_earlier_version_are_read_without_running_it():
    old = team.tables_at("SECURITY = ('a',)\nGATE: tuple = ('b', 'c')\nSPEED = tuple(['d'])\nraise SystemExit\n")
    assert old['SECURITY'] == ('a',) and old['GATE'] == ('b', 'c') and old['SPEED'] == ('d',) and old['VISIBLE'] == ()
    assert team.tables_at('def broken(:') == dict.fromkeys(('SECURITY', 'VISIBLE', 'SPEED', 'GATE'), ())
    assert 'security-engineer' in team.reviewers(['src/x.py'], {'SECURITY': ('src/**',), 'VISIBLE': (), 'SPEED': (), 'GATE': ()})


def test_an_agent_cannot_record_the_yes_of_the_owner(roles):
    assert team.shell(roles['code-reviewer'], '.venv/Scripts/python.exe scripts/task.py yes TASK-1 x y')


def test_the_guard_closes_when_it_cannot_start_or_is_interrupted(roles, monkeypatch, tmp_path):
    scripts = Path(team.__file__).parent
    (tmp_path / 'team.py').write_text((scripts / 'team.py').read_text(encoding='utf-8'), encoding='utf-8')
    (tmp_path / 'rules.py').write_text('raise ImportError("the kit is missing")\n', encoding='utf-8')
    run = lambda *args: subprocess.run([sys.executable, str(tmp_path / 'team.py'), *args], input='{}', capture_output=True, text=True, check=False)  # noqa: E731
    assert run('guard').returncode == 2
    assert run('guard', 'code-reviewer').returncode == 2
    assert run('check').returncode != 2, 'only the guard speaks the language of the hook'

    def interrupted():
        raise KeyboardInterrupt

    monkeypatch.setattr(sys, 'stdin', io.StringIO('{"agent_type": "code-reviewer"}'))
    monkeypatch.setattr(team, 'load', interrupted)
    assert team.guard('code-reviewer') == 2
