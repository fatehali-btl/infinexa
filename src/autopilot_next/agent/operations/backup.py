"""Back up a folder and keep only the newest complete copies."""

import json
import shutil
import time
from pathlib import Path

from autopilot_next.agent.operations import files
from autopilot_next.agent.task import Task

# Written into a copy as its last act. A copy without it is not complete and never counts as one.
MARKER = '.autopilot-backup.json'


def backup(task: Task, a: dict, dry: bool) -> None:
    files.backup(task, a, dry)
    if dry or task.made is None:
        return
    source = str(task.folder.resolve())
    body = json.dumps({'source': source, 'finished': time.time()}, ensure_ascii=False)
    (task.made / MARKER).write_text(body, encoding='utf-8')
    if a['keep']:
        _prune(task, Path(a['destination']), source, a['keep'])


def complete_copies(destination: Path, source: str) -> list[Path]:
    """Complete copies of this source, the newest first. Anything a person put here is left out."""
    found = []
    for path in destination.iterdir():
        if path.is_symlink() or path.is_junction() or not path.is_dir():
            continue
        try:
            note = json.loads((path / MARKER).read_text(encoding='utf-8'))
            if note['source'] == source:
                found.append((float(note['finished']), path))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return [path for _, path in sorted(found, reverse=True)]


def _prune(task: Task, destination: Path, source: str, keep: int) -> None:
    for old in complete_copies(destination, source)[keep:]:
        task.check()
        # Without the marker first, a removal that is cut off cannot leave a copy that looks complete.
        (old / MARKER).unlink()
        shutil.rmtree(files.any_length(old))
        task.log(f'Removed the old copy {old.name}')
