"""Preferences. Secrets do not belong here, see kernel/vault.py."""

import json
from collections.abc import Callable
from typing import Any

from infinexa.persistence.database import Database

DEFAULTS: dict[str, Any] = {
    'theme': 'System',
    'notify': 'All',
    'told_about_tray': False,
    'paused': False,
    'advanced': False,
    'provider': 'guide',
    'model': '',
    'ollama_address': 'http://127.0.0.1:11434',
    # The most tokens that one request to a local model may use (0: as much as the model allows). A larger window needs more memory.
    'ollama_window': 32768,
    'openai_address': 'https://api.openai.com/v1',
    # Providers that charge for use and that the user agreed to, by name.
    'paid_agreed': [],
    'n8n_address': '',
    # The credentials that this application made in n8n: {'address', 'gateway', 'webhook', 'called', 'header'}.
    # The last two are missing when they were made under the earlier name of this product.
    'n8n_credentials': {},
    'agent_port': 0,
    # Files that are being handed over, by automation: {'since', 'key', 'handled'}. Left only by a process that was lost meanwhile.
    'files_starting': {},
    'geometry': '',
    # Counts changes of installed extensions, so that both processes notice them.
    'extensions_revision': 0,
    # What an extension needs to know, by its id. Keys are in the vault.
    'extension_settings': {},
    # Preferences of the web interface, by the keys of domain/preferences.py.
    'preferences': {},
    'shortcuts': {},
}


class Settings:
    def __init__(self, database: Database):
        self._database = database

    def get(self, name: str) -> Any:
        rows = self._database.read('select value from settings where name=?', name)
        return json.loads(rows[0][0]) if rows else DEFAULTS[name]

    def set(self, name: str, value: Any) -> None:
        if name not in DEFAULTS:
            raise KeyError(name)
        with self._database.write() as c:
            c.execute('insert or replace into settings values(?,?)', (name, json.dumps(value)))

    def change(self, name: str, how: Callable[[Any], Any]) -> None:
        """Read and write in one transaction, for a value that several people change parts of. how gets the value and gives the new one."""
        with self._database.write() as c:
            row = c.execute('select value from settings where name=?', (name,)).fetchone()
            value = how(json.loads(row[0]) if row else DEFAULTS[name])
            c.execute('insert or replace into settings values(?,?)', (name, json.dumps(value)))
