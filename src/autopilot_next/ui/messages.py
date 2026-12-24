"""One message of a conversation. Text from an assistant is untrusted: no HTML, images or automatic links."""

import re

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QTextDocument
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QSizePolicy,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from autopilot_next.ui.toolkit.certain import box
from autopilot_next.ui.toolkit.design import icon
from autopilot_next.ui.toolkit.highlight import CodeField
from autopilot_next.ui.toolkit.widgets import button, confirm, row

FENCE = re.compile(r'(?ms)^[ \t]*(`{3,}|~{3,})([\w.+#-]*)[^\n]*\n(.*?)^[ \t]*\1[ \t]*$')


def pieces(text):
    """Split a message into ('text', '', text) and ('code', language, code)."""
    result, at = [], 0
    for found in FENCE.finditer(text):
        result.append(('text', '', text[at : found.start()]))
        result.append(('code', found[2], found[3].rstrip('\n')))
        at = found.end()
    result.append(('text', '', text[at:]))
    return [part for part in result if part[2].strip()]


def small(symbol, hint, fn, text=''):
    """A quiet button for a secondary action."""
    b = button(text, fn)
    b.setObjectName('subtle')
    b.setIcon(icon(symbol))
    b.setToolTip(hint)
    b.setAccessibleName(hint)
    if not text:
        b.setFixedWidth(32)
    return b


def plain(text, style='muted'):
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setObjectName(style)
    item.setWordWrap(True)
    item.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard)
    return item


class Prose(QTextBrowser):
    """Markdown that is as tall as its text."""

    def __init__(self, text='', markdown=True):
        super().__init__()
        self.setObjectName('prose')
        self.setAccessibleName('Message')
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setOpenLinks(False)
        self.anchorClicked.connect(self.follow)
        self.document().setDocumentMargin(0)
        self.show_text(text, markdown)

    def show_text(self, text, markdown=True):
        if markdown:
            self.document().setMarkdown(text, QTextDocument.MarkdownFeature.MarkdownNoHTML | QTextDocument.MarkdownFeature.MarkdownDialectGitHub)
        else:
            self.setPlainText(text)
        self.fit()

    def fit(self):
        self.document().setTextWidth(max(60, self.viewport().width()))
        self.setFixedHeight(int(self.document().size().height()) + 4)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if event.size().width() != event.oldSize().width():
            self.fit()

    def wheelEvent(self, event):
        event.ignore()

    def loadResource(self, *args):
        return None

    def follow(self, url):
        if url.scheme() in ('http', 'https') and confirm(self, 'Open this address in your browser?', url.toDisplayString(), 'Open', picture='globe'):
            QDesktopServices.openUrl(QUrl(url))


class Code(QFrame):
    def __init__(self, language, code, limit=16):
        super().__init__()
        self.setObjectName('panel')
        self.code = code
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 4, 4, 8)
        layout.setSpacing(2)
        self.copy = small('copy', 'Copy code', self.take, 'Copy')
        head = row(plain(language or 'Code'), self.copy)
        box(head).setStretch(0, 1)
        layout.addWidget(head)
        view = self.view = CodeField(code)
        view.setReadOnly(True)
        view.setObjectName('code')
        view.setFrameShape(QFrame.Shape.NoFrame)
        view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        view.setAccessibleName((language or 'Code') + ' code')
        lines = min(limit, code.count('\n') + 1)
        view.setFixedHeight(lines * view.fontMetrics().lineSpacing() + 34)
        layout.addWidget(view)

    def take(self):
        QApplication.clipboard().setText(self.code)
        self.copy.setText('Copied')


class Message(QWidget):
    """actions are (symbol, hint, function)."""

    def __init__(self, role, text, actions=()):
        super().__init__()
        self.setAccessibleName('You said' if role == 'You' else 'Answer')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        tools = [small(*a) for a in actions]
        if role == 'You':
            bubble = QLabel(text)
            bubble.setTextFormat(Qt.TextFormat.PlainText)
            bubble.setWordWrap(True)
            bubble.setObjectName('bubble')
            bubble.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard)
            # Short messages stay narrow. Long ones wrap well before the full width.
            bubble.ensurePolished()
            widest = max(bubble.fontMetrics().horizontalAdvance(line) for line in text.split('\n')[:200]) + 44
            bubble.setMinimumWidth(min(widest, 440))
            bubble.setMaximumWidth(min(widest, 580))
            bubble.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
            holder = QWidget()
            line = QHBoxLayout(holder)
            line.setContentsMargins(0, 0, 0, 0)
            line.addStretch(1)
            line.addWidget(bubble, 4 if widest > 440 else 0)
            layout.addWidget(holder)
            if tools:
                layout.addWidget(row(None, *tools))
            return
        for kind, language, part in pieces(text):
            layout.addWidget(Code(language, part) if kind == 'code' else Prose(part.strip()))
        if tools:
            layout.addWidget(row(*tools, None))
