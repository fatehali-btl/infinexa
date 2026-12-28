"""Text that only the same user on the same computer can read back."""

import base64
import sys

from infinexa import brand


def seal(text: str) -> str:
    if sys.platform != 'win32':
        return text  # The file itself is readable for its owner only.
    import win32crypt

    return base64.b64encode(win32crypt.CryptProtectData(text.encode(), brand.NAME, None, None, None, 0)).decode()


def unseal(text: str) -> str:
    if sys.platform != 'win32':
        return text
    import win32crypt

    return win32crypt.CryptUnprotectData(base64.b64decode(text), None, None, None, 0)[1].decode()
