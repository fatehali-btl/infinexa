"""Syntax checks never invoke the draft's selected executable or evaluate its text."""

import re

# Calls that show a window and wait until somebody closes it.
_WINDOW = re.compile(r'\.ShowDialog\s*\(|MessageBox\]?\s*::\s*Show|\bmessagebox\.(?:show|ask)|\.mainloop\s*\(|\bOut-GridView\b', re.I)
WINDOW_NOTE = (
    'This script may open its own window. The run then lasts until the window is closed, and fails at the time '
    'limit. Print the result instead and use the form of the step for questions.'
)


def opens_window(source):
    """A hint for the reviewer, not a security check."""
    return bool(_WINDOW.search(source))
