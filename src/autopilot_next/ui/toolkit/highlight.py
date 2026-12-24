"""Minimal syntax colours for code fields."""

import re

from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor, QGuiApplication, QSyntaxHighlighter
from PySide6.QtWidgets import QPlainTextEdit

from autopilot_next.ui.toolkit.tokens import tokens


class Highlight(QSyntaxHighlighter):
    def __init__(self, document):
        super().__init__(document)
        # The colours of the new theme are chosen right after this signal.
        QGuiApplication.styleHints().colorSchemeChanged.connect(self.later)

    def later(self):
        QTimer.singleShot(0, self, self.rehighlight)

    def highlightBlock(self, text):
        for m in re.finditer(
            r"""#[^\n]*|"[^"\n]*"|'[^'\n]*'|\b(?:if|try|except|catch|for|in|foreach|def|function|return|import|from|else|then|fi|do|done|while|param|echo|print|exit|throw|class|with|True|False)\b|\$\w+|\b\d+\b""",
            text,
        ):
            role = 'keyword' if m[0][0] not in '#"\'' else 'literal'
            self.setFormat(m.start(), len(m[0]), QColor(tokens()[role]))


class CodeField(QPlainTextEdit):
    """Shows code in colours."""

    def __init__(self, text=''):
        super().__init__(text)
        self.highlight = Highlight(self.document())
