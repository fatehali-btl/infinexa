"""The pages, by name."""

from importlib import import_module

from autopilot_next.ui.parts import Page

_WHERE = {
    'home': ('home', 'Home'), 'chat': ('chat', 'Chat'), 'automations': ('automations', 'Automations'), 'approvals': ('approvals', 'Approvals'),
    'review': ('approvals', 'ReviewPage'), 'activity': ('activity', 'Activity'), 'run': ('activity', 'RunPage'), 'templates': ('library', 'Templates'),
    'builder': ('builder', 'Builder'), 'integrations': ('connections', 'Integrations'), 'credentials': ('connections', 'Credentials'),
    'settings': ('settings', 'SettingsPage'), 'diagnostics': ('settings', 'Diagnostics'),
}  # fmt: skip


def make(name: str, shell) -> Page:
    module, kind = _WHERE[name]
    return getattr(import_module(f'autopilot_next.ui.pages.{module}'), kind)(shell)
