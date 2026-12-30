"""Which files a record can keep: how large, how many and of which kind.

The same checks hold for a file that a person adds and for one that comes back with a backup. A file is stored and given back as it is.
Nothing opens it, runs it or shows it inside the program.
"""

import unicodedata

LARGEST = 10_000_000
MOST_PER_RECORD = 10
# All files of a data folder together, so that a backup stays possible.
MOST_IN_ALL = 500_000_000
LONGEST_NAME = 200
# Normalising can shorten a name (a letter and its mark become one), but never to less than a fifth. Longer is refused before any work is done.
_LONGEST_GIVEN = 5 * LONGEST_NAME
# What the program makes for a record and a file: 32 small hexadecimal letters. Anything else comes from outside and goes into addresses.
IDENT_LENGTH = 32


def is_ident(value: object) -> bool:
    return isinstance(value, str) and len(value) == IDENT_LENGTH and all(c in '0123456789abcdef' for c in value)


# Documents, sheets, slides, pictures and text. Nothing that a computer runs when it is opened, and no web page or archive.
_STARTS: dict[str, tuple[bytes, ...]] = {
    'pdf': (b'%PDF-',),
    'png': (b'\x89PNG\r\n\x1a\n',),
    'jpg': (b'\xff\xd8\xff',),
    'jpeg': (b'\xff\xd8\xff',),
    'gif': (b'GIF87a', b'GIF89a'),
    'webp': (b'RIFF',),
    **dict.fromkeys(('docx', 'xlsx', 'pptx', 'odt', 'ods', 'odp'), (b'PK\x03\x04',)),
}
_TEXT = ('txt', 'csv', 'md')
KINDS = tuple(sorted((*_STARTS, *_TEXT)))
# They turn the order of letters around, so that a name can look like one of another kind. Marks of right-to-left writing stay.
_TURNS = frozenset('\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069')


def name_of(given: str) -> str:
    """The name alone, without folders, in any writing. Raises with a sentence for people."""
    alone = given.replace('\\', '/').rsplit('/', 1)[-1]
    if len(alone) > _LONGEST_GIVEN:
        raise ValueError(f'The name of this file is longer than {LONGEST_NAME} characters. Shorten it.')
    name = unicodedata.normalize('NFC', alone).strip().rstrip('. ')
    if not name or any(c in _TURNS or unicodedata.category(c) in ('Cc', 'Cs', 'Zl', 'Zp') for c in name):
        raise ValueError('This file needs another name.')
    if len(name) > LONGEST_NAME:
        raise ValueError(f'The name of this file is longer than {LONGEST_NAME} characters. Shorten it.')
    return name


def check(name: str, content: bytes) -> None:
    """The kind is said by the name, and what is inside has to fit it."""
    kind = name.rsplit('.', 1)[-1].casefold() if '.' in name else ''
    if kind not in KINDS:
        raise ValueError(f'This kind of file cannot be added. Possible are: {", ".join(KINDS)}.')
    if not content:
        raise ValueError('This file is empty.')
    if len(content) > LARGEST:
        raise ValueError(f'This file is larger than {LARGEST // 1_000_000} MB.')
    starts = _STARTS.get(kind)
    if starts:
        fits = content.startswith(starts) and (kind != 'webp' or content[8:12] == b'WEBP')
    else:
        # Text of any encoding. Only UTF-16 and UTF-32 hold empty bytes, and they say so at the start.
        fits = content.startswith((b'\xff\xfe', b'\xfe\xff', b'\x00\x00\xfe\xff')) or b'\x00' not in content
    if not fits:
        raise ValueError(f'This file is not what its name says: it is no {kind.upper()} file.')
