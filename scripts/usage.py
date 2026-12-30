"""What the agents of a session used: model, requests and tokens, as Claude Code wrote them down. Numbers only, never a text.

python scripts/usage.py              the newest session of this project
python scripts/usage.py <session>    another one, by its id
"""

import contextlib
import io
import json
import os
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KINDS = {'output_tokens': 'written', 'input_tokens': 'read anew', 'cache_creation_input_tokens': 'put in cache', 'cache_read_input_tokens': 'read from cache'}


def measure(path: Path) -> dict[str, Counter[str]]:
    """The tokens of each model in one file. An answer stands there once for each of its parts, with the same id, so only the last one counts."""
    answers: dict[str, tuple[str, dict]] = {}
    with path.open(encoding='utf-8') as lines:
        for line in lines:
            try:
                message = json.loads(line).get('message')
            except (ValueError, AttributeError):
                continue  # The last line can be half written while the agent works.
            if isinstance(message, dict) and isinstance(message.get('usage'), dict) and message.get('id'):
                answers[message['id']] = (str(message.get('model', 'unknown')), message['usage'])
    found: dict[str, Counter[str]] = {}
    for model, usage in answers.values():
        one = found.setdefault(model, Counter())
        one['requests'] += 1
        for kind in KINDS:
            one[kind] += int(usage.get(kind) or 0)
    return found


@dataclass
class Agent:
    """What Claude Code wrote down about one agent."""

    name: str
    role: str
    title: str
    path: Path
    wrote: set[str]
    # When, and what it handed over at the end. Never what it was told, nor what it said while it was still at work.
    answers: list[tuple[str, str]]
    first: str
    last: str
    # Only the IDs of tasks that it was first told of, and the marks that it was asked about, also later. Nothing else of what it was told is kept.
    about: frozenset[str] = frozenset()
    # Seconds at work. A pause of more than ten minutes, such as waiting for the next question, does not count.
    busy: float = 0.0


def _told(content: object) -> str:
    """The words to an agent, without what its own tools gave back."""
    if isinstance(content, str):
        return content
    parts = content if isinstance(content, list) else []
    return ' '.join(str(p.get('text', '')) for p in parts if isinstance(p, dict) and p.get('type') == 'text')


def read(path: Path) -> Agent:
    try:
        about = json.loads(path.with_suffix('.meta.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        about = {}
    role = str(about.get('agentType', ''))
    one = Agent(path.stem.removeprefix('agent-'), role if (ROOT / f'.claude/agents/{role}.md').is_file() else '', '', path, set(), [], '', '')
    one.title = f'{role}: {about.get("description", "")}'.strip(': ')[:60]
    before = None
    # An agent that is at work may have written half a character.
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        at, message = str(entry.get('timestamp', '')), entry.get('message')
        one.first, one.last = one.first or at, at or one.last
        with contextlib.suppress(ValueError, TypeError):
            now = datetime.fromisoformat(at)
            if before and (gap := (now - before).total_seconds()) <= 600:
                one.busy += max(0.0, gap)
            before = now
        if entry.get('type') == 'user' and isinstance(message, dict) and (told := _told(message.get('content'))):
            # Which tasks it is for is said at the start. A later question brings a new mark.
            found = re.findall(r'\b(?:TASK-\d{3,}|BUG-\d{3,}|[0-9a-f]{16})\b', told)
            one.about |= {x for x in found if not one.about or '-' not in x}
        if entry.get('type') != 'assistant' or not isinstance(message, dict):
            continue
        for part in message.get('content') or []:
            given = part.get('input') or {}
            if part.get('type') == 'text' and message.get('stop_reason') == 'end_turn':
                one.answers.append((at, part['text'].strip()))
            elif part.get('name') == 'SubagentHandback':
                one.answers.append((at, str(given.get('message', '')).strip()))
            elif part.get('name') in ('Edit', 'Write', 'NotebookEdit'):
                file = Path(os.path.normpath(str(given.get('file_path') or given.get('notebook_path') or '')))
                one.wrote.add(file.relative_to(ROOT).as_posix() if file.is_relative_to(ROOT) else file.as_posix())
    return one


def agents(session: Path | None = None, also: tuple[Path, ...] = ()) -> list[Agent]:
    """Of one session, or of all of this project. also: folders, such as other worktrees, whose sessions count too."""
    return [
        read(a)
        for s in ([session] if session else sessions(also) if also else sessions())
        for a in sorted((s.with_suffix('') / 'subagents').glob('agent-*.jsonl'))
    ]


def together(all_of_them: list[Agent]) -> int:
    """How many were open at the same time. One that waits for a further question counts as open."""
    return max((sum(a.first <= b.first <= a.last for a in all_of_them) for b in all_of_them), default=0)


def meant(role: str) -> str:
    text = (ROOT / f'.claude/agents/{role}.md').read_text(encoding='utf-8') if role else ''
    found = re.search(r'^model: (\w+)', text, re.M)
    return found[1] if found else ''


def sessions(also: tuple[Path, ...] = ()) -> list[Path]:
    """Claude Code names the folder after the one that the session began in, which can be the one above."""
    base = Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude') / 'projects'
    folders = [ROOT, ROOT.parent, *also]
    with contextlib.suppress(OSError, subprocess.CalledProcessError):
        # A session that began in the main checkout and works in a worktree writes under the name of the main one.
        main = subprocess.run(['git', 'rev-parse', '--git-common-dir'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        folders += [(ROOT / main).resolve().parent]
    names = {''.join(c if c.isascii() and c.isalnum() else '-' for c in str(folder)) for folder in folders}
    return sorted((f for n in names for f in (base / n).glob('*.jsonl')), key=lambda f: f.stat().st_mtime)


def main() -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding='utf-8')
    wanted = sys.argv[1] if len(sys.argv) > 1 else ''
    found = [s for s in sessions() if not wanted or s.stem == wanted]
    if not found:
        print('No session was found, so nothing was measured.')
        return 1
    session = found[-1]
    helpers = agents(session)
    print(f'Session {session.stem}')
    print(f'| Who | Model | Model of the role | Requests | {" | ".join(KINDS.values())} |\n|---|---|---|{"---|" * (len(KINDS) + 1)}')
    total: Counter[str] = Counter()
    for path, name, model_of_role in [(session, 'Main session', ''), *((a.path, a.title or a.name, meant(a.role)) for a in helpers)]:
        for model, one in measure(path).items():
            if model == '<synthetic>':
                continue  # A message that Claude Code wrote itself.
            total += one
            print(
                f'| {name} | {model} | {model_of_role or "–"}{"" if model_of_role in model else ", other"} | {one["requests"]} | {" | ".join(f"{one[k]:,}" for k in KINDS)} |'
            )
    print(f'| All | | | {total["requests"]} | {" | ".join(f"{total[k]:,}" for k in KINDS)} |')
    print(f'At most {together(helpers)} agents were open at the same time.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
