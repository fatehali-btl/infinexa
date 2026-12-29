"""The file that only a password opens: the cipher against a published example, and every way in which a file can be changed."""

import ctypes
import io
import os
import tracemalloc

import pytest

from infinexa.persistence import sealed
from infinexa.persistence.sealed import MAGIC, TAG, BadBackup, WrongPassword

PASSWORD = 'correct horse battery'
PART = 1000
SEALED_PART = PART + TAG
HEAD = sealed._HEAD


@pytest.fixture(autouse=True)
def small(monkeypatch):
    """Short parts and a cheap key, so that many files can be tried. One test uses the real cost."""
    monkeypatch.setattr(sealed, 'CHUNK', PART)
    monkeypatch.setattr(sealed, 'COST', (14, 8, 1))


def seal(path, content: bytes, password: str = PASSWORD):
    with path.open('wb') as out:
        writer = sealed.Writer(out, password)
        writer.write(content)
        writer.finish()
    return path


def read(path, password: str = PASSWORD) -> bytes:
    with sealed.opened(path, password) as inside:
        return inside.read()


@pytest.fixture
def content() -> bytes:
    return os.urandom(3 * PART + 500)


@pytest.fixture
def file(tmp_path, content):
    return seal(tmp_path / 'file.sealed', content)


def test_the_cipher_gives_what_the_specification_of_gcm_gives():
    """Test case 16 of McGrew and Viega, for a key of 256 bits with more data that are only authenticated."""
    key, nonce = bytes.fromhex('feffe9928665731c6d6a8f9467308308' * 2), bytes.fromhex('cafebabefacedbaddecaf888')
    known = bytes.fromhex('feedfacedeadbeeffeedfacedeadbeefabaddad2')
    plain = bytes.fromhex('d9313225f88406e5a55909c5aff5269a86a7a9531534f7da2e4c303d8a318a721c3c0c95956809532fcf0e2449a6b525b16aedf5aa0de657ba637b39')
    made = bytes.fromhex(
        '522dc1f099567d07f47f37a32a84427d643a8cdcbfe5c0c97598a2bd2555d1aa8cb08e48590dbb3da7b08b1056828838c5f61e6393ba7a0abcc9f662'
        '76fc6ece0f4e1768cddf8853bb2d551b'
    )
    assert sealed._crypt(key, nonce, known, plain, None) == made
    assert sealed._crypt(key, nonce, known, made[:-TAG], made[-TAG:]) == plain
    with pytest.raises(BadBackup):
        sealed._crypt(key, nonce, known + b'x', made[:-TAG], made[-TAG:])


