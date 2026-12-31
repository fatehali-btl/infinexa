"""What the board and the report say comes from records, and a record holds no text, path or secret."""

import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import metrics
import parallel
import usage

MARK = '0123456789abcdef'


@pytest.fixture
def shared(tmp_path, monkeypatch) -> Path:
    folder = tmp_path / 'shared'
    folder.mkdir()
    monkeypatch.setattr(parallel, 'shared', lambda: folder)
    return folder


def agent(tmp_path, role, told, *answers, number=1) -> usage.Agent:
    path = tmp_path / f'agent-{number}.jsonl'
    path.write_text('')
    return usage.Agent(str(number), role, role, path, set(), [('', a) for a in answers], '', '', frozenset(told), 120.0)


def test_a_record_holds_only_numbers_and_short_names(shared):
    parallel.note('TASK-001', 'part', name='web build', seconds=2.5, passed=True, path='C:\\Users\\somebody\\x', said='hunter2')
    parallel.note('a secret', 'claim')
    parallel.note('TASK-001', 'hunter2')
    parallel.note('TASK-001', 'part', name='hunter2', seconds='hunter2', passed=['C:/Users/somebody'])
    one, other = parallel.events()
    assert one == {'at': one['at'], 'task': 'TASK-001', 'event': 'part', 'name': 'web build', 'seconds': 2.5, 'passed': True}
    assert other == {'at': other['at'], 'task': 'TASK-001', 'event': 'part'}
    written = (shared / 'events.jsonl').read_text()
    assert 'somebody' not in written and 'hunter2' not in written


def test_a_record_that_cannot_be_written_stops_nothing_and_a_cut_line_is_left_out(shared):
    (shared / 'events.jsonl').mkdir()
    parallel.note('TASK-001', 'claim')
    (shared / 'events.jsonl').rmdir()
    (shared / 'events.jsonl').write_text(
        '5\n[1]\n{}\n{"task": "TASK-001", "event": "claim", "at": "x"}\n{"task": "TASK-001", "event": "claim", "at": 1}\n{"task": "TA'
    )
    parallel.note('TASK-001', 'start')
    assert [e['event'] for e in parallel.events()] == ['claim', 'start']


def test_every_name_of_a_check_can_be_recorded():
    source = (Path(__file__).resolve().parents[1] / 'scripts/check.py').read_text(encoding='utf-8')
    used = {*re.findall(r"run\('([a-z0-9 ]+)',", source), *re.findall(r"^ +'([a-z0-9 ]+)': \(", source, re.M)}
    assert used and used <= parallel.NAMES


def test_a_claim_keeps_the_time_of_the_first_one(shared, tmp_path):
    parallel.claim('TASK-001', [], str(tmp_path))
    first = parallel.claims()['TASK-001']['at']
    parallel.claim('TASK-001', ['src/a.py'], str(tmp_path))
    assert parallel.claims()['TASK-001']['at'] == first
    assert [e['event'] for e in parallel.events()] == ['claim']


def test_time_side_by_side_counts_once():
    assert metrics.wall([(0, 10), (5, 20), (30, 40)]) == 30
    events = [{'task': t, 'event': e, 'at': at} for t, e, at in (('TASK-001', 'claim', 0), ('TASK-002', 'claim', 5), ('TASK-001', 'claim', 8))]
    events += [{'task': 'TASK-001', 'event': 'integrate', 'at': 10}, {'task': 'TASK-003', 'event': 'integrate', 'at': 11}]
    assert metrics.spans(events) == {'TASK-001': [(0, 10)]}


def test_a_pause_after_a_block_does_not_count_and_the_main_checkout_ends_with_done():
    steps = (('claim', 0), ('block', 1), ('start', 48), ('done', 49))
    events = [{'task': 'TASK-001', 'event': e, 'at': at, 'main': True} for e, at in steps]
    assert metrics.spans(events) == {'TASK-001': [(0, 1), (48, 49)]}
    assert metrics.spans([e | {'main': False} for e in events]) == {}


