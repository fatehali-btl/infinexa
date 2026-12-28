"""What waits for a decision, and everything a person needs for it."""

from typing import Any

from PySide6.QtWidgets import QPlainTextEdit

from infinexa.app.services import when
from infinexa.domain.capabilities import CATALOGUE, Risk
from infinexa.domain.workflow import Owner
from infinexa.ui.parts import Card, Page, ago, quiet
from infinexa.ui.toolkit.highlight import CodeField
from infinexa.ui.toolkit.widgets import button, label, row

STRONG = {Risk.SCRIPT, Risk.DESTRUCTIVE, Risk.EXTERNAL}


class Approvals(Page):
    title = 'Approvals'
    subtitle = 'Nothing here runs until you approve it. A later change needs a new approval.'

    def signature(self):
        self._waiting, self._log = self.services.waiting(), [x for x in self.services.audit(60) if x[1] in ('Approved', 'Rejected', 'Approval withdrawn')]
        return str((self._waiting, self._log))

    def build(self):
        if not self._waiting:
            self.empty('Nothing waits for you')
        for saved in self._waiting:
            review = button('Review', lambda i=saved.id: self.shell.go('review', ident=i), True)
            self.body.addWidget(Card(saved.workflow.name, [when(saved.workflow), f'Version {saved.version}'], 'bolt', [review]))
        if self._log:
            self.section('Earlier decisions')
            for at, event, detail in self._log[:20]:
                self.body.addWidget(Card(detail, [f'{event}  ·  {ago(at)}']))


class ReviewPage(Page):
    title = 'Review'
    subtitle = 'Your approval covers exactly what you see here.'

    def __init__(self, shell):
        super().__init__(shell)
        self.about, self._ident, self._tried = {}, '', []
        self.head.addWidget(quiet('Back', self.shell.back))

    def opened(self, **about: Any):
        if about:
            self.about, self._ident, self._tried = about, about['ident'], []
            self._shown = None

    def signature(self):
        try:
            self._review = self.services.review(self._ident)
        except ValueError:
            self._review = None
        return str((self._review, self._tried))

    def build(self):
        review = self._review
        if review is None:
            self.empty('This automation no longer exists')
            return
        flow = review.saved.workflow
        self.body.addWidget(Card(flow.name, [flow.description, f'Version {review.saved.version}'], 'bolt'))
        where = 'This computer' if flow.owner is Owner.LOCAL else 'n8n starts it. Steps on this computer are done by this application.'
        self.body.addWidget(Card('When it starts', [when(flow), where], 'calendar'))
        for risk in review.risks:
            if risk in STRONG:
                warning = label(f'!  {risk}', 'warning')
                self.body.addWidget(warning)
        self.section('Steps')
        for n, (step, (title, detail, access)) in enumerate(zip(flow.steps, review.lines, strict=False), 1):
            capability = CATALOGUE[step.capability]
            lines = [detail, access, self._order(flow, step), *(f'{t}. {s}. {a}' for t, s, a in review.inside.get(step.id, []))]
            card = Card(f'{n}. {title}', lines, capability.icon, [label(str(capability.risk), 'warning' if capability.risk in STRONG else 'muted')])
            for param in capability.params:
                if param.kind in ('code', 'long_text') and step.params.get(param.name):
                    # In full, because this is what the approval is about.
                    text = step.params[param.name]
                    view = CodeField(text) if param.kind == 'code' else QPlainTextEdit(text)
                    view.setReadOnly(True)
                    view.setObjectName('code')
                    view.setAccessibleName(f'{title}: {param.label}')
                    view.setFixedHeight(min(320, (text.count('\n') + 2) * view.fontMetrics().lineSpacing() + 20))
                    card.words.addWidget(view)
            self.body.addWidget(card)
        if review.problems:
            self.section('Still to complete')
            for problem in review.problems:
                self.body.addWidget(label(f'•  {problem.text}', 'danger', True))
        if self._tried:
            self.section('Preview')
            for text in self._tried:
                self.body.addWidget(label(text, 'muted', True))
        edit = quiet('Edit', lambda: self.shell.go('builder', ident=self._ident))
        tried = button('Preview without effect', self.preview)
        yes = button('Approve', self.approve, True)
        for made in (tried, yes):
            made.setEnabled(not review.problems)
        if review.saved.approved:
            no = quiet('Withdraw approval', self.revoke, danger=True)
            yes.setEnabled(False)
            yes.setText('Approved')
        else:
            no = quiet('Reject', self.reject)
        self.body.addSpacing(6)
        self.body.addWidget(row(edit, None, no, tried, yes))

    @staticmethod
    def _order(flow, step):
        if not step.after:
            return ''
        names = ' and '.join(flow.step(i).title or CATALOGUE[flow.step(i).capability].title for i in step.after)
        return {'success': f'After {names}, when that worked', 'failure': f'Only when {names} fails', 'always': f'After {names}, in any case'}[step.when]

    def preview(self):
        if self._review is None:
            return
        flow, lines = self._review.saved.workflow, []

        def note(step, text):
            lines.append(f'{flow.step(step).title or CATALOGUE[flow.step(step).capability].title}: {text}')

        def done(good):
            self._tried = [*lines, 'Everything would work.' if good else 'Not everything would work. Look at the lines above.']
            self.refresh()

        self.shell.run(lambda: self.services.preview(flow, note), done)

    def approve(self):
        # The version on the screen, not the newest one.
        review = self._review
        if review is None:
            return
        self.shell.run(lambda: self.services.approve(review), self._approved)

    def _approved(self, saved):
        self.shell.toast('Approved.')
        self.shell.go('automations')

    def reject(self):
        self.shell.run(lambda: self.services.reject(self._ident), lambda _: self.shell.go('approvals'), said='Rejected. The draft stays under My automations.')

    def revoke(self):
        self.shell.run(lambda: self.services.revoke(self._ident), said='Approval withdrawn.')
