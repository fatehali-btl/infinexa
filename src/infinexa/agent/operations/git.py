"""Steps that work on a Git repository."""

import tempfile
import threading
from pathlib import Path

from infinexa import brand
from infinexa.agent.operations.base import Field, Step
from infinexa.agent.task import Task
from infinexa.domain.validation import valid_ref
from infinexa.kernel.outcomes import Conflict, Skip
from infinexa.kernel.status import Status

# Files that Git keeps while one of its operations is unfinished.
UNFINISHED = (
    'MERGE_HEAD',
    'REBASE_HEAD',
    'rebase-merge',
    'rebase-apply',
    'CHERRY_PICK_HEAD',
    'REVERT_HEAD',
    'sequencer',
    'BISECT_LOG',
    'index.lock',
)


def inspect(task):
    """What has not been committed. Refuses a repository that is in the middle of another operation.

    A look does not go into submodules, because each has settings of its own.
    """
    if not Path(task.git('rev-parse', '--show-toplevel')).samefile(task.folder):
        raise ValueError('Select the repository root.')
    for name in UNFINISHED:
        if (task.folder / task.git('rev-parse', '--git-path', name)).exists():
            raise Skip('Finish the existing Git operation first. ' + name)
    return task.git('status', '--porcelain', '--untracked-files=normal', f'--ignore-submodules={"dirty" if task.looks else "none"}')


def merge(task, a, dry):
    """Bring a remote branch into a local one without ever leaving that one half merged.

    The merge happens in a temporary worktree. The user's branch moves only to a result that was checked there, and
    only when nothing else has changed meanwhile.
    """
    remote, source, target = a['remote'], a['source'], a['target']
    ref = 'refs/heads/' + target
    task.log(f'Inspecting {remote}/{source} → {target}')
    if inspect(task):
        raise Skip('Local changes found. Commit or move them yourself before retrying.')
    for branch in (source, target):
        task.git('check-ref-format', 'refs/heads/' + branch)
    start = task.git('rev-parse', '--verify', ref + '^{commit}')
    task.log('Original ' + start)
    url = _address(task, remote, a.get('push'))
    task.log('Checking remote branches')
    try:
        heads = _remote_heads(task, remote, source, ref)
    except RuntimeError as failed:
        if not (task.looks and 'not allowed' in str(failed)):
            raise
        task.log('Preview only. The remote is a folder on this computer, which a preview does not ask. The run checks its branches, divergence and conflicts.')
        return Status.PREVIEW
    wanted = heads.get('refs/heads/' + source)
    if not wanted:
        raise ValueError('Source branch missing on ' + remote)
    task.log('Source ' + wanted)
    if dry:
        task.log('Preview only. No fetch, merge or push. Divergence and conflicts checked during execution.')
        return Status.PREVIEW
    _fetch(task, remote, source, ref, heads)
    if ref in heads and heads[ref] != start:
        raise Skip('Local and remote targets differ. Synchronise manually before retrying.')
    if _contains(task, start, wanted):
        task.log('Result ' + start)
        return Status.UP_TO_DATE
    result = _merged_apart(task, start, wanted)
    _move_branch(task, ref, start, result)
    if a.get('push'):
        _push(task, remote, url, result, ref)
    return Status.COMPLETED


def _address(task, remote, push):
    url = task.git('remote', 'get-url', remote)
    if url.startswith(('-', 'ext::')) or ('::' in url and '://' not in url):
        raise ValueError('Unsupported remote transport.')
    if push and task.git('remote', 'get-url', '--push', '--all', remote) != url:
        raise ValueError('Separate or multiple push destinations need manual review.')
    return url


def _remote_heads(task, remote, source, ref):
    lines = task.git('ls-remote', '--heads', remote, 'refs/heads/' + source, ref).splitlines()
    return {name: commit for commit, name in (line.split() for line in lines)}


def _fetch(task, remote, source, ref, heads):
    # Fetch objects only. A configured refspec or pruning policy must never
    # update unrelated local branches during a merge of the reviewed target.
    task.git(
        'fetch',
        '--no-tags',
        '--no-recurse-submodules',
        '--no-prune',
        '--refmap=',
        '--no-write-fetch-head',
        remote,
        'refs/heads/' + source,
        *([ref] if ref in heads else []),
    )
    if _remote_heads(task, remote, source, ref) != heads:
        raise Skip('Remote moved during fetch. Retry after review.')


