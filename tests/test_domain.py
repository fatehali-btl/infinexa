from pathlib import Path

import pytest
from pydantic import ValidationError

from autopilot_next.agent.operations import OPERATIONS
from autopilot_next.domain.capabilities import CATALOGUE, DESKTOP, relevant
from autopilot_next.domain.validation import Invalid, owner_for, problems, risks, validate
from autopilot_next.domain.workflow import FileTrigger, ScheduleTrigger, Step, Workflow


def plan(*steps, **more):
    return Workflow(name='Test', steps=steps, **more)


def backup(tmp_path, **more):
    source, copies = tmp_path / 'source', tmp_path / 'copies'
    source.mkdir(exist_ok=True)
    copies.mkdir(exist_ok=True)
    return Step(id='backup', capability='files.backup', params={'folder': str(source), 'destination': str(copies), **more})


def test_every_desktop_capability_has_an_operation_and_the_reverse():
    assert {c.id for c in DESKTOP} == OPERATIONS.keys()


def test_a_valid_workflow_passes(tmp_path):
    validate(plan(backup(tmp_path), trigger=ScheduleTrigger(cron='0 9 * * 1-5')))


@pytest.mark.parametrize(
    ('step', 'text'),
    [
        (Step(id='x', capability='shell.anything'), 'not something'),
        (Step(id='x', capability='files.find', version=9, params={'folder': 'C:/'}), 'version 9'),
        (Step(id='x', capability='files.find', params={}), 'Folder is missing'),
        (Step(id='x', capability='files.find', params={'folder': 'relative'}), 'full path'),
        (Step(id='x', capability='files.find', params={'folder': str(Path.home()), 'command': 'del'}), 'no setting called command'),
        (Step(id='x', capability='files.find', params={'folder': str(Path.home()), 'minimumMB': '5'}), 'whole number'),
        (Step(id='x', capability='files.move', params={'folder': str(Path.home())}), 'needs files'),
        (Step(id='x', capability='files.organise', params={'folder': str(Path.home())}, retries=2), 'never repeated'),
        (Step(id='x', capability='git.reverse_merge', params={'folder': str(Path.home()), 'target': '--upload-pack=x'}), 'valid Git name'),
        (Step(id='x', capability='jira.create_issue', params={}), 'needs a connection to n8n'),
    ],
)
def test_what_is_not_allowed_is_refused(step, text):
    with pytest.raises(Invalid, match=text):
        validate(plan(step))


@pytest.mark.parametrize('text', ['={{ $env.SECRET }}', 'Hello {{ $json.body }}', '=1+1'])
def test_expressions_never_reach_n8n(text):
    step = Step(id='x', capability='slack.send', params={'channel': 'C1', 'text': text})
    with pytest.raises(Invalid, match='Expressions are not allowed'):
        validate(plan(step, owner='n8n'))


def test_a_message_can_hold_the_result_of_an_earlier_step_only(tmp_path):
    first = backup(tmp_path)
    good = Step(id='tell', capability='slack.send', params={'channel': 'C1', 'text': 'Done: [[backup]]'}, after=('backup',))
    validate(plan(first, good, owner='n8n'))
    for text, after in (('[[other]]', ('backup',)), ('[[backup]]', ())):
        bad = good.model_copy(update={'params': {'channel': 'C1', 'text': text}, 'after': after})
        assert problems(plan(first, bad, owner='n8n'))


def test_a_circle_and_a_missing_parent_are_found(tmp_path):
    a = Step(id='a', capability='git.status', params={'folder': str(tmp_path)}, after=('b',))
    b = Step(id='b', capability='git.status', params={'folder': str(tmp_path)}, after=('a',))
    assert problems(plan(a, b)) and problems(plan(a))


def test_a_watched_folder_cannot_feed_itself(tmp_path):
    step = Step(id='x', capability='files.move', params={'folder': str(tmp_path)}, files_from='trigger')
    with pytest.raises(Invalid, match='start itself again'):
        validate(plan(step, trigger=FileTrigger(folder=str(tmp_path))))


def test_unknown_fields_are_refused():
    with pytest.raises(ValidationError):
        Workflow.model_validate({'name': 'x', 'steps': [{'id': 'a', 'capability': 'files.find', 'approved': True}]})


def test_a_secret_in_a_setting_is_refused(tmp_path):
    step = Step(id='x', capability='files.check_table', params={'columns': 'password=hunter2abc'}, files_from='trigger')
    with pytest.raises(Invalid, match='password or key'):
        validate(plan(step, trigger=FileTrigger(folder=str(tmp_path))))


def test_the_fingerprint_changes_with_behaviour_only(tmp_path):
    one = plan(backup(tmp_path))
    assert one.behaviour() == one.model_copy(update={'name': 'Other', 'description': 'Text'}).behaviour()
    assert one.behaviour() != plan(backup(tmp_path, keep=3)).behaviour()
    assert one.behaviour() != one.model_copy(update={'trigger': ScheduleTrigger(cron='0 9 * * *')}).behaviour()


def test_only_business_steps_need_n8n(tmp_path):
    assert owner_for(plan(backup(tmp_path))) == 'local'
    assert owner_for(plan(Step(id='x', capability='slack.send'))) == 'n8n'


def test_the_most_serious_risk_comes_first(tmp_path):
    find = Step(id='find', capability='files.find', params={'folder': str(tmp_path)})
    assert risks(plan(find, backup(tmp_path))) == ['Can delete', 'Read only']


@pytest.mark.parametrize(
    ('request_text', 'first'),
    [
        ('Every morning at 9 AM, reverse merge my five projects', 'git.reverse_merge'),
        ('Back up my Documents folder every evening', 'files.backup'),
        ('When an exception email arrives prepare a jira ticket', 'jira.create_issue'),
        ('Open my work applications every weekday', 'apps.open'),
    ],
)
def test_only_fitting_capabilities_are_offered(request_text, first):
    found = [c.id for c in relevant(request_text)]
    assert found[0] == first
    assert len(found) < len(CATALOGUE)
