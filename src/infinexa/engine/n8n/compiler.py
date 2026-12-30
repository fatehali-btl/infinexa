"""Translate a workflow into the workflow JSON of n8n.

n8n receives no setting of a step that works on this computer. It gets only the name of the step, and the desktop
agent reads the settings from the approved version. So whoever edits the workflow in n8n cannot change what happens here.
"""

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from infinexa import brand
from infinexa.domain.capabilities import CATALOGUE, Capability
from infinexa.domain.validation import MENTION, mentions
from infinexa.domain.workflow import ScheduleTrigger, Step, Workflow

BEGIN = 'Begin'
# Seconds that n8n waits beyond the time limit of a step, so that the agent reports the end itself.
MARGIN = 30
# The most milliseconds that a timer of Node holds, about 24 days. n8n ends a request with a longer time limit at once.
LONGEST_WAIT = 2**31 - 1


@dataclass(frozen=True)
class Target:
    """Where a translation will run."""

    gateway: str
    gateway_credential: str
    webhook_credential: str
    path: str
    # Credentials that the user chose in n8n, by their type.
    accounts: dict[str, str]
    # How the names of our own two credentials there begin.
    called: str = brand.NAME


def compile_workflow(ident: str, version: int, workflow: Workflow, target: Target) -> dict[str, Any]:
    nodes: list[dict[str, Any]] = []
    # connections[source][output] = [targets]
    links: dict[str, dict[int, list[str]]] = defaultdict(lambda: defaultdict(list))

    def add(name: str, kind: str, version: float, parameters: dict, at: tuple[int, int], **more: Any) -> None:
        nodes.append(
            {'id': name.lower().replace(' ', '-'), 'name': name, 'type': kind, 'typeVersion': version, 'position': list(at), 'parameters': parameters, **more}
        )

    ours = _header(target.webhook_credential, f'{target.called} webhook')
    webhook = {'httpMethod': 'POST', 'path': target.path, 'authentication': 'headerAuth', 'responseMode': 'onReceived', 'options': {}}
    add('Start', 'n8n-nodes-base.webhook', 2, webhook, (0, 0), webhookId=target.path, credentials=ours)
    links['Start'][0].append(BEGIN)
    if isinstance(workflow.trigger, ScheduleTrigger):
        rule = {'rule': {'interval': [{'field': 'cronExpression', 'expression': workflow.trigger.cron}]}}
        add('Schedule', 'n8n-nodes-base.scheduleTrigger', 1.2, rule, (0, 200))
        links['Schedule'][0].append(BEGIN)

    def call(name: str, place: str, body: str, seconds: int, at: tuple[int, int]) -> None:
        parameters = {
            'method': 'POST',
            'url': f'{target.gateway}/gateway/{place}',
            'authentication': 'genericCredentialType',
            'genericAuthType': 'httpHeaderAuth',
            'sendBody': True,
            'specifyBody': 'json',
            'jsonBody': body,
            'options': {'timeout': min(seconds * 1000, LONGEST_WAIT)},
        }
        add(name, 'n8n-nodes-base.httpRequest', 4.2, parameters, at, credentials=_header(target.gateway_credential, f'{target.called} gateway'))

    call(
        BEGIN,
        'begin',
        f'={{{{ JSON.stringify({{ workflow: "{ident}", version: {version}, execution: $execution.id, run: $json.body?.run ?? "" }}) }}}}',
        30,
        (220, 0),
    )
    children: dict[str, list[Step]] = defaultdict(list)
    for step in workflow.ordered():
        children[step.after[0] if step.after else BEGIN].append(step)
    depth = {BEGIN: 1}
    for row, step in enumerate(workflow.ordered()):
        parent = step.after[0] if step.after else BEGIN
        depth[step.id] = depth[parent] + 1
        at = (depth[step.id] * 440, row * 180)
        capability = CATALOGUE[step.capability]
        if capability.node is None:
            body = f'={{{{ JSON.stringify({{ run: $("{BEGIN}").first().json.run, step: "{step.id}", execution: $execution.id }}) }}}}'
            # A step for each row is one request, so n8n waits as long as all of its rows may take.
            call(step.id, 'step', body, step.timeout * (step.most if step.over else 1) + MARGIN, at)
            if children[step.id]:
                # The agent answers with ok or not ok. This node turns that into two ways to go on.
                add(f'{step.id} ok', 'n8n-nodes-base.if', 2, _is_ok(step.id), (at[0] + 220, at[1]))
                links[step.id][0].append(f'{step.id} ok')
        else:
            account = target.accounts.get(capability.node.credential, '')
            more: dict[str, Any] = {'onError': 'continueErrorOutput'} if any(c.when != 'success' for c in children[step.id]) else {}
            if capability.node.credential:
                more['credentials'] = {capability.node.credential: {'id': account, 'name': capability.title}}
            add(step.id, capability.node.type, capability.node.version, _parameters(capability, step), at, **more)
    for parent, steps in children.items():
        desktop = parent != BEGIN and CATALOGUE[workflow.step(parent).capability].node is None
        source = f'{parent} ok' if desktop else parent
        for step in steps:
            if parent == BEGIN or step.when in ('success', 'always'):
                links[source][0].append(step.id)
            if parent != BEGIN and step.when in ('failure', 'always'):
                links[source][1].append(step.id)
    settings: dict[str, Any] = {'executionOrder': 'v1', 'saveDataErrorExecution': 'all', 'saveDataSuccessExecution': 'all'}
    if isinstance(workflow.trigger, ScheduleTrigger) and workflow.trigger.zone:
        settings['timezone'] = workflow.trigger.zone
    return {'name': f'{brand.NAME}: {workflow.name}', 'nodes': nodes, 'connections': _connections(links), 'settings': settings}


