"""Which older words of a long chat are sent again. Picked by counting words, so it costs no request and nobody's words are retold.

It looks at the messages as they are stored now and keeps no copy, so what a person changed or deleted cannot come back from here. That two messages
speak of the same matter is guessed from the words they share. So an older one is marked and never dropped as wrong, and the newer one is sent with it.
"""

import math
import re
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cached_property

# A time or an amount such as 17:30 is one word. The second range is Devanagari, whose vowel signs are not letters for Python.
_WORD = re.compile(r'\d+(?:[.:,]\d+)+|[\w\u0900-\u097f]+')
_SENTENCE = re.compile(r'(?<=[.!?।])\s+')
# Words that say nothing about the matter, in English and in Hindi in both scripts.
_EMPTY = frozenset(
    _WORD.findall("""
    a about after again all also am an and any are as at be because been before but by can could did do does doing done for from get go going had has have
    he her here hers him his how i if in into is it its just let like make me more my no not now of off ok okay on one or our out over please she should
    so some than thank thanks that the their them then there these they this those to too up us use very want was we were what when where which who why
    will with would yes you your aur bhi ek hai hain ho hota ka kar karna karo ke ki kiya ko kya main me mera mere mein nahi par raha se tha thi toh wo ye
    yeh ab goes went gone earlier said told tell say actually instead only longer sorry है हैं का की के को में से और यह वह मैं पर तो भी हो था थी क्या अब""")
)
# How people say that something holds from now on.
_RULE = re.compile(
    r"\b(?:always|never|must|only|every|except|don't|do not|should not|important|remember|decided?|agreed|confirmed|requirement|rule|limit|"
    r'at (?:most|least)|from now on|instead|hamesha|kabhi|sirf|zaroori|yaad)\b',
    re.IGNORECASE,
)
# How they say that something is different now. The second kind also says other things, so it never makes sure that something was replaced.
_CORRECTS = re.compile(
    r'\b(?:actually|instead|rather than|correction|no longer|not any ?more|(?:re)?(?:named|changed|moved|switched) (?:to|from|into)|badal\w*|'
    r'(?:change|move|switch|rename)\b.{1,60}\b(?:to|into))\b',
    re.IGNORECASE,
)
_NOW = re.compile(r'\b(?:now|from now on|only|ab|sirf|new|cut|raised|lowered|reduced|increased|postponed|prolonged|extended|renamed|replaced)\b', re.IGNORECASE)
_FORBIDS = re.compile(r"\b(?:never|not|don't|must ?n[o']t|kabhi nahi|mat)\b", re.IGNORECASE)
_ONLY = re.compile(r'\b(?:only|sirf)\b', re.IGNORECASE)
_ADDS = re.compile(r'\b(?:also|too|as well|additionally|bhi)\b', re.IGNORECASE)
_QUESTION = re.compile(
    r'(?:can|could|may|is|are|do|does|did|will|would|should|what|which|who|whose|when|where|why|how|kya|kaun|kab|kahan|kaise|kitn\w+)\b', re.IGNORECASE
)
# A request in the form of a question, such as “Can you use Heron instead?”, and a question that only sounds like one.
_POLITE = re.compile(r'(?:(?:please|sorry|okay|ok|hi|and|but),? )*(?:(?:can|could|would|will) (?:you|we)|kya (?:aap|tum))\b', re.IGNORECASE)
_WONDERS = re.compile(r'\b(?:tell|explain|remind|why|whether|what|who|how)\b', re.IGNORECASE)
_AGREED = re.compile(r'\b(?:from now on|ab se)\b', re.IGNORECASE)
# A number or a name within a sentence: what a correction usually puts in.
_VALUE = re.compile(
    r'\d[\d.:,]*\w*|(?<=[a-z,] )[A-Z]\w*|\b(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|fifty|hundred)\b'
)
_ASKS_ANSWER = re.compile(
    r'\b(?:you|your|aap(?:ne|ka)?|tum(?:ne)?)\b.{0,30}\b(?:said|suggest\w*|propos\w*|wrote|answer\w*|recommend\w*|told|kaha|bataya)\b', re.IGNORECASE
)
# Verbs of arranging something, which say nothing about what is arranged.
_DOES = 'put set use keep send store save give take move change switch rename call name belong let have allow start correction longer'
_ENDINGS = ('ments', 'ment', 'ings', 'ing', 'ies', 'ied', 'ed', 'es', 'ly', 'al', 's')