@pytest.mark.parametrize('size', [0, 1, PART - 1, PART, PART + 1, 2 * PART, 3 * PART + 7])
def test_every_length_comes_back(tmp_path, size):
    content = os.urandom(size)
    path = seal(tmp_path / 'x', content)
    assert read(path) == content
    assert path.stat().st_size == HEAD + size + max(1, -(-size // PART)) * TAG
    with sealed.opened(path, PASSWORD) as inside:
        for at in (0, size // 2, max(0, size - 3)):
            inside.seek(at)
            assert inside.read(PART + 5) == content[at : at + PART + 5]


def test_the_real_cost_and_nothing_readable_or_repeated_in_the_file(tmp_path, monkeypatch):
    monkeypatch.undo()
    assert sealed.COST == (17, 8, 1)
    content = b'a sentence that would be found ' * 100
    first, second = (seal(tmp_path / n, content).read_bytes() for n in ('a', 'b'))
    assert read(tmp_path / 'a') == content
    assert b'sentence' not in first
    assert PASSWORD.encode() not in first
    start = len(MAGIC) + 3
    assert first[start : start + 16] != second[start : start + 16], 'a fresh salt'
    assert first[HEAD:] != second[HEAD:]


def test_a_wrong_password_is_no_damage(file):
    for wrong in ('correct horse batterz', PASSWORD + ' ', ''):
        with pytest.raises(WrongPassword, match='password') as why:
            read(file, wrong)
        assert not wrong or wrong not in str(why.value)


def test_a_password_is_the_same_however_its_letters_are_written(tmp_path, content):
    path = seal(tmp_path / 'x', content, 'Zu\u0308richsee \u20ac 2000')
    assert read(path, 'Z\u00fcrichsee \u20ac 2000') == content


@pytest.mark.parametrize('password', ['', 'too short', 'x' * 201, 'a surrogate \ud800'])
def test_a_password_that_cannot_be_used_is_refused_and_not_repeated(tmp_path, password):
    with pytest.raises(ValueError, match='password') as why:
        seal(tmp_path / 'x', b'x', password)
    assert (tmp_path / 'x').read_bytes() == b''
    assert not password or password not in str(why.value)
    assert '\\ud800' not in str(why.value)


# Files that were changed.


def test_a_change_anywhere_in_the_head_is_noticed(file, tmp_path):
    whole = file.read_bytes()
    for at in [*range(len(MAGIC) + 3), *range(len(MAGIC) + 3, HEAD, 5), HEAD - 1]:
        (tmp_path / 'y').write_bytes(whole[:at] + bytes([whole[at] ^ 1]) + whole[at + 1 :])
        with pytest.raises((BadBackup, WrongPassword)):
            read(tmp_path / 'y')


def body(whole: bytes) -> list[bytes]:
    return [whole[at : at + SEALED_PART] for at in range(HEAD, len(whole), SEALED_PART)]


CHANGES = {
    'one bit of the first part': lambda p: [bytes([p[0][0] ^ 1]) + p[0][1:], *p[1:]],
    'one bit in the middle': lambda p: [p[0], p[1][:500] + bytes([p[1][500] ^ 128]) + p[1][501:], *p[2:]],
    'one bit of a tag': lambda p: [*p[:2], p[2][:-1] + bytes([p[2][-1] ^ 1]), p[3]],
    'one bit of the end': lambda p: [*p[:3], p[3][:-1] + bytes([p[3][-1] ^ 1])],
    'two parts exchanged': lambda p: [p[1], p[0], *p[2:]],
    'a part left out': lambda p: [p[0], *p[2:]],
    'a part twice': lambda p: [p[0], p[0], *p[1:]],
    'the last part cut off': lambda p: p[:3],
    'only the first part': lambda p: p[:1],
    'the last byte cut off': lambda p: [*p[:3], p[3][:-1]],
    'less than a tag left': lambda p: [*p[:3], p[3][:9]],
    'nothing left': lambda p: [],
    'a byte added': lambda p: [*p, b'x'],
    'a part added': lambda p: [*p, p[0]],
    'the last part again': lambda p: [*p, p[3]],
}


@pytest.mark.parametrize('how', CHANGES)
def test_a_change_of_the_parts_is_noticed_before_anything_is_given_out(file, how):
    whole = file.read_bytes()
    file.write_bytes(whole[:HEAD] + b''.join(CHANGES[how](body(whole))))
    with pytest.raises(BadBackup, match='damaged'):
        read(file)


def test_parts_of_another_file_with_the_same_password_do_not_fit(file, tmp_path, content):
    mine, other = file.read_bytes(), seal(tmp_path / 'other', content).read_bytes()
    file.write_bytes(mine[:HEAD] + b''.join([*body(mine)[:2], *body(other)[2:]]))
    with pytest.raises(BadBackup):
        read(file)


def test_what_was_cut_off_while_writing_is_never_whole(tmp_path, content):
    with (tmp_path / 'x').open('wb') as out:
        sealed.Writer(out, PASSWORD).write(content)
    with pytest.raises(BadBackup):
        read(tmp_path / 'x')


@pytest.mark.parametrize('cost', [(63, 8, 1), (19, 8, 1), (13, 8, 1), (14, 255, 1), (14, 8, 255), (14, 8, 0), (0, 0, 0)])
def test_the_cost_that_a_file_asks_for_is_limited_before_it_is_paid(file, monkeypatch, cost):
    whole = bytearray(file.read_bytes())
    whole[len(MAGIC) : len(MAGIC) + 3] = bytes(cost)
    file.write_bytes(whole)
    monkeypatch.setattr(sealed.hashlib, 'scrypt', lambda *a, **k: pytest.fail('this would have been paid'))
    with pytest.raises(BadBackup):
        read(file)
    with pytest.raises(BadBackup):
        sealed.check_head(file)


def test_a_newer_format_is_named_as_such(file):
    file.write_bytes(file.read_bytes().replace(b'/1\n', b'/2\n', 1))
    assert sealed.is_sealed(file)
    with pytest.raises(BadBackup, match='newer version'):
        sealed.check_head(file)


# The library.


@pytest.mark.parametrize('found', [[], ['no functions'], ['too old']])
def test_without_the_library_it_says_so_and_writes_nothing(tmp_path, monkeypatch, found):
    # LibreSSL has the same functions and answers with this number.
    relative = type('Relative', (), {n: staticmethod(lambda *a: 0x20000000) for n in sealed._NAMES})
    kinds = {'no functions': object(), 'too old': relative}
    monkeypatch.setattr(sealed, '_candidates', lambda: iter([kinds[f] for f in found]))
    sealed._library.cache_clear()
    try:
        assert 'OpenSSL 3' in sealed.missing()
        with pytest.raises(sealed.Unavailable):
            seal(tmp_path / 'x', b'secret')
        assert (tmp_path / 'x').read_bytes() == b''
    finally:
        sealed._library.cache_clear()


def test_the_library_is_the_one_that_python_has_loaded():
    assert sealed.missing() == ''
    assert isinstance(sealed._library(), ctypes.CDLL)


def test_a_large_file_never_lies_in_memory(tmp_path, monkeypatch):
    monkeypatch.setattr(sealed, 'CHUNK', 1 << 20)
    piece, count = os.urandom(3_000_000), 25
    tracemalloc.start()
    try:
        with (tmp_path / 'x').open('wb') as out:
            writer = sealed.Writer(out, PASSWORD)
            for _ in range(count):
                writer.write(piece)
            writer.finish()
        with sealed.opened(tmp_path / 'x', PASSWORD) as inside:
            size = 0
            while part := inside.read(io.DEFAULT_BUFFER_SIZE * 64):
                size += len(part)
        assert size == count * len(piece)
        assert tracemalloc.get_traced_memory()[1] < 15_000_000
    finally:
        tracemalloc.stop()
