"""Steps that run a program or script chosen by the user."""

import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

from autopilot_next.agent.operations import tool_inputs
from autopilot_next.agent.operations.base import Field, Step
from autopilot_next.agent.operations.files import incoming
from autopilot_next.agent.operations.script_review import opens_window

# File suffix and interpreter flags for each script language.
LANGUAGES = {
    'Python': ('.py', ['-I']),
    'Bash': ('.sh', ['--noprofile', '--norc']),
    'PowerShell': ('.ps1', ['-NoProfile', '-NonInteractive', '-File']),
    'Node.js': ('.js', []),
}


def interpreter(language):
    """The interpreter that comes with Windows, or '' when the user has to choose one."""
    path = Path(os.environ.get('SYSTEMROOT', 'C:/Windows')) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    return str(path) if os.name == 'nt' and language == 'PowerShell' and path.is_file() else ''


# A script names the files it made or found in the file with this variable.
OUTPUT = 'STUDIO_OUTPUT'


def reported(task, path):
    """The files a script hands to later steps. Only regular files in its working folder count."""
    try:
        names = json.loads(path.read_text(encoding='utf-8-sig'))
    except (ValueError, OSError):
        raise ValueError('The script finished, but its list of files could not be read. Later steps get no files.') from None
    # PowerShell writes a list of one as a single value.
    names = [names] if isinstance(names, str) else [] if names is None else names
    if not isinstance(names, list) or len(names) > 10000 or not all(isinstance(n, str) for n in names):
        raise ValueError('The script finished, but it did not give a list of files. Later steps get no files.')
    root = task.folder.resolve()
    files = []
    for name in names:
        file = task.folder / name
        if file.is_symlink() or not file.is_file() or not file.resolve().is_relative_to(root):
            raise ValueError(f'The script named {Path(name).name}, which is not a file in its working folder. Later steps get no files.')
        files.append(file.resolve())
    return list(dict.fromkeys(files))


@contextmanager
def file_list(task):
    """Offer the received files as a JSON list named by STUDIO_FILES.

    File names never become arguments or code, so a name cannot change what runs.
    """
    if task.files is None:
        yield
        return
    names = [str(p) for p in incoming(task)]
    with tempfile.TemporaryDirectory(prefix='studio-files-') as folder:
        path = Path(folder) / 'files.json'
        path.write_text(json.dumps(names), encoding='utf-8')
        task.env = {'STUDIO_FILES': str(path)}
        task.log(f'{len(names)} input files')
        yield


def command(task, a, dry):
    task.log('Starting ' + Path(a['program']).name + ' • Output withheld for privacy')
    with file_list(task):
        task.command([a['program'], *a['args']], custom=True)


def script(task, a, dry):
    suffix, flags = LANGUAGES[a['language']]
    with file_list(task), tempfile.TemporaryDirectory(prefix='studio-job-') as folder:
        handed = Path(folder) / 'files.json'
        task.env = {**task.env, **tool_inputs.environment(a.get('inputs', [])), OUTPUT: str(handed)}
        path = Path(folder) / ('approved' + suffix)
        path.write_text(a['script'], encoding='utf-8-sig' if suffix == '.ps1' else 'utf-8')
        task.log(
            'Running approved '
            + a['language']
            + ' script.'
            + (' Its output is saved in local history.' if getattr(task, 'capture', False) else ' Output withheld for privacy.')
        )
        try:
            task.command([a['program'], *flags, str(path)], custom=True)
        except TimeoutError as error:
            if opens_window(a['script']):
                raise TimeoutError(f'{error} The script may have been waiting for its own window to be closed.') from None
            raise
        if OUTPUT in a['script']:
            task.output = reported(task, handed) if handed.exists() else []
            task.file_count = len(task.output)
            task.log(f'{task.file_count} files for the next steps')


def check_program(a, check_resources):
    p = Path(a['program'])
    if not p.is_absolute() or (check_resources and not p.is_file()) or p.suffix.lower() in ('.bat', '.cmd'):
        raise ValueError('Select an installed executable or script interpreter.')


def check_command(a, folder, check_resources):
    check_program(a, check_resources)
    if not isinstance(a['args'], list) or not all(isinstance(s, str) and '\x00' not in s for s in a['args']):
        raise ValueError('Arguments must be a list of strings.')


def check_script(a, folder, check_resources):
    check_program(a, check_resources)
    if a['language'] not in LANGUAGES or not a['script'].strip():
        raise ValueError('Choose a language and enter a script.')
    if 'title' in a and (not a['title'].strip() or len(a['title']) > 60 or not a['title'].isprintable()):
        raise ValueError('Give the tool a plain name up to 60 characters.')
    tool_inputs.check(a.get('inputs', []), check_resources)


COMMAND = Step(
    'Command',
    'terminal',
    'Advanced',
    'Start an installed program.',
    'Working folder, executable and arguments',
    'Unrestricted program with full account permissions. Can delete files, transmit data or change settings.',
    command,
    fields=(Field('program', 'Program', 'program'), Field('args', 'Arguments (JSON array)', 'list', [])),
    check=check_command,
    summary=lambda a: a['program'],
    sensitive=True,
    manual=True,
    full_access=True,
    takes_files='optional',
)

SCRIPT = Step(
    'Script',
    'code',
    'Advanced',
    'Run Python, PowerShell, Bash or Node.js.',
    'Working folder, script and the program that runs it',
    'Full account access. Review every line. Can delete data, change settings or transmit files. No sandbox.',
    script,
    fields=(
        Field('program', 'Interpreter', 'program'),
        Field('language', 'Language', 'choice', 'Python', 'optional', tuple(LANGUAGES)),
        Field('script', 'Script', 'code', '', 'optional'),
        Field('inputs', 'Inputs', 'inputs', [], 'optional', extra=True),
        Field('title', 'Tool name', 'label', extra=True),
    ),
    check=check_script,
    summary=lambda a: tool_inputs.summary(a.get('inputs', [])) or a['program'],
    sensitive=True,
    manual=True,
    drafted=True,
    full_access=True,
    captures_output=True,
    takes_files='optional',
)