# How much of the room goes to what fits the question, and at most to what is pinned. The rest is for rules and for the newest.
SHARE, PINNED = 0.6, 0.5
# The newest of the older messages, which come before others.
NEWEST = 5
REPLACED = '(replaced by a later message)'
PERHAPS = '(perhaps replaced by a later message)'


@dataclass(frozen=True)
class Line:
    """One older message, already short and without secrets."""

    text: str
    # Marked by the person as always to be kept in mind.
    pinned: bool = False
    # An older answer of the assistant. It counts only when the person asks for it.
    answer: bool = False


def _stem(word: str) -> str:
    for end in _ENDINGS:
        if word.endswith(end) and len(word) - len(end) >= 3:
            return word[: -len(end)] + ('y' if end in ('ies', 'ied') else '')
    return word[:-1] if word.endswith('e') and len(word) > 3 else word


def words(text: str) -> frozenset[str]:
    """What a text is about: its words without endings and without those that say nothing."""
    return frozenset(_stem(w) for w in _WORD.findall(text.casefold()) if w not in _EMPTY and (len(w) > 1 or w.isdigit()))


def asks_for_answers(request: str) -> bool:
    return bool(_ASKS_ANSWER.search(request))


_ARRANGES = words(_DOES)


class _Sentence:
    def __init__(self, line: int, text: str):
        self.line, self.text, self.words = line, text, words(text)

    @cached_property
    def states(self) -> bool:
        if _POLITE.match(self.text) and not _WONDERS.search(self.text) and (_CORRECTS.search(self.text) or _AGREED.search(self.text)):
            return True
        return not self.text.endswith('?') and not _QUESTION.match(self.text)

    def ends_with(self, some: frozenset[str]) -> bool:
        """Whether nothing of the matter follows after these words. What is new usually comes last, and what it is said of before it."""
        order = [stem for w in _WORD.findall(self.text) for stem in words(w) if stem not in _ARRANGES]
        return bool(order) and order[-1] in some

    @cached_property
    def weight(self) -> float:
        """A question seldom holds what somebody looks for later, and a rule often does."""
        return 0.5 if not self.states else 1.3 if _RULE.search(self.text) or _CORRECTS.search(self.text) else 1


class _Later:
    """Finds what was said later about the same matter. The lines that are sent in any case come last."""

    def __init__(self, sentences: list[list[_Sentence]]):
        self._of = sentences
        self._with: dict[str, list[_Sentence]] = defaultdict(list)
        for of_line in sentences:
            for sentence in of_line:
                for word in sentence.words:
                    self._with[word].append(sentence)
        self._known: dict[int, tuple[int, str] | None] = {}
        # Two messages that only share a word of nearly every message have nothing in common.
        self._common = max(5, 0.15 * len(self._of))

    def after(self, n: int) -> tuple[int, str] | None:
        if n not in self._known:
            self._known[n] = self._find(n)
        return self._known[n]

    def _find(self, n: int) -> tuple[int, str] | None:
        """The newest line that says something else about the matter of line n, and the mark that n gets then."""
        found: dict[str, int] = {}
        for old in self._of[n]:
            if len(old.words) < 2 or not old.states:
                continue
            seen = set()
            for word in old.words:
                if len(self._with[word]) > self._common:
                    continue
                for new in self._with[word]:
                    if new.line > n and id(new) not in seen:
                        seen.add(id(new))
                        if (mark := _relation(old, new)) is not None:
                            found[mark] = max(new.line, found.get(mark, 0))
        return next(((found[mark], mark) for mark in (REPLACED, PERHAPS, '') if mark in found), None)


def _sentences(line: int, text: str) -> list[_Sentence]:
    return [_Sentence(line, s) for s in _SENTENCE.split(text)]


def _relation(old: _Sentence, new: _Sentence) -> str | None:
    """REPLACED, PERHAPS, nothing when both belong together, or None when they do not.

    Both are sent in their order, so a missing mark does little harm, and a rule that is wrongly called replaced does much.
    """
    both = old.words & new.words
    alike = 2 * len(both) / max(1, len(old.words) + len(new.words))
    if len(both) < 2 or alike < 0.4 or not new.states:
        return None
    if _ADDS.search(new.text):
        return ''
    before, after = old.words - both - _ARRANGES, new.words - both - _ARRANGES
    # “Move the button to the top”, said twice, corrects nothing.
    corrects = bool(_CORRECTS.search(new.text)) and not (old.words == new.words and _CORRECTS.search(old.text))
    if _other_matter(old, new, before, after):
        return PERHAPS if corrects and not _FORBIDS.search(old.text) else ''
    if corrects and ((not before and not after) or (len(before) == len(after) == 1 and old.ends_with(before) and new.ends_with(after))):
        return REPLACED
    # Who only repeats something, or adds to it, replaces nothing.
    if not corrects and (old.words <= new.words or new.words <= old.words):
        return '' if alike >= 0.5 else None
    news = _NOW.search(new.text) and (len(both) >= 3 or words(' '.join(_VALUE.findall(new.text))) - old.words)
    if corrects or news or alike > 0.55:
        return PERHAPS
    return '' if alike >= 0.5 else None


