"""Which chats are about the same words. Only words are compared: nothing is sent anywhere, and the words are never shown."""

import re
from collections.abc import Iterable

# The danda (U+0964 and U+0965) ends a sentence and is not a letter of a word.
WORD = re.compile(r'[\w\u0900-\u0963\u0966-\u097f]{3,}')
# Words that every request has, and words that the program writes in the titles and the first messages of its own chats. None of them says what a chat is about.
COMMON = frozenset(
    {
        'change',
        'correct',
        'correction',
        'propose',
        'something',
        'did',
        'work',
        'run',
        'new',
        'chat',
        'app',
        'want',
        'when',
        'there',
        'they',
        'karo',
        'karein',
        'mera',
        'mere',
        'the',
        'and',
        'for',
        'with',
        'this',
        'that',
        'what',
        'how',
        'you',
        'your',
        'please',
        'from',
        'into',
        'every',
        'each',
        'are',
        'was',
        'have',
        'has',
        'not',
        'but',
        'all',
        'can',
        'could',
        'would',
        'tell',
        'show',
        'make',
        'add',
        'use',
    }
)


def words(texts: Iterable[str]) -> frozenset[str]:
    return frozenset(w for text in texts for w in (m.casefold() for m in WORD.findall(text)) if w not in COMMON and not w.isdigit())


def ranked(mine: frozenset[str], others: list[tuple[str, frozenset[str]]], most: int) -> list[str]:
    """The ids of the others that share the most words with mine, most first. Ties keep the order they came in. Nothing without a shared word."""
    scored = sorted(((len(mine & found), n, ident) for n, (ident, found) in enumerate(others)), key=lambda s: (-s[0], s[1]))
    return [ident for shared, _, ident in scored if shared][:most]