def _contains(task, commit, ancestor):
    return task.git('merge-base', commit, ancestor) == ancestor


def _merged_apart(task, start, wanted):
    """Merge in a temporary worktree and return the checked result."""
    task.log('Merging in a detached worktree')
    with tempfile.TemporaryDirectory(prefix='studio-merge-') as temp:
        tree = str(Path(temp) / 'candidate')
        task.git('worktree', 'add', '--detach', tree, start)
        try:
            try:
                task.git('merge', '--no-edit', '--no-gpg-sign', wanted, cwd=tree)
            except RuntimeError as failed:
                files = task.git('diff', '--name-only', '--diff-filter=U', cwd=tree)
                if files:
                    raise Conflict('Target unchanged. Resolve manually in your own branch.\n' + files) from failed
                raise
            result = task.git('rev-parse', 'HEAD', cwd=tree)
            clean_tree = not task.git('status', '--porcelain', cwd=tree)
            if not _contains(task, result, start) or not _contains(task, result, wanted) or not clean_tree:
                raise ValueError('Candidate verification failed.')
        finally:
            # Also after a stop or a time-out, so with a clock and a stop signal of its own.
            Task(task.folder, threading.Event(), 60, task.log).git('worktree', 'remove', '--force', tree)
    task.log('Verified candidate ' + result)
    return result


def _move_branch(task, ref, start, result):
    if inspect(task) or task.git('rev-parse', ref) != start:
        raise Skip('Workspace changed. Review and retry.')
    if task.git('symbolic-ref', '-q', 'HEAD', allowed=(0, 1)) == ref:
        task.git('merge', '--ff-only', '--no-overwrite-ignore', result)
    else:
        if 'branch ' + ref in task.git('worktree', 'list', '--porcelain').splitlines():
            raise Skip('Target open in another worktree. Run from that folder.')
        # Git changes the branch only while it is still at the commit that was reviewed.
        task.git('update-ref', '-m', f'{brand.NAME} reverse merge', ref, result, start)
    if task.git('rev-parse', ref) != result:
        raise ValueError('Target changed unexpectedly. Inspect manually.')
    task.log('Local result ' + result)


def _push(task, remote, url, result, ref):
    task.log('Pushing verified commit. On rejection inspect the local merge before retrying.')
    if task.git('remote', 'get-url', '--push', '--all', remote) != url:
        raise ValueError('Push destination changed. Inspect the local merge before retrying.')
    task.git(
        '-c',
        f'remote.{remote}.mirror=false',
        'push',
        '--no-follow-tags',
        '--recurse-submodules=no',
        remote,
        result + ':' + ref,
    )
    task.log('Push accepted')


def git_status(task, a, dry):
    changes = inspect(task)
    n = len(changes.splitlines())
    task.data['changes'] = n
    task.log(f'{n} changed or new {"file" if n == 1 else "files"}\n{changes}' if n else 'No uncommitted changes')


def check_merge(a, folder, check_resources):
    if a['source'] == a['target'] or type(a['push']) is not bool:
        raise ValueError('Choose distinct branches and a valid push setting.')
    for k in ('remote', 'source', 'target'):
        if not valid_ref(a[k]):
            raise ValueError('Check Git ' + k)


def merge_summary(a):
    return f'{a["remote"]}/{a["source"]} into {a["target"] or "choose target"}' + (' + push' if a['push'] else '')


GIT_STATUS = Step(
    'Git status',
    'branch',
    'Development',
    'Check for uncommitted changes.',
    'Local repository and Git',
    'Read local Git status. Use trusted repositories only.',
    git_status,
    target='Working tree',
    folder_label='Repository',
    read_only=True,
    git=True,
)

REVERSE_MERGE = Step(
    'Reverse merge',
    'merge',
    'Development',
    'Bring changes into a feature branch.',
    'Git, repository, remote and branches',
    'Fetch from the remote and update a local branch. Git hooks can run. Use trusted repositories only.',
    merge,
    fields=(
        Field('remote', 'Remote', 'branch', 'origin', 'optional'),
        Field('source', 'Source branch', 'branch', 'qa', 'required'),
        Field('target', 'Target branch', 'branch', '', 'required'),
        Field('push', 'Push to remote', 'flag', False),
    ),
    check=check_merge,
    summary=merge_summary,
    folder_label='Repository',
    sensitive=True,
    git=True,
)
