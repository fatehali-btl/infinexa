"""What the window and the background process both have to know to find each other. The window loads nothing else of it."""

HOST = '127.0.0.1'
# Between the window and the server, and between everybody and the background process.
PAGE_HEADER, HEADER = 'X-Infinexa', 'X-Infinexa-Token'
# Files in the data folder: where the background process can be reached, and proof that it lives.
NOTE, LOCK = 'agent.json', 'agent.lock'
# The process that starts a lost background process again, and the word of a person who ends the program that it must not.
GUARD, ENDING = 'guard.lock', 'agent.ending'
# The name of the API key for n8n in the store of the system.
N8N_KEY = 'n8n-api-key'


def hook_key(workflow: str) -> str:
    """The name in the store of the system of the key with which another program starts this one app."""
    return f'hook:{workflow}'
