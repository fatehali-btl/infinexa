"""A file that only a password opens. The cipher is AES-256-GCM of the OpenSSL that Python brings along, and the key comes from scrypt.

    name and number of the format, ended by a new line
    cost of scrypt (three bytes: log2 of n, r, p), salt (16 bytes), beginning of the nonces (7 bytes)
    proof (32 bytes): HMAC-SHA-256 of everything before it, with the second half of what scrypt gives
    parts: 1 MiB each and the last one shorter, each followed by its tag of 16 bytes

The nonce of a part is the beginning, its number and whether it is the last one. The whole head belongs to what each tag covers. So a part that was
changed, moved, left out or added is noticed, and nothing is given out before its tag was right. Password and key are never written or logged.
"""

import ctypes
import functools
import hashlib
import hmac
import io
import logging
import secrets
import struct
import sys
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import IO, Any

from infinexa import brand

log = logging.getLogger(__name__)
FAMILY = f'{brand.IDENTIFIER}-sealed-backup/'.encode()
MAGIC = FAMILY + b'1\n'
ENDING = '.sealed'
CHUNK, TAG = 1 << 20, 16
# log2 of n, r and p. Takes 128 MB of memory for a moment, so that guessing is expensive.
COST = (17, 8, 1)
SHORTEST, LONGEST = 10, 200
_COST, _START, _PROOF = struct.Struct('>BBB'), struct.Struct('>16s7s'), 32
_HEAD = len(MAGIC) + _COST.size + _START.size + _PROOF
_GET_TAG, _SET_TAG = 0x10, 0x11
_NAMES = (
    'OpenSSL_version_num', 'EVP_aes_256_gcm', 'EVP_CIPHER_CTX_new', 'EVP_CIPHER_CTX_free', 'EVP_CIPHER_CTX_ctrl', 'EVP_EncryptInit_ex',
    'EVP_EncryptUpdate', 'EVP_EncryptFinal_ex', 'EVP_DecryptInit_ex', 'EVP_DecryptUpdate', 'EVP_DecryptFinal_ex',
)  # fmt: skip


class BadBackup(ValueError):
    pass


class WrongPassword(ValueError):
    pass


class Unavailable(ValueError):
    pass


DAMAGED = 'This backup is damaged. Use another copy of it.'


# The library.


def _candidates() -> Iterator[ctypes.CDLL]:
    """Only what Python itself has loaded already. A search by name could find a file that somebody else put there."""
    import _hashlib

    if sys.platform == 'win32':
        find = ctypes.WinDLL('kernel32').GetModuleHandleW
        find.argtypes, find.restype = [ctypes.c_wchar_p], ctypes.c_void_p
        for name in ('libcrypto-3.dll', 'libcrypto-3-x64.dll', 'libcrypto-3-arm64.dll'):
            if handle := find(name):
                yield ctypes.CDLL(name, handle=handle)
        return
    # Looking a name up in a module also looks into the libraries that it needs. None is the program itself, when OpenSSL is built into it.
    for name in (getattr(_hashlib, '__file__', None), None):
        try:
            yield ctypes.CDLL(name)
        except OSError:
            log.info('OpenSSL was not found in %s', name)


@functools.cache
def _library() -> ctypes.CDLL:
    for found in _candidates():
        if not all(hasattr(found, name) for name in _NAMES):
            continue
        found.OpenSSL_version_num.restype = ctypes.c_ulong
        # LibreSSL and other relatives answer with less than 3.
        if found.OpenSSL_version_num() >> 28 < 3:
            continue
        pointer, number, data = ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p
        found.EVP_aes_256_gcm.argtypes, found.EVP_aes_256_gcm.restype = [], pointer
        found.EVP_CIPHER_CTX_new.argtypes, found.EVP_CIPHER_CTX_new.restype = [], pointer
        found.EVP_CIPHER_CTX_free.argtypes, found.EVP_CIPHER_CTX_free.restype = [pointer], None
        found.EVP_CIPHER_CTX_ctrl.argtypes = [pointer, number, number, pointer]
        for way in ('Encrypt', 'Decrypt'):
            getattr(found, f'EVP_{way}Init_ex').argtypes = [pointer, pointer, pointer, data, data]
            getattr(found, f'EVP_{way}Update').argtypes = [pointer, pointer, ctypes.POINTER(number), data, number]
            getattr(found, f'EVP_{way}Final_ex').argtypes = [pointer, pointer, ctypes.POINTER(number)]
        return found
    raise Unavailable('This computer has no OpenSSL 3 that can be used, so a backup with a password can be neither made nor opened here.')


