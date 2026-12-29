"""A workflow, independent of the engine that runs it.

This is the only form that is stored, reviewed and approved. Engines receive a translation of it.
"""

import re
from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from infinexa.kernel.encoding import digest, encode

SCHEMA_VERSION = 1
IDENT = re.compile(r'[a-z][a-z0-9_]{0,39}')
FROM_TRIGGER = 'trigger'
# The most rows or files that one step can be run for.
MOST_FOUND = 500


class Owner(StrEnum):
    """The one engine that schedules and runs a workflow. Never both."""

    LOCAL = 'local'
    N8N = 'n8n'


class _Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)


class ManualTrigger(_Strict):
    kind: Literal['manual'] = 'manual'


class ScheduleTrigger(_Strict):
    kind: Literal['schedule'] = 'schedule'
    # Minute, hour, day, month, weekday. Sunday is 0.
    cron: str
    # An IANA name. Empty means the time zone of this computer.
    zone: str = ''
    # What to do with a start that was missed while the computer was off.
    missed: Literal['run_once', 'skip'] = 'run_once'


class FileTrigger(_Strict):
    kind: Literal['file'] = 'file'
    folder: str
    pattern: str = '*'
    subfolders: bool = False
    event: Literal['New file', 'Changed file', 'Renamed file', 'Deleted file'] = 'New file'


class RunTrigger(_Strict):
    """After another automation has finished."""

    kind: Literal['run'] = 'run'
    workflow: str = ''
    result: Literal['success', 'failure', 'any'] = 'success'


class HookTrigger(_Strict):
    """A request of another program on this computer. It says only that it is time. Its content is not used."""

    kind: Literal['hook'] = 'hook'


class GitTrigger(_Strict):
    """A new commit on a branch of a repository on this computer."""

    kind: Literal['git'] = 'git'
    folder: str = ''
    branch: str = 'main'


class SystemTrigger(_Strict):
    """Once after each start of the computer, as soon as the background process is there."""

    kind: Literal['system'] = 'system'


class RecordTrigger(_Strict):
    """Something that happened to a record of an app. Steps that run for the trigger get the values of this one record."""

    kind: Literal['record'] = 'record'
    app: str = ''
    entity: str = ''
    # condition: it begins to meet the condition. low: a balance about it falls to its low level.
    event: Literal['added', 'changed', 'deleted', 'state', 'field', 'condition', 'low'] = 'added'
    # The state that is reached.
    state: str = ''
    # The field that changes, or the balance that gets low.
    field: str = ''
    # A formula of the fields. For every other event it leaves out the records that do not meet it.
    condition: str = Field(default='', max_length=300)


type Trigger = Annotated[
    ManualTrigger | ScheduleTrigger | FileTrigger | RunTrigger | HookTrigger | GitTrigger | SystemTrigger | RecordTrigger, Field(discriminator='kind')
]


type When = Literal['success', 'failure', 'always', 'found', 'empty']


class Step(_Strict):
    id: str
    capability: str
    version: int = 1
    title: str = Field(default='', max_length=80)
    params: dict[str, Any] = Field(default_factory=dict)
    after: tuple[str, ...] = ()
    # found and empty: the steps before worked, and handed on files or none.
    when: When = 'success'
    # Where a step that works on files takes them from: an earlier step, or the trigger.
    files_from: str = ''
    # Run once for each row or file that an earlier step found, or that the trigger hands on, and for how many at most.
    over: str = ''
    most: int = Field(default=0, ge=0, le=MOST_FOUND)
    timeout: int = Field(default=600, ge=5, le=14400)
    retries: int = Field(default=0, ge=0, le=5)

    @field_validator('id')
    @classmethod
    def _plain_id(cls, value: str) -> str:
        if not IDENT.fullmatch(value) or value == FROM_TRIGGER:
            raise ValueError('A step id is a short lower-case name such as back_up.')
        return value


class Workflow(_Strict):
    schema_version: Literal[1] = SCHEMA_VERSION
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default='', max_length=2000)
    owner: Owner = Owner.LOCAL
    trigger: Trigger = Field(default_factory=ManualTrigger)
    steps: tuple[Step, ...] = Field(min_length=1, max_length=50)
    # Whether independent steps go on after one has failed.
    on_failure: Literal['stop', 'continue'] = 'stop'
    parallel: int = Field(default=1, ge=1, le=8)

    def step(self, ident: str) -> Step:
        return next(step for step in self.steps if step.id == ident)

    def canonical(self) -> str:
        return encode(self._body())

    def _body(self) -> dict[str, Any]:
        """Without what a step does not use and earlier versions did not know, so that what was saved and approved before stays the same."""
        body = self.model_dump(mode='json')
        for step in body['steps']:
            if not step['over']:
                del step['over'], step['most']
        return body

    def behaviour(self) -> str:
        """Fingerprint of everything that changes what happens. Names and descriptions are left out."""
        body = self._body()
        del body['name'], body['description']
        for step in body['steps']:
            step.pop('title')
        # Approvals from before there was a choice of events stay valid.
        if body['trigger'].get('event') == 'New file':
            del body['trigger']['event']
        return digest(encode(body))

    def as_step(self) -> str:
        """Fingerprint of what it does when another app starts it. When it starts by itself does not matter then."""
        return self.model_copy(update={'trigger': ManualTrigger()}).behaviour()

    def ordered(self) -> list[Step]:
        """Steps with every one after those it depends on. Raises when they form a circle."""
        done: dict[str, Step] = {}
        left = list(self.steps)
        while left:
            ready = [s for s in left if all(parent in done for parent in s.after)]
            if not ready:
                raise ValueError('Some steps wait for each other or for a step that is missing.')
            for step in ready:
                done[step.id] = step
                left.remove(step)
        return list(done.values())
