"""An isolated n8n for development and tests. Not part of the product, and never the n8n of a user.

    python scripts/dev_n8n.py install     n8n from the npm registry into .runtime/n8n (about 2.4 GB)
    python scripts/dev_n8n.py run         start it on port 5690 and print an API key

The product itself connects only through the public API, with a key that the user makes in the settings of n8n. n8n has
no public way to make the first key, so this script uses the login of its own web page for that.
"""

import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import bcrypt
import httpx

PROJECT = Path(__file__).resolve().parents[1]
RUNTIME = PROJECT / '.runtime' / 'n8n'
VERSION = '2.49.9'
SCOPES = [
    'workflow:create', 'workflow:read', 'workflow:list', 'workflow:update', 'workflow:delete', 'workflow:activate', 'workflow:deactivate',
    'execution:read', 'execution:list', 'execution:stop', 'credential:create', 'credential:list', 'credential:delete',
]  # fmt: skip


def installed() -> bool:
    return (RUNTIME / 'node_modules' / 'n8n' / 'bin' / 'n8n').is_file()


def install() -> None:
    RUNTIME.mkdir(parents=True, exist_ok=True)
    (RUNTIME / 'package.json').write_text('{"name":"apn-n8n-runtime","private":true}', encoding='utf-8')
    npm = shutil.which('npm') or sys.exit('Install Node.js 24 first.')
    subprocess.run([npm, 'install', f'n8n@{VERSION}', '--no-audit', '--no-fund'], cwd=RUNTIME, check=True)


def free_ports(first: int) -> int:
    """The first port from `first` on where n8n and its task broker (the next port) can both listen."""
    for port in range(first, first + 200, 2):
        try:
            for number in (port, port + 1):
                with socket.socket() as probe:
                    if sys.platform == 'win32':
                        probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                    probe.bind(('127.0.0.1', number))
            return port
        except OSError:
            continue
    raise RuntimeError('No free port was found.')


class DevN8n:
    """One n8n process with a data folder of its own."""

    def __init__(self, folder: Path, port: int = 5690):
        self.folder, self.port = folder, port
        self.address = f'http://127.0.0.1:{port}'
        self.process: subprocess.Popen | None = None
        self.folder.mkdir(parents=True, exist_ok=True)
        self._account = self.folder / 'dev-account.json'
        if not self._account.exists():
            value = {'email': 'owner@example.invalid', 'password': 'Aa1' + secrets.token_urlsafe(18), 'encryption': secrets.token_hex(24)}
            self._account.write_text(json.dumps(value), encoding='utf-8')
        self.account = json.loads(self._account.read_text(encoding='utf-8'))

    def start(self, wait: float = 180) -> float:
        """Start and return the seconds until it answered."""
        hashed = bcrypt.hashpw(self.account['password'].encode(), bcrypt.gensalt(10)).decode()
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('N8N_', 'DB_'))}
        env.update(
            N8N_USER_FOLDER=str(self.folder), N8N_PORT=str(self.port), N8N_LISTEN_ADDRESS='127.0.0.1', N8N_HOST='127.0.0.1',
            N8N_ENCRYPTION_KEY=self.account['encryption'], N8N_DIAGNOSTICS_ENABLED='false', N8N_VERSION_NOTIFICATIONS_ENABLED='false',
            N8N_TEMPLATES_ENABLED='false', N8N_PERSONALIZATION_ENABLED='false', N8N_SECURE_COOKIE='false', N8N_RUNNERS_BROKER_PORT=str(self.port + 1),
            N8N_INSTANCE_OWNER_MANAGED_BY_ENV='true', N8N_INSTANCE_OWNER_EMAIL=self.account['email'], N8N_INSTANCE_OWNER_FIRST_NAME='Dev',
            N8N_INSTANCE_OWNER_LAST_NAME='Owner', N8N_INSTANCE_OWNER_PASSWORD_HASH=hashed,
        )  # fmt: skip
        node = shutil.which('node') or sys.exit('Install Node.js 24 first.')
        self._log = (self.folder / 'n8n.log').open('ab')
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
        began = time.monotonic()
        self.process = subprocess.Popen(
            [node, str(RUNTIME / 'node_modules/n8n/bin/n8n'), 'start'],
            cwd=self.folder,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=self._log,
            stderr=self._log,
            creationflags=flags,
        )
        while time.monotonic() - began < wait:
            if self.process.poll() is not None:
                raise RuntimeError(f'n8n ended with {self.process.returncode}. See {self.folder / "n8n.log"}')
            try:
                # healthz answers before the API is there, so the API is asked.
                if httpx.get(self.address + '/api/v1/workflows', timeout=2, trust_env=False).status_code == 401:
                    return time.monotonic() - began
            except httpx.HTTPError:
                pass
            time.sleep(0.25)
        self.stop()
        raise TimeoutError('n8n did not start in time.')

    def key(self) -> str:
        """An API key, made once and kept in the folder of this instance."""
        kept = self.folder / 'dev-key.txt'
        if kept.exists():
            return kept.read_text(encoding='utf-8')
        with httpx.Client(base_url=self.address, trust_env=False, timeout=20, headers={'browser-id': 'dev'}) as web:
            login = web.post('/rest/login', json={'emailOrLdapLoginId': self.account['email'], 'password': self.account['password']})
            login.raise_for_status()
            made = web.post('/rest/api-keys', json={'label': 'dev', 'expiresAt': None, 'scopes': SCOPES})
            if made.is_error:
                raise RuntimeError(made.text[:500])
            value = made.json()['data']['rawApiKey']
        kept.write_text(value, encoding='utf-8')
        return value

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            if sys.platform == 'win32':
                subprocess.run(['taskkill', '/PID', str(self.process.pid), '/T', '/F'], capture_output=True, check=False)
            else:
                self.process.terminate()
            self.process.wait(20)
        if hasattr(self, '_log'):
            self._log.close()


if __name__ == '__main__':
    if sys.argv[1:] == ['install']:
        install()
    elif sys.argv[1:] == ['run']:
        instance = DevN8n(PROJECT / '.work' / 'n8n-dev')
        print(f'Ready after {instance.start():.1f} s at {instance.address}')
        print('API key:', instance.key())
        try:
            instance.process.wait()
        except KeyboardInterrupt:
            instance.stop()
    else:
        sys.exit(__doc__)
