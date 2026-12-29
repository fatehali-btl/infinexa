"""What the agents of a session used: model, requests and tokens, as Claude Code wrote them down. Numbers only, never a text.

python scripts/usage.py              the newest session of this project
python scripts/usage.py <session>    another one, by its id
"""

import json
import sys
from collections import Counter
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


def title(path: Path) -> str:
    try:
        about = json.loads(path.with_suffix('.meta.json').read_text(encoding='utf-8'))
        return f'{about.get("agentType", "")}: {about.get("description", "")}'.strip(': ')[:60]
    except (OSError, ValueError, AttributeError):
        return ''


def sessions() -> list[Path]:
    """Claude Code names the folder after the one that the session began in, which can be the one above."""
    base = Path.home() / '.claude' / 'projects'
    names = {''.join(c if c.isascii() and c.isalnum() else '-' for c in str(folder)) for folder in (ROOT, ROOT.parent)}
    return sorted((f for n in names for f in (base / n).glob('*.jsonl')), key=lambda f: f.stat().st_mtime)


def main() -> int:
    wanted = sys.argv[1] if len(sys.argv) > 1 else ''
    found = [s for s in sessions() if not wanted or s.stem == wanted]
    if not found:
        print('No session was found, so nothing was measured.')
        return 1
    session = found[-1]
    agents = sorted((session.with_suffix('') / 'subagents').glob('agent-*.jsonl'))
    print(f'| Who | Model | Requests | {" | ".join(KINDS.values())} |\n|---|---|{"---|" * (len(KINDS) + 1)}')
    total: Counter[str] = Counter()
    for path, name in [(session, 'Main session'), *((a, title(a) or a.stem) for a in agents)]:
        for model, one in measure(path).items():
            if model == '<synthetic>':
                continue  # A message that Claude Code wrote itself.
            total += one
            print(f'| {name} | {model} | {one["requests"]} | {" | ".join(f"{one[k]:,}" for k in KINDS)} |')
    print(f'| All | | {total["requests"]} | {" | ".join(f"{total[k]:,}" for k in KINDS)} |')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