def missing() -> str:
    """Why no password is possible here, or ''."""
    try:
        _library()
    except Unavailable as why:
        return str(why)
    return ''


def _crypt(key: bytes, nonce: bytes, known: bytes, data: bytes, tag: bytes | None) -> bytes:
    """Without a tag: seal, and give the tag at the end. With one: open, or fail."""
    lib, way = _library(), 'Encrypt' if tag is None else 'Decrypt'
    begin, update, finish = (getattr(lib, f'EVP_{way}{n}') for n in ('Init_ex', 'Update', 'Final_ex'))
    context = lib.EVP_CIPHER_CTX_new()
    if not context:
        raise MemoryError
    try:
        out, n = ctypes.create_string_buffer(len(data) + TAG), ctypes.c_int()
        good = begin(context, lib.EVP_aes_256_gcm(), None, key, nonce) == 1
        good = good and update(context, None, ctypes.byref(n), known, len(known)) == 1
        good = good and update(context, out, ctypes.byref(n), data, len(data)) == 1 and n.value == len(data)
        if good and tag is not None:
            good = lib.EVP_CIPHER_CTX_ctrl(context, _SET_TAG, TAG, ctypes.create_string_buffer(tag, TAG)) == 1
        rest = ctypes.create_string_buffer(TAG)
        good = good and finish(context, rest, ctypes.byref(n)) == 1
        if good and tag is None:
            good = lib.EVP_CIPHER_CTX_ctrl(context, _GET_TAG, TAG, rest) == 1
        if not good:
            if tag is None:
                raise OSError('The backup could not be encrypted.')
            raise BadBackup(DAMAGED)
        made = ctypes.string_at(out, len(data))
        return made + rest.raw if tag is None else made
    finally:
        lib.EVP_CIPHER_CTX_free(context)


# The password.


def _bytes(password: str) -> bytes:
    try:
        # The same letters are written in different ways on different systems.
        return unicodedata.normalize('NFC', password).encode()
    except UnicodeEncodeError:
        # The error of Python would name the letter.
        raise ValueError('This password holds a character that is not possible.') from None


def usable(password: str) -> None:
    """Before anything is made with it."""
    _library()
    if not SHORTEST <= len(password) <= LONGEST:
        raise ValueError(f'Enter a password with {SHORTEST} to {LONGEST} characters. Without it nobody can open the backup, and it is kept nowhere.')
    _bytes(password)


def _keys(password: str, cost: tuple[int, int, int], salt: bytes) -> tuple[bytes, bytes]:
    n, r, p = 1 << cost[0], cost[1], cost[2]
    made = hashlib.scrypt(_bytes(password), salt=salt, n=n, r=r, p=p, maxmem=256 * r * (n + p + 2), dklen=64)
    return made[:32], made[32:]


# Writing.


class Writer(io.RawIOBase):
    """Takes everything in order. Only `finish` sets the end mark, so what was cut off is never taken for whole."""

    def __init__(self, out: IO[bytes], password: str):
        super().__init__()
        usable(password)
        salt, self._begin = secrets.token_bytes(16), secrets.token_bytes(7)
        self._key, proof = _keys(password, COST, salt)
        head = MAGIC + _COST.pack(*COST) + _START.pack(salt, self._begin)
        self._head = head + hmac.digest(proof, head, 'sha256')
        self._out, self._number, self._left = out, 0, bytearray()
        out.write(self._head)

    def writable(self) -> bool:
        return True

    def write(self, data: Any) -> int:
        with memoryview(data) as view, view.cast('B') as given:
            for at in range(0, len(given), CHUNK):
                self._left += given[at : at + CHUNK]
                # A full part waits until more comes, because it may be the last one.
                while len(self._left) > CHUNK:
                    self._part(bytes(self._left[:CHUNK]), last=False)
                    del self._left[:CHUNK]
            return len(given)

    def finish(self) -> None:
        self._part(bytes(self._left), last=True)
        self._left.clear()

    def _part(self, data: bytes, *, last: bool) -> None:
        self._out.write(_crypt(self._key, _nonce(self._begin, self._number, last), self._head, data, None))
        self._number += 1


