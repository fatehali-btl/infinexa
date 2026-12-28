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
    return _SECRET.sub('[hidden]', _without_options(text))
