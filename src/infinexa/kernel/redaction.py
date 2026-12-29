"""Find passwords and keys in text and take them out. The same rules guard storage, logs and AI requests."""

import re

_WORD = r'(?:token|secret|password|passwd|api[_-]?key|authorization|cookie|client[_-]?secret)'
# The words alone are ordinary text, as in "Password reset report". Hide what follows them only
# when it is assigned, passed as an option, or looks like a credential.
_SECRET = re.compile(
    r"""(?ix)(?:
      WORD ["'\\\s]* [:=]
    | [?&](?:sig|signature|key) ["\s:=]+
    | bearer ["\s:=]+
    | authorization \s+ (?:basic|digest|token) \b
    | WORD ["'\\\s,]+ (?=[^\s"']*\d) (?=[^\s"']*[a-z]) (?=[^\s"']{6})
    ) [^\n]+""".replace('WORD', _WORD)
)
# An option such as --api-key, found by looking once at every run of letters and dashes. As a part of the rule above
# it needed minutes for a line of 60,000 dashes, and nothing else runs in Python while a rule is at work.
_RUN = re.compile(r'[\w-]++')
_START = re.compile(r'(?<!\w)-')
_NAMED = re.compile('(?i)' + _WORD)
_VALUE = re.compile(r"""["'\\\s,:=]+[^\n]+""")
# How people say it in a sentence. After a password anything with a digit or in quotation marks counts, after a key or token only what has letters
# and digits. So “the password is required” stays, and “tokens are 8192” too: what is hidden here is lost for good.
_OPENS = r'(?:pass\s?words?|passwd|pwd|passcode|passphrase|passwort|kennwort|पासवर्ड)'
_WHOSE = r'(?:\s+(?:for|of|to|on|at|in)\s(?:[^\n.:;=]|\.(?=\S)){1,60}?)?'
_IS = r'(?:\s+(?:is|was|hai|ist|है|(?:has\s+been\s+|was\s+|is\s+)?(?:changed|set|reset)\s+to)\s*:?|\s*[:=])\s*(?:now\s+)?'
_VALUED = r'(?:["“‘`\'][^"”’`\'\n]{4,80}["”’`\']|(?=\S*\d)[^\s"“”`]{4,})'
_SAID = re.compile(
    rf'(?i)\b({_OPENS}{_WHOSE}{_IS}|(?:chang|set|reset|updat)\w*\s+(?:\w+\s+){{0,3}}{_OPENS}{_WHOSE}\s+to\s+){_VALUED}'
    rf'|\b((?:api\s?key|access\s?key|token|secret){_WHOSE}{_IS}["“‘`\']?)(?=\S*\d)(?=\S*[a-z])[^\s"“”`]{{6,}}'
)
# Further ways. Each takes what follows its first group, and only when it looks like a password.
_MIXED = r'(?=[^\s"\']*\d)(?=[^\s"\']*[a-z])[^\s"\']{6,}'
_ALSO = tuple(
    re.compile(rule, re.IGNORECASE)
    for rule in (
        rf'(\b(?:use|using|take)\s+){_MIXED}(?=\s+as\s+(?:the\s+|my\s+|a\s+|your\s+)?{_OPENS}\b)',
        r'(\bpasswords\s+are\s+)(?=\S*\d)\S{4,}[^\n]*',
        rf'(\b(?:login|credentials)\s*:?\s+[\w.@-]{{1,60}}\s*/\s*){_MIXED}',
        r'(\b(?:the|my)\s+pass\s+is\s+)(?=\S*\d)(?=\S*[a-z])(?=\S*[^\w\s.])\S{6,}',
        r'(\bcurl\b[^\n]{0,200}?\s(?:-u|--user)\s+[^\s:]{1,60}:)[^\s"\']+',
        r'(\b(?:my|the)\s+(?:atm|card|upi|bank)\s+pin(?:\s+is|\s*[:=])\s*)\d{4,8}\b',
        r'(\b[a-z][a-z0-9+.-]{1,20}://[^/\s:@]{1,80}:)[^/\s@]+(?=@)',
    )
)
_NAMED_SO = re.compile(r'(?i)\b(?:api\skey|access\skey|pass\sword|passcode|passphrase|passwort|kennwort)["\'\s]*[:=][^\n]+')
# A pin is also something on a wall, and six digits after “PIN code” are a place in India.
_PIN = re.compile(
    rf'(?i)((?:\b(?:my|mera|meri|the|your|new)\s+|(?:^|[.!?\n])[^\S\n]*)pin{_WHOSE}(?:\s+(?:is|was|hai|ist)\s*:?|\s*[:=])\s*)\d{{4,8}}\b(?![.:,]?\d)'
    rf'|(\bpin\s?(?:code|number){_WHOSE}(?:\s+(?:is|was|hai|ist))?\s*[:=]?\s*)(?:\d{{4,5}}|\d{{7,8}})\b(?![.:,]?\d)|(\b(?:my|mera|meri)\s+pin\s+)\d{{4,8}}\b(?![.:,]?\d)'
)
_LABELLED = re.compile(r'(?i)(?:bearer|' + _WORD + r')["\s:=]+[^\n]+')


def _without_options(text):
    parts, end = [], 0
    for run in _RUN.finditer(text):
        # A value that was hidden with an earlier option is not looked at again.
        if run.start() < end or '-' not in run[0]:
            continue
        start = _START.search(text, run.start(), run.end())
        if start and _NAMED.search(text, start.end(), run.end()) and (value := _VALUE.match(text, run.end())):
            parts += text[end : start.start()], '[hidden]'
            end = value.end()
    return ''.join([*parts, text[end:]])


def clean(text):
    text = re.sub(r'(?is)-----BEGIN [^-]*PRIVATE KEY-----.*?(?:-----END [^-]*PRIVATE KEY-----|\Z)', '[hidden]', str(text))
    text = re.sub(
        r'(?i)\b(?:sk-|gh[pousr]_|github_pat_|glpat-|xox[baprs]-|AIza)[\w.-]+|(?:https?|ssh|git|ftp)://[^/\s]+@|\bAKIA[A-Z0-9]{16}\b',
        '[hidden]',
        text,
    )
    for rule in (_SAID, _PIN):
        text = rule.sub(lambda m: f'{next(g for g in m.groups() if g is not None)}[hidden]', text)
    for rule in _ALSO:
        text = rule.sub(r'\1[hidden]', text)
    text = _NAMED_SO.sub('[hidden]', text)
    return _SECRET.sub('[hidden]', _without_options(text))