def _nonce(begin: bytes, number: int, last: bool) -> bytes:
    return begin + struct.pack('>IB', number, last)


# Reading.


def is_sealed(file: Path) -> bool:
    with file.open('rb') as inside:
        return inside.read(len(FAMILY)) == FAMILY


def check_head(file: Path) -> None:
    """What can be said without the password: whether this version can read it. The costs of a file are limited before they are used."""
    with file.open('rb') as inside:
        _cost(inside.read(_HEAD), file.stat().st_size)


def _cost(head: bytes, size: int) -> tuple[int, int, int]:
    if not head.startswith(MAGIC):
        number = head[len(FAMILY) :].partition(b'\n')[0]
        if head.startswith(FAMILY) and number.isdigit() and len(number) < 9 and int(number) > 1:
            raise BadBackup(f'A newer version made this backup. Update {brand.NAME} first.')
        raise BadBackup(DAMAGED)
    if len(head) < _HEAD or size < _HEAD + TAG:
        raise BadBackup(DAMAGED)
    n, r, p = _COST.unpack_from(head, len(MAGIC))
    if not (14 <= n <= 18 and r == 8 and 1 <= p <= 2):
        raise BadBackup(DAMAGED)
    return n, r, p


class _Reader(io.RawIOBase):
    """The content, at any place of it. Each part is given out only after its tag was right."""

    def __init__(self, file: IO[bytes], password: str):
        super().__init__()
        size = file.seek(0, io.SEEK_END)
        file.seek(0)
        self._file, self._head = file, file.read(_HEAD)
        cost = _cost(self._head, size)
        salt, self._begin = _START.unpack_from(self._head, len(MAGIC) + _COST.size)
        self._key, proof = _keys(password, cost, salt)
        if not hmac.compare_digest(hmac.digest(proof, self._head[:-_PROOF], 'sha256'), self._head[-_PROOF:]):
            raise WrongPassword('The password is not right, or the beginning of the file is damaged.')
        body = size - _HEAD
        self._count = -(-body // (CHUNK + TAG))
        self._size = body - self._count * TAG
        self._at, self._number, self._part = 0, -1, b''
        # Everything once in order, so that no damage is found only when half of it was used.
        for number in range(self._count):
            self._load(number)

    def _load(self, number: int) -> None:
        self._file.seek(_HEAD + number * (CHUNK + TAG))
        data = self._file.read(CHUNK + TAG)
        if len(data) < TAG:
            raise BadBackup(DAMAGED)
        self._part = _crypt(self._key, _nonce(self._begin, number, number == self._count - 1), self._head, data[:-TAG], data[-TAG:])
        self._number = number

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._at

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        at = offset + {io.SEEK_SET: 0, io.SEEK_CUR: self._at, io.SEEK_END: self._size}[whence]
        if at < 0:
            raise OSError('There is nothing before the beginning.')
        self._at = at
        return at

    def readinto(self, buffer: Any) -> int:
        if self._at >= self._size:
            return 0
        number, start = divmod(self._at, CHUNK)
        if number != self._number:
            self._load(number)
        with memoryview(buffer) as view, view.cast('B') as room:
            data = self._part[start : start + len(room)]
            room[: len(data)] = data
        self._at += len(data)
        return len(data)


@contextmanager
def opened(file: Path, password: str) -> Iterator[IO[bytes]]:
    """The content of a sealed file. Nothing of it is written anywhere."""
    if not password:
        raise WrongPassword('This backup has a password. Enter it.')
    _library()
    with file.open('rb') as raw, io.BufferedReader(_Reader(raw, password)) as inside:
        yield inside
