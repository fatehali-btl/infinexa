"""Finds the engineering rules for changed files and keeps the entry points of the coding tools in step.

python scripts/rules.py for changed          rules for the changes in the working tree
python scripts/rules.py for <file> …         rules for these files
python scripts/rules.py write                write the index and the entry points of Claude Code and Cursor
python scripts/rules.py check                fail when a rule, a link or an entry point is wrong

The rules are in docs/engineering. The head of each file says for which paths it is and what to run. Everything else is made from that.
"""

import io
import re
import subprocess
import sys
from dataclasses import dataclass
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / 'docs' / 'engineering'
SECTIONS = ('Purpose', 'Mandatory', 'Recommended', 'Prohibited', 'Shared components and services', 'Definition of done', 'Related rules')
AREAS = 46
MADE = '<!-- Made by scripts/rules.py from docs/engineering. Change the rule, then run: python scripts/rules.py write -->'


@dataclass(frozen=True)
class Rule:
    name: str
    title: str
    covers: str
    paths: tuple[str, ...]
    checks: tuple[str, ...]
    text: str

    def fits(self, file: str) -> bool:
        return any(pattern(p).fullmatch(file) for p in self.paths)


@cache
def pattern(glob: str) -> re.Pattern[str]:
    """** is any folders, * is anything inside one."""
    parts = re.split(r'(\*\*/|\*\*|\*)', glob)
    return re.compile(''.join({'**/': '(?:.*/)?', '**': '.*', '*': '[^/]*'}.get(p, re.escape(p)) for p in parts))


def load() -> list[Rule]:
    found = []
    for path in sorted(RULES.glob('[0-9][0-9]-*.md')):
        text = path.read_text(encoding='utf-8')
        head = re.match(r'---\n(.*?)\n---\n# ([^\n]+)\n', text, re.S)
        if not head:
            raise SystemExit(f'{path.name} has no head with covers, paths and checks.')
        lists: dict[str, list[str]] = {}
        key = ''
        for line in head[1].splitlines():
            if line.startswith('  - '):
                lists[key].append(line[4:].strip().strip('"'))
            else:
                key, _, value = line.partition(':')
                lists[key] = [value.strip()] if value.strip() else []
        found.append(Rule(path.stem, head[2], lists['covers'][0], tuple(lists['paths']), tuple(lists['checks']), text))
    return found


def git(*args: str) -> list[str]:
    done = subprocess.run(['git', *args], cwd=ROOT, capture_output=True, check=True)
    return [f for f in done.stdout.decode('utf-8').split('\0') if f]


def project_files() -> list[str]:
    return git('ls-files', '-z', '--cached', '--others', '--exclude-standard')


def changed_files() -> list[str]:
    # The first letters are the state. A renamed file is followed by its old name, which does no harm here.
    return [f[3:] if re.match(r'.. ', f) else f for f in git('status', '--porcelain', '-z', '--untracked-files=all')]


def outputs(rules: list[Rule]) -> dict[Path, str]:
    """Every file that is made from the rules."""
    index = [
        '# Rule index', '', MADE, '',
        'Read [00-global](00-global.md) and then only the rules whose paths fit your files. `python scripts/rules.py for changed` picks them.', '',
        '| Rule | Areas | Paths | Checks |', '|---|---|---|---|',
    ]  # fmt: skip
    for r in rules:
        index.append(f'| [{r.title}]({r.name}.md) | {r.covers} | {"<br>".join(f"`{p}`" for p in r.paths)} | {"<br>".join(f"`{c}`" for c in r.checks)} |')
    index += [
        '', 'Each area has one file and one number, 00 to 45.', '',
        '## Typical changes', '', '| Change | Example file | Rules |', '|---|---|---|',
    ]  # fmt: skip
    for what, file in EXAMPLES.items():
        index.append(f'| {what} | `{file}` | {", ".join(f"[{r.name}]({r.name}.md)" for r in rules if r.fits(file))} |')
    made = {RULES / 'RULE_INDEX.md': '\n'.join(index) + '\n', ROOT / 'CLAUDE.md': f'{MADE}\n\n@AGENTS.md\n'}
    for r in rules[1:]:
        globs = '\n'.join(f'  - "{p}"' for p in r.paths)
        body = f'Before you change these files, read and follow `docs/engineering/{r.name}.md`. It is the only place where the rules are written.\n'
        made[ROOT / f'.claude/rules/{r.name}.md'] = f'---\npaths:\n{globs}\n---\n{MADE}\n\n# {r.title}\n\n{body}'
        made[ROOT / f'.cursor/rules/{r.name}.mdc'] = f'---\ndescription: {r.title}\nglobs: {",".join(r.paths)}\nalwaysApply: false\n---\n{body}'
    first = 'Read and follow `AGENTS.md` and `docs/engineering/00-global.md`.\n'
    made[ROOT / '.cursor/rules/00-global.mdc'] = f'---\ndescription: Global rules\nalwaysApply: true\n---\n{first}'
    return made


