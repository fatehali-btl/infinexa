from autopilot_next.app.services import when
from autopilot_next.domain.templates import TEMPLATES
from autopilot_next.domain.workflow import Owner
from autopilot_next.ui.parts import Card, Page
from autopilot_next.ui.toolkit.widgets import button, combo


class Templates(Page):
    title = 'Templates'
    subtitle = 'Choose one, fill in your folders and approve it.'

    def __init__(self, shell):
        super().__init__(shell)
        self.which = combo(['All', *dict.fromkeys(t.category for t in TEMPLATES)])
        self.which.setAccessibleName('Category')
        self.which.currentIndexChanged.connect(lambda _: self.refresh())
        self.head.addWidget(self.which)

    def signature(self):
        return self.which.currentText()

    def build(self):
        for t in TEMPLATES:
            if self.which.currentText() not in ('All', t.category):
                continue
            use = button('Use', lambda x=t: self.shell.go('builder', template=x.id), True)
            use.setAccessibleName(f'Use {t.title}')
            needs = '  ·  needs n8n' if t.workflow.owner is Owner.N8N else ''
            self.body.addWidget(Card(t.title, [t.summary, when(t.workflow) + needs], t.icon, [use]))