def _other_matter(old: _Sentence, new: _Sentence, before: frozenset[str], after: frozenset[str]) -> bool:
    """Whether both hold beside each other: they speak of two things, or one forbids something and the other something else."""
    if not before or not after:
        return False
    forbids = bool(_FORBIDS.search(old.text))
    # “Never delete files in A” stays true beside “only in B”, “never in B” and “from now on in B”.
    if forbids != bool(_FORBIDS.search(new.text)) or forbids:
        return True
    # “The report for Berlin goes to Anna” and “for Munich to Ben”: another value, but of another thing as well.
    if len(before) > 1 and len(after) > 1:
        return True
    # Two rules with “only” that differ in one thing, and it is what they speak of.
    return bool(_ONLY.search(old.text) and _ONLY.search(new.text)) and not (old.ends_with(before) and new.ends_with(after))


def _shown(line: Line, mark: str) -> str:
    return f'- {"You answered: " if line.answer else ""}{line.text}{" " if mark else ""}{mark}'


def pick(lines: list[Line], request: str, room: int, recent: Sequence[str] = ()) -> dict[int, str]:
    """The lines to send with their numbers, as they are sent and in the order in which they were said. Together they have at most room letters.

    recent is what the person said shortly before the request. It is sent in any case, and counts here for what it corrects. The request itself does not:
    it is a single order, and what it asks for once does not end a rule.

    First what is pinned and the first message, then what fits the question, then the newest few, then the others: rules, and what says something of its own
    before what repeats the talk of the whole chat. Together with a line goes what replaced it later.
    """
    if not lines:
        return {}
    said = [_sentences(n, line.text) for n, line in enumerate(lines)]
    # An answer corrects nobody and is not corrected.
    later = _Later([[] if line.answer else s for line, s in zip(lines, said, strict=True)] + [_sentences(len(lines) + n, t) for n, t in enumerate(recent)])
    often = Counter(w for of_line in said for w in frozenset().union(*(s.words for s in of_line)))
    worth = {w: math.log(1 + len(lines) / n) for w, n in often.items()}
    asked, near = words(request), words(' '.join(recent))
    kept: dict[int, str] = {}
    left = room

    def take(n: int, limit: float) -> None:
        nonlocal left
        limit = min(limit, left)
        if n in kept or len(_shown(lines[n], '')) >= limit:
            return
        group: dict[int, str] = {}
        while n < len(lines) and n not in kept:
            after = later.after(n)
            group[n] = _shown(lines[n], after[1] if after else '')
            if after is None:
                break
            n = after[0]
        size = sum(len(text) + 1 for text in group.values())
        if size <= limit:
            kept.update(group)
            left -= size

    # The newest first, in case that somebody pins more than there is room for.
    for n in reversed([n for n, line in enumerate(lines) if line.pinned]):
        take(n, left - room * (1 - PINNED))
    people = [n for n, line in enumerate(lines) if not line.answer]
    if people:
        take(people[0], left)

    def fits(n: int) -> float:
        return max(
            s.weight * (sum(worth[w] for w in s.words & asked) + 0.3 * sum(worth[w] for w in s.words & (near - asked))) / math.sqrt(4 + len(s.words))
            for s in said[n]
        )

    scores = {n: fits(n) for n in range(len(lines))}
    best = max(scores.values())
    end = left * (1 - SHARE)
    for n in sorted(scores, key=lambda n: (-scores[n], -n)):
        # A word that only happens to be in both is no reason.
        if scores[n] <= 0 or scores[n] < 0.25 * best:
            break
        take(n, left - end)

    def own(n: int) -> float:
        return max(s.weight * sum(sorted((worth[w] for w in s.words), reverse=True)[:3]) for s in said[n])

    for group in (reversed(people[-NEWEST:]), sorted(people, key=lambda n: (-own(n), -n))):
        for n in group:
            take(n, left)
    return dict(sorted(kept.items()))