def test_the_board_says_who_passed_refused_runs_and_waits(tmp_path):
    state = (
        f'Git: 1 changed files\nTASK-001, mark {MARK}, 2 files\n'
        '- security-engineer refused it (7)\n- functional-qa has not looked at it\n- visual-qa has not looked at it\n'
    )
    agents = [
        agent(tmp_path, 'code-reviewer', {'TASK-001', MARK}, f'Fine.\nREVIEW TASK-001 {MARK} pass', number=1),
        agent(tmp_path, 'functional-qa', {'TASK-001', MARK}, number=2),
        # An answer about older files says nothing about these.
        agent(tmp_path, 'visual-qa', {'TASK-001'}, f'REVIEW TASK-001 {"f" * 16} pass', number=3),
    ]
    now = agents[1].path.stat().st_mtime
    assert metrics.reviews('TASK-001', state, agents, now) == 'passed code-reviewer; refused security-engineer; running functional-qa; queued visual-qa'
    assert 'running' not in metrics.reviews('TASK-001', state, agents, now + metrics.AWAKE + 1)
    # Asked a second time: the earlier word was about other files.
    again = agent(tmp_path, 'security-engineer', {'TASK-001', 'f' * 16, MARK}, f'REVIEW TASK-001 {"f" * 16} fail', number=4)
    assert 'running functional-qa, security-engineer' in metrics.reviews('TASK-001', state, [*agents, again], now)
    assert metrics.reviews('TASK-001', 'One task has to be in work, not 0.', agents, now) == ''


def test_times_say_when_nothing_was_recorded(tmp_path):
    assert metrics.times('TASK-001', [], []).startswith('no check times recorded, 0 agents')
    # Two parts that ran side by side: the run took as long as it took, not their sum.
    events = [{'task': 'TASK-001', 'event': 'part', 'seconds': 90, 'free_gb': 2.5}, {'task': 'TASK-001', 'event': 'part', 'seconds': 80, 'free_gb': -1}]
    events += [{'task': 'TASK-001', 'event': 'check', 'seconds': 90}, {'task': 'TASK-001', 'event': 'wait', 'seconds': 30}]
    found = metrics.times('TASK-001', events, [agent(tmp_path, '', {'TASK-001'})])
    assert found == 'checks 1.5 min, waited 0.5 min for others, 1 agents, 2 min, 0 tokens written, least free memory 2.5 GB'


def test_the_report_compares_the_tasks_from_their_records(shared, monkeypatch):
    for task, begun, ended in (('TASK-001', 0, 7200), ('TASK-002', 0, 3600)):
        for event, at in (('claim', begun), ('integrate', ended)):
            with (shared / 'events.jsonl').open('a') as out:
                out.write(json.dumps({'task': task, 'event': event, 'at': at}) + '\n')
    monkeypatch.setattr(metrics, '_agents', list)
    assert '2 tasks: 3.0 h one after the other, 2.0 h as they ran, factor 1.50.' in metrics.report()


def test_of_a_record_of_an_agent_only_ids_and_time_at_work_are_kept(tmp_path):
    path = tmp_path / 'agent-1.jsonl'
    entries = [('user', '00:00', f'Review TASK-001 at {MARK}. The password is hunter2.'), ('assistant', '01:00', ''), ('assistant', '30:00', '')]
    lines = [{'type': k, 'timestamp': f'2026-01-01T00:{t}Z', 'message': {'content': [{'type': 'text', 'text': x}]}} for k, t, x in entries]
    again = [{'type': 'text', 'text': f'Now TASK-002 at {"a" * 16}'}], [{'type': 'tool_result', 'content': 'b' * 16}]
    lines += [{'type': 'user', 'timestamp': '2026-01-01T00:31Z', 'message': {'content': c}} for c in again]
    path.write_text('\n'.join(map(json.dumps, lines)))
    found = usage.read(path)
    assert found.about == {'TASK-001', MARK, 'a' * 16}
    assert found.busy == 120


def test_the_report_sets_the_check_of_a_bundle_against_separate_tasks(shared):
    import metrics

    assert 'none has been checked yet' in metrics.report()
    parallel.note('TASK-001', 'check', seconds=600, passed=True, bundle=3)
    assert 'No separate task has a check time' in metrics.report()
    parallel.note('TASK-002', 'check', seconds=300, passed=True)
    parallel.note('TASK-004', 'check', seconds=900, passed=True, bundle=1)
    text = metrics.report()
    assert 'Bundles: 1 check runs for 3 tasks took 10.0 min; one check run of a separate task takes 10.0 min' in text
    assert 'so 3 separate tasks about 30.0 min' in text
