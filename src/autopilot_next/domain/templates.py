"""Starting points. A template is a workflow whose personal settings are still empty."""

from dataclasses import dataclass

from autopilot_next.domain.workflow import FileTrigger, GitTrigger, ManualTrigger, ScheduleTrigger, Step, Trigger, Workflow


@dataclass(frozen=True)
class Template:
    id: str
    title: str
    summary: str
    icon: str
    category: str
    workflow: Workflow


def _of(ident: str, title: str, summary: str, icon: str, category: str, trigger: Trigger, *steps: Step, **more) -> Template:
    return Template(ident, title, summary, icon, category, Workflow(name=title, description=summary, trigger=trigger, steps=steps, **more))


NIGHTLY = ScheduleTrigger(cron='0 20 * * *')
WEEKLY = ScheduleTrigger(cron='0 9 * * 1')
WORKDAYS = ScheduleTrigger(cron='0 9 * * 1-5')

TEMPLATES = (
    _of('backup', 'Daily backup', 'Copy a folder every evening and keep the newest seven copies.', 'copy', 'Files', NIGHTLY,
        Step(id='back_up', capability='files.backup', params={'keep': 7})),
    _of('tidy', 'Tidy a folder', 'Sort the files of a folder into subfolders by type every Monday.', 'grid', 'Files', WEEKLY,
        Step(id='sort', capability='files.organise')),
    _of('check_and_move', 'Check spreadsheets that arrive', 'Check every Excel file that arrives and move the valid ones to another folder.', 'list',
        'Files', FileTrigger(folder='', pattern='*.xlsx'), Step(id='check', capability='files.check_table', files_from='trigger'),
        Step(id='move', capability='files.move', after=('check',), files_from='check')),
    _of('large_files', 'Find large files', 'List the largest files of a folder. Nothing is changed.', 'search', 'Files', ManualTrigger(),
        Step(id='find', capability='files.find', params={'scope': 'Include subfolders', 'minimumMB': 100})),
    _of('sizes', 'Measure folders', 'Show which subfolders use the most space.', 'chart', 'Computer', ManualTrigger(),
        Step(id='measure', capability='files.folder_sizes')),
    _of('space', 'Watch free space', 'Check every morning that a drive has enough room left.', 'drive', 'Computer', WORKDAYS,
        Step(id='space', capability='system.disk_space', params={'minimumGB': 20})),
    _of('merge', 'Reverse merge', 'Bring the main branch into your own branch. A repository with changes is skipped.', 'merge', 'Development',
        ManualTrigger(), Step(id='merge', capability='git.reverse_merge', params={'source': 'main'})),
    _of('status', 'Morning repository check', 'Show uncommitted changes every working day at nine.', 'branch', 'Development', WORKDAYS,
        Step(id='status', capability='git.status')),
    _of('open_app', 'Open an application', 'Start an application on working days at nine.', 'computer', 'Computer', WORKDAYS,
        Step(id='open', capability='apps.open')),
    _of('disk_alert', 'Low space message to Teams', 'Send a Teams message when a drive runs out of room.', 'chat', 'Business', WORKDAYS,
        Step(id='space', capability='system.disk_space', params={'minimumGB': 20}),
        Step(id='tell', capability='teams.send', after=('space',), when='failure', params={'text': 'Low disk space: [[space]]'}), owner='n8n'),
    _of('backup_jira', 'Jira issue when a backup fails', 'Back up a folder every evening and create a Jira issue when it fails.', 'template',
        'Business', NIGHTLY, Step(id='back_up', capability='files.backup', params={'keep': 7}),
        Step(id='issue', capability='jira.create_issue', after=('back_up',), when='failure',
             params={'summary': 'The nightly backup failed', 'description': '[[back_up]]'}), owner='n8n'),
    _of('websites', 'Watch websites and APIs', 'Check addresses every 15 minutes and show a message when one is slow or down.', 'globe', 'Monitoring',
        ScheduleTrigger(cron='*/15 * * * *', missed='skip'), Step(id='check', capability='web.check', params={'maxMs': 2000, 'status': 200}),
        Step(id='tell', capability='notify.show', after=('check',), when='failure', params={'text': '[[check]]'})),
    _of('low_space', 'Message below a limit', 'Measure free space every morning and go on only when it is below the number you choose.', 'filter', 'Monitoring',
        WORKDAYS, Step(id='space', capability='system.disk_space', params={'minimumGB': 0}),
        Step(id='only_if', capability='control.check', after=('space',), params={'value': '[[space.free]]', 'how': 'is less than', 'expected': '50'}),
        Step(id='tell', capability='notify.show', after=('only_if',), params={'text': 'Only [[space.free]] GB are free.'})),
    _of('tests_on_commit', 'Run a script after each commit', 'Start your tests or another script of yours when a branch gets a new commit.', 'code',
        'Development', GitTrigger(), Step(id='run', capability='script.run'),
        Step(id='tell', capability='notify.show', after=('run',), when='failure', params={'text': 'It failed after the commit: [[run]]'})),
    _of('mail_to_jira', 'Create Jira issues from emails', 'Read each email file that arrives, leave out the ones handled before, ask you, and create an issue.',
        'send', 'Email', FileTrigger(folder='', pattern='*.eml'), Step(id='read', capability='mail.read', files_from='trigger'),
        Step(id='new', capability='history.first_time', after=('read',), params={'text': '[[read.key]]', 'days': 30}),
        Step(id='ask', capability='person.approve', after=('new',), params={'text': 'Create an issue for “[[read.subject]]”?'}, timeout=14400),
        Step(id='issue', capability='jira.create_issue', after=('ask',),
             params={'summary': '[[read.subject]]', 'description': '[[read.text]]', 'issue_type': 'Task'}), owner='n8n'),
)  # fmt: skip


def template(ident: str) -> Template:
    return next(t for t in TEMPLATES if t.id == ident)
