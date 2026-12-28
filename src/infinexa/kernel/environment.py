"""The environment that a program started by Studio receives."""

import os
import sys
from pathlib import Path

_PRIVATE = ('GIT_', 'OPENAI_', 'ANTHROPIC_', 'LANGSMITH_', 'LANGCHAIN_', 'CLAUDE_CODE_', 'OLLAMA_API_KEY')
# Set by the packaged application for itself. Another Qt or Python program would load the wrong files.
_OWN = ('_PYI', 'PYINSTALLER_', '_MEIPASS', 'QT_', 'QML')


def without_keys():
    return {k: v for k, v in os.environ.items() if not k.upper().startswith(_PRIVATE)}


def for_applications():
    """For a program that keeps running on its own after Studio opened it."""
    env = {k: v for k, v in without_keys().items() if not k.upper().startswith(_OWN)}
    bundle = getattr(sys, '_MEIPASS', '')
    if bundle:
        root = Path(bundle)
        for key in [k for k in env if k.upper() == 'PATH']:
            env[key] = os.pathsep.join(p for p in env[key].split(os.pathsep) if p and not Path(p).is_relative_to(root))
    return env
