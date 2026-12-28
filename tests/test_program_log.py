"""The checks of the built program forgive one note about a closed browser. Everything near it must still count."""

import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
from program_log import faults

# Exactly what stood in a log.
START = '2026-12-28 07:29:03,505 INFO uvicorn.error MainThread Started server process [56616]\n'
CUT = """2026-12-28 07:29:04,501 ERROR asyncio MainThread Exception in callback _ProactorBasePipeTransport._call_connection_lost(None)
handle: <Handle _ProactorBasePipeTransport._call_connection_lost(None)>
Traceback (most recent call last):
  File "asyncio\\events.py", line 88, in _run
  File "asyncio\\proactor_events.py", line 165, in _call_connection_lost
ConnectionResetError: [WinError 10054] An existing connection was forcibly closed by the remote host
"""
END = '2026-12-28 07:29:07,603 ERROR uvicorn.error MainThread Cancel 0 running task(s), timeout graceful shutdown exceeded\n'
CLOSED = time.mktime((2026, 12, 28, 7, 29, 4, 0, 0, -1))


def test_a_closed_browser_is_no_fault():
    assert faults(START + CUT + CUT + END, CLOSED) == []


def test_the_same_note_counts_when_nobody_closed_the_browser():
    assert faults(START + CUT) == [CUT]
    assert faults(START + CUT, CLOSED + 10) == [CUT], 'It came before the browser was closed.'


@pytest.mark.parametrize(
    'other',
    [
        CUT.replace('ConnectionResetError: [WinError 10054]', 'ConnectionResetError: [WinError 10053]'),
        CUT.replace('ConnectionResetError', 'ValueError'),
        CUT.replace('_call_connection_lost(None)', '_loop_reading()'),
        CUT.replace('ERROR asyncio', 'ERROR infinexa.agent.process'),
        CUT.replace('ConnectionResetError', '  File "infinexa\\server\\api.py", line 9, in state\nConnectionResetError'),
        CUT + 'Traceback (most recent call last):\nValueError: another one\n',
        END.replace('Cancel 0', 'Cancel 1'),
        '2026-12-28 07:29:05,000 ERROR infinexa.server.main MainThread The background process did not start\n',
        '2026-12-28 07:29:05,000 INFO infinexa MainThread x\nTraceback (most recent call last):\nOSError: [WinError 10054] x\n',
    ],
)
def test_anything_else_is_a_fault_also_after_closing(other):
    assert faults(START + CUT + other + END, CLOSED) == [other]


def test_a_log_that_does_not_begin_with_an_entry_is_a_fault():
    assert faults('Traceback (most recent call last):\nValueError\n' + START, CLOSED) == ['Traceback (most recent call last):\nValueError\n']