EXAMPLES = {
    'A button': 'web/src/pages/Home.tsx',
    'A new address of the API': 'src/autopilot_next/server/api.py',
    'A table': 'src/autopilot_next/persistence/database.py',
    'An AI provider': 'src/autopilot_next/ai/providers.py',
    'A new action on the computer': 'src/autopilot_next/agent/operations/control.py',
    'A block of the generated interface': 'web/src/view/AppView.tsx',
    'A setting': 'src/autopilot_next/domain/preferences.py',
    'An extension': 'src/autopilot_next/extensions/manifest.py',
}


def problems(rules: list[Rule]) -> list[str]:
    found = []
    names, files = {r.name for r in rules}, project_files()
    numbers = [int(n) for r in rules for n in re.findall(r'(?:^|, )(\d\d) ', r.covers)]
    found += [f'Area {n:02} is in {numbers.count(n)} rules' for n in range(AREAS) if numbers.count(n) != 1]
    for r in rules:
        found += [f'{r.name}: section “{s}” is missing or empty' for s in SECTIONS if not re.search(rf'^## {s}\n\n\S', r.text, re.M)]
        found += [f'{r.name}: nothing fits the path {p}' for p in r.paths if not any(pattern(p).fullmatch(f) for f in files)]
        for command in r.checks:
            found += [f'{r.name}: {t} does not exist' for t in re.findall(r'(?:tests|scripts)/\w+\.py', command) if not (ROOT / t).is_file()]
        # Names of files in the text must exist somewhere, so that a rule does not outlive the code.
        for name in re.findall(r'`([\w/.-]+\.(?:py|tsx?|ps1|md))`', r.text):
            if not any(f == name or f.endswith('/' + name) for f in files):
                found.append(f'{r.name}: there is no file {name}')
    for f in files:
        if re.match(r'(src|web|tests|scripts|packaging)/', f) and not any(r.fits(f) for r in rules if r.name in names - {'00-global'}):
            found.append(f'No rule but the global one fits {f}')
    for page in [ROOT / f for f in files if f.endswith('.md') and not f.startswith('src/')]:
        if not page.is_file():
            continue
        for link in re.findall(r'\]\(([^)\s#]+)(?:#[^)]*)?\)', page.read_text(encoding='utf-8')):
            if '://' not in link and not (page.parent / link).exists():
                found.append(f'{page.relative_to(ROOT).as_posix()}: the link {link} leads nowhere')
    wanted = outputs(rules)
    for path, text in wanted.items():
        if not path.is_file() or path.read_text(encoding='utf-8') != text:
            found.append(f'{path.relative_to(ROOT).as_posix()} is not up to date. Run: python scripts/rules.py write')
    for folder in ('.claude/rules', '.cursor/rules'):
        found += [f'{p.relative_to(ROOT).as_posix()} belongs to no rule' for p in (ROOT / folder).glob('*') if p not in wanted]
    return found


def main(args: list[str]) -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding='utf-8')
    rules = load()
    match args:
        case ['write']:
            for path, text in outputs(rules).items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding='utf-8', newline='\n')
        case ['check']:
            found = problems(rules)
            print('\n'.join(found) if found else f'{len(rules)} rules are complete and in step')
            return 1 if found else 0
        case ['for', *files] if files:
            files = changed_files() if files == ['changed'] else [Path(f).as_posix() for f in files]
            fitting = [r for r in rules if r.name == '00-global' or any(r.fits(f) for f in files)]
            print('Read:')
            print('\n'.join(f'  docs/engineering/{r.name}.md  {r.title}' for r in fitting))
            print('Run at the end:')
            print('\n'.join(f'  {c}' for c in dict.fromkeys(c for r in fitting for c in r.checks)))
        case _:
            print(__doc__)
            return 2
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
