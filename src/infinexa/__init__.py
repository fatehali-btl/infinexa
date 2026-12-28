"""Infinexa. What it is called stands in brand.json."""

__version__ = '0.5.0'

import os as _os

# Pydantic looks through all installed packages for plugins at every start. None is used here.
_os.environ.setdefault('PYDANTIC_DISABLE_PLUGINS', '__all__')
