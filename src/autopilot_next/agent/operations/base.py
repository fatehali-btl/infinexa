"""What a step type is. Everything Studio knows about one is written in a single Step."""

from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Field:
    """One setting of a step.

    kind decides how it is edited, checked and protected:
    path      a folder the step uses. It is locked while running and bound to the approval.
    program   an executable. Its contents are bound to the approval.
    app       an application to open. Its updates need no new approval.
    size      a whole number, for example of GB
    files     a list of files and folders that the user picked
    pattern   a filename pattern such as *.pdf
    branch    a Git branch or remote name
    code      source text. Only a drafted step lets the assistant write it.
    inputs    the script's own form. See tool_inputs.py.
    label     the name the user gave the step
    url, choice, list, flag
    """

    name: str
    label: str
    kind: str
    default: object = ''
    # Whether the assistant may set it: '' never, 'optional' or 'required'.
    planner: str = ''
    options: tuple = ()
    # An extra field is left out of a step that does not use it, as in every step saved before it existed.
    extra: bool = False


@dataclass(frozen=True)
class Step:
    name: str
    icon: str
    category: str
    hint: str
    needs: str
    # Shown before approval. State what it can touch.
    access: str
    # run(task, action, dry) returns a status, or None for the usual one.
    run: Callable
    fields: tuple = ()
    # check(action, folder, check_resources) raises ValueError. Common fields are checked already.
    check: Callable | None = None
    # One line about the configured action, and what a run shows when there is none.
    summary: Callable | None = None
    target: str = ''
    folder_label: str = 'Folder'
    read_only: bool = False  # Safe to repeat, so it can retry by itself.
    sensitive: bool = False  # Named in the warning before approval.
    manual: bool = False  # Set up by hand only. Never proposed by AI, never started by a preview.
    drafted: bool = False  # Set up by hand, but the assistant may write its code. It never runs unreviewed.
    full_access: bool = False  # Runs a program or code chosen by the user.
    git: bool = False  # Needs Git and locks the whole repository.
    gives_files: bool = False  # Its files, and how many, can be used by later steps.
    takes_files: str = ''  # Uses files from an earlier step or the trigger: '', 'optional' or 'required'.
    captures_output: bool = False  # Its output can be saved in local history.
    shares_folder: bool = False  # Changes nothing in its folder, so it does not wait for it.
    at_home: bool = False  # Starts with the user's home folder instead of an empty one.

    def defaults(self):
        return {f.name: deepcopy(f.default) for f in self.fields if not f.extra}

    def new(self, folder=''):
        return dict(type=self.name, folder=folder or (str(Path.home()) if self.at_home else ''), **self.defaults())

    def keys(self):
        return {'type', 'folder', *(f.name for f in self.fields)}

    def fits(self, action):
        """Whether an action has the fields of this step and no others."""
        return self.new().keys() <= action.keys() <= self.keys()

    def names(self, *kinds):
        return [f.name for f in self.fields if f.kind in kinds]
