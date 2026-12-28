"""Secrets in the vault of the operating system. They never enter the database, a workflow, a log or a prompt."""

import sys

from infinexa import brand
from infinexa.kernel import legacy

PREFIX = f'{brand.STORAGE}/'
_NOT_FOUND = 1168


class Vault:
    """profile keeps the secrets of a test or a second data folder apart.

    With earlier, a secret that is not there is looked up under the earlier name of this product. It is read in place: nothing is listed,
    copied or changed, and the earlier version goes on working. Saving a key again stores it under the name of today.
    """

    def __init__(self, profile: str = 'default', earlier: bool = False):
        self._prefix = f'{PREFIX}{profile}/'
        self._earlier = Vault(profile) if earlier else None
        if self._earlier:
            self._earlier._prefix = f'{legacy.STORAGE}/{profile}/'

    def get(self, name: str) -> str:
        return self._read(name) or (self._earlier.get(name) if self._earlier else '')

    def _read(self, name: str) -> str:
        if sys.platform == 'win32':
            import pywintypes
            import win32cred

            try:
                blob = win32cred.CredRead(self._prefix + name, win32cred.CRED_TYPE_GENERIC)['CredentialBlob']
            except pywintypes.error as error:
                if error.winerror == _NOT_FOUND:
                    return ''
                raise
            return blob if isinstance(blob, str) else blob.decode('utf-16le')
        import keyring

        return keyring.get_password(self._prefix + name, 'user') or ''

    def set(self, name: str, value: str) -> None:
        if not value:
            raise ValueError('Enter a value.')
        if sys.platform == 'win32':
            import win32cred

            win32cred.CredWrite(
                {
                    'Type': win32cred.CRED_TYPE_GENERIC,
                    'TargetName': self._prefix + name,
                    'UserName': 'user',
                    'CredentialBlob': value,
                    'Persist': win32cred.CRED_PERSIST_LOCAL_MACHINE,
                },
                0,
            )
        else:
            import keyring

            keyring.set_password(self._prefix + name, 'user', value)

    def remove(self, name: str) -> None:
        if self._earlier:
            # Otherwise a key that somebody removed would come back.
            self._earlier.remove(name)
        if not self._read(name):
            return
        if sys.platform == 'win32':
            import win32cred

            win32cred.CredDelete(self._prefix + name, win32cred.CRED_TYPE_GENERIC, 0)
        else:
            import keyring

            keyring.delete_password(self._prefix + name, 'user')


class MemoryVault(Vault):
    """For tests. Nothing reaches the operating system."""

    def __init__(self) -> None:
        super().__init__('memory')
        self._values: dict[str, str] = {}

    def get(self, name: str) -> str:
        return self._values.get(name, '')

    def set(self, name: str, value: str) -> None:
        self._values[name] = value

    def remove(self, name: str) -> None:
        self._values.pop(name, None)
