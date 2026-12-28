"""Tie an approval to what the reviewed settings really stood for: resolved folders, script text, Git addresses."""

import threading
from hashlib import file_digest, sha256
from pathlib import Path

from infinexa.agent.task import Task
from infinexa.domain.capabilities import CATALOGUE, OTHER_APP
from infinexa.domain.workflow import FileTrigger, GitTrigger, Step, Workflow
from infinexa.kernel.encoding import encode
from infinexa.persistence.workflows import Workflows


def of_step(step: Step, workflows: Workflows | None = None) -> dict[str, str]:
    """workflows knows the other apps. Only a step that runs one needs it."""
    capability = CATALOGUE[step.capability]
    found = {}
    for param in capability.params:
        value = step.params.get(param.name, param.default)
        if not value:
            continue
        if param.kind in ('folder', 'app'):
            # A folder that became a link to another place is another folder.
            found[param.name] = str(Path(value).resolve(strict=True))
        elif param.kind == 'program':
            with Path(value).open('rb') as file:
                found[param.name] = file_digest(file, 'sha256').hexdigest()
    if capability.fingerprint:
        # The version stands in front. Only what the action does needs a new approval.
        found['definition'] = capability.fingerprint.partition(' ')[2]
    if step.capability == OTHER_APP:
        if workflows is None:
            raise ValueError('The other app cannot be looked up here.')
        found['content'] = workflows.covered(workflows.get(step.params['app']))
    if step.capability == 'git.reverse_merge':
        task = Task(step.params['folder'], threading.Event(), 15, lambda text: None)
        remote = step.params.get('remote', 'origin')
        addresses = [task.git('remote', 'get-url', '--all', remote)]
        if step.params.get('push'):
            addresses.append(task.git('remote', 'get-url', '--push', '--all', remote))
        found['remote'] = sha256(encode(addresses).encode()).hexdigest()
    return found


def head(folder: str, branch: str) -> str:
    """The newest commit of a branch, also of one such as origin/main. '' when there is no such branch."""
    task = Task(folder, threading.Event(), 15, lambda text: None)
    for place in ('heads', 'remotes'):
        if found := task.git('rev-parse', '--verify', '--quiet', f'refs/{place}/{branch}', allowed=(0, 1)):
            return found
    return ''


def of_workflow(workflow: Workflow, workflows: Workflows | None = None) -> dict[str, dict[str, str]]:
    found = {s.id: of_step(s, workflows) for s in workflow.steps if CATALOGUE[s.capability].runs_on == 'desktop'}
    if isinstance(workflow.trigger, FileTrigger | GitTrigger):
        found['trigger'] = {'folder': str(Path(workflow.trigger.folder).resolve(strict=True))}
    return found
