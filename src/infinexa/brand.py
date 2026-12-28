"""Who this product is. brand.json is the only place where that is written: the interface, the build and the installer read it too.

What is null is not decided yet and is shown nowhere.
"""

import json
from pathlib import Path

_FACTS: dict[str, str | None] = json.loads(Path(__file__).with_name('brand.json').read_text(encoding='utf-8'))


def _fact(name: str) -> str:
    value = _FACTS[name]
    if not value:
        raise ValueError(f'brand.json says nothing about {name}.')
    return value


NAME, TAGLINE, DESCRIPTION, IDENTIFIER = (_fact(n) for n in ('name', 'tagline', 'description', 'identifier'))
# What answers in the interface, whichever provider writes the text.
ASSISTANT = f'{NAME} AI'
EXECUTABLE, INSTALLER, AGENT = (_fact(n) for n in ('executable', 'installer', 'agent'))
# The folder of the data, the start of the names in the vault, the entry for starting at sign-in, and what Windows groups windows by.
STORAGE, TASKBAR = _fact('storage'), _fact('taskbar')
LOGO, ICON = _fact('logo'), _fact('icon')
PUBLISHER, WEBSITE, SUPPORT, REPOSITORY = (_FACTS[n] or '' for n in ('publisher', 'website', 'support', 'repository'))
