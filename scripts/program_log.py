"""Finds faults in a log of the program, for the checks that use the real one."""

import re
import time

_ENTRY = re.compile(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),(\d{3}) (\w+) ', re.MULTILINE)
# What Python itself writes on Windows when a browser that was closed cuts its connection: this place in asyncio, only these two frames of
# asyncio and none of ours, and this error. Seen with the window of Edge.
_CUT_OFF = re.compile(
    r'\S+ \S+ ERROR asyncio MainThread Exception in callback _ProactorBasePipeTransport\._call_connection_lost\(None\)\n'
    r'handle: <Handle _ProactorBasePipeTransport\._call_connection_lost\(None\)>\n'
    r'Traceback \(most recent call last\):\n'
    r'  File "[^"\n]*asyncio\\events\.py", line \d+, in _run\n(?:    .*\n)*'
    r'  File "[^"\n]*asyncio\\proactor_events\.py", line \d+, in _call_connection_lost\n(?:    .*\n)*'
    r'ConnectionResetError: \[WinError 10054\][^\n]*\n?'
)
# The server waited two seconds for such a connection and then ended. With any other number it would have cut off work.
_NOTHING_LEFT = re.compile(r'\S+ \S+ ERROR uvicorn\.error MainThread Cancel 0 running task\(s\), timeout graceful shutdown exceeded\n?')


def entries(text: str) -> list[tuple[float, str, str]]:
    """Time, level and whole text of each entry. What stands before the first one is an entry of its own."""
    marks = list(_ENTRY.finditer(text))
    first = marks[0].start() if marks else len(text)
    found = [(0.0, 'UNKNOWN', text[:first])] if text[:first].strip() else []
    for n, mark in enumerate(marks):
        end = marks[n + 1].start() if n + 1 < len(marks) else len(text)
        when = time.mktime(time.strptime(mark[1], '%Y-%m-%d %H:%M:%S')) + int(mark[2]) / 1000
        found.append((when, mark[3], text[mark.start() : end]))
    return found


def faults(text: str, closed: float | None = None) -> list[str]:
    """Every entry that tells of a fault. closed is when the check closed the browser: only after that may a connection be cut off."""
    found = []
    for when, level, entry in entries(text):
        if level in ('DEBUG', 'INFO', 'WARNING') and 'Traceback' not in entry:
            continue
        # The log has milliseconds, so it may seem to be a moment before.
        if closed is not None and when >= closed - 0.001 and (_CUT_OFF.fullmatch(entry) or _NOTHING_LEFT.fullmatch(entry)):
            continue
        found.append(entry)
    return found