def _header(ident: str, name: str) -> dict:
    return {'httpHeaderAuth': {'id': ident, 'name': name}}


def _is_ok(ident: str) -> dict:
    operator = {'type': 'boolean', 'operation': 'true', 'singleValue': True}
    condition = {'id': f'{ident}-ok', 'leftValue': '={{ $json.ok }}', 'rightValue': '', 'operator': operator}
    options = {'caseSensitive': True, 'leftValue': '', 'typeValidation': 'strict', 'version': 2}
    return {'conditions': {'options': options, 'conditions': [condition], 'combinator': 'and'}, 'options': {}}


def _connections(links: dict[str, dict[int, list[str]]]) -> dict:
    result = {}
    for source, outputs in links.items():
        if any(outputs.values()):
            result[source] = {'main': [[{'node': n, 'type': 'main', 'index': 0} for n in outputs.get(i, [])] for i in range(max(outputs) + 1)]}
    return result


def _text(value: str) -> str:
    """Plain text, with [[step]] as the only thing that becomes an expression. Validation has refused all others."""
    if not MENTION.search(value):
        return value
    return '=' + MENTION.sub(lambda m: '{{ $("' + m[1] + '").first().json.detail }}', value)


def _parameters(capability: Capability, step: Step) -> dict[str, Any]:
    p = {name: _text(v) if isinstance(v, str) else v for name, v in {**capability.defaults(), **step.params}.items()}

    def pick(value: str, mode: str = 'id') -> dict:
        return {'__rl': True, 'mode': mode, 'value': value}

    match capability.id:
        case 'http.request':
            sent = {} if p['method'] == 'GET' else {'sendBody': True, 'specifyBody': 'json', 'jsonBody': p['body']}
            return {'method': p['method'], 'url': p['url'], **sent, 'options': {'timeout': step.timeout * 1000}}
        case 'jira.create_issue':
            return {
                'resource': 'issue', 'operation': 'create', 'project': pick(p['project']), 'issueType': pick(p['issue_type']),
                'summary': p['summary'], 'additionalFields': {'description': p['description']},
            }  # fmt: skip
        case 'github.create_issue':
            place = {'owner': pick(p['owner'], 'name'), 'repository': pick(p['repository'], 'name')}
            words = {'title': p['title'], 'body': p['description'], 'labels': [], 'assignees': []}
            return {'authentication': 'accessToken', 'resource': 'issue', 'operation': 'create', **place, **words}
        case 'gitlab.create_issue':
            words = {'title': p['title'], 'body': p['description'], 'labels': [], 'assignee_ids': []}
            place = {'owner': p['owner'], 'repository': p['repository']}
            return {'authentication': 'accessToken', 'resource': 'issue', 'operation': 'create', **place, **words}
        case 'slack.send':
            return {'resource': 'message', 'operation': 'post', 'select': 'channel', 'channelId': pick(p['channel']), 'text': p['text'], 'otherOptions': {}}
        case 'teams.send':
            return {
                'resource': 'channelMessage', 'operation': 'create', 'teamId': pick(p['team']), 'channelId': pick(p['channel']),
                'contentType': 'text', 'message': p['text'], 'options': {},
            }  # fmt: skip
        case 'gmail.send':
            message = {'sendTo': p['to'], 'subject': p['subject'], 'emailType': 'text', 'message': p['text'], 'options': {}}
            return {'resource': 'message', 'operation': 'send', **message}
        case 'outlook.send':
            message = {'toRecipients': p['to'], 'subject': p['subject'], 'bodyContent': p['text'], 'additionalFields': {}}
            return {'resource': 'message', 'operation': 'send', **message}
    raise ValueError(f'{capability.title} cannot be translated for n8n.')


def reported_steps(workflow: Workflow) -> set[str]:
    """Steps whose result text n8n needs. The text of every other step stays on this computer."""
    return {name for step in workflow.steps for name in mentions(step)}
