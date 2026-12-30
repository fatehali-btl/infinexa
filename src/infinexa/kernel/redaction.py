"""Find passwords and keys in text and take them out. The same rules guard storage, logs and AI requests."""

import re

_WORD = r'(?:token|secret|password|passwd|api[_-]?key|authorization|cookie|client[_-]?secret)'
# A short addition to a label, as in “Password (admin):”, never the mark of what was hidden before. No spaces before it here: a rule that has just taken them
# all would try every one again.
_QUAL = r'(?:[(\[（【](?!hidden\])[^()\[\]（）【】\n]{0,40}[)\]）】])'
# The words alone are ordinary text, as in "Password reset report". Hide what follows them only
# when it is assigned, passed as an option, or looks like a credential.
_SECRET = re.compile(
    r"""(?ix)(?:
      WORD ["'\\\s]* (?:value\b["'\\\s]*)? (?:QUAL["'\\\s]*)? [:=]
    | [?&](?:sig|signature|key) ["\s:=]+
    | bearer ["\s:=]+
    | authorization \s+ (?:basic|digest|token) \b
    | WORD ["'\\\s,]+ (?=[^\s"']*\d) (?=[^\s"']*[a-z]) (?=[^\s"']{6})
    ) [^\n]+""".replace('WORD', _WORD).replace('QUAL', _QUAL)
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
_IS = rf'(?:\s*{_QUAL})?' + r'(?:\s+(?:is|was|hai|ist|है|(?:has\s+been\s+|was\s+|is\s+)?(?:changed|set|reset)\s+to)\s*:?|\s*[:=])\s*(?:now\s+)?'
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
# A label in any sentence, such as “パスワードはWinter77です” or “टोकन 9f8a7b”. These words name a secret; they say nothing
# about what a person may write, and another is added here. Only ASCII is taken, as passwords and keys are written.
# Products, versions and dates are written so too, so without a colon the value has to end what is said.
_KEYS = (
    r'(?:(?:api|access|secret)[\s_-]?key|client[\s_-]?secret|secret|token|(?:api|एपीआई|એપીઆઈ)\s?(?:कुंजी|કી|ચાવી|की(?=\s*(?:[:=：]|है)))'
    r'|गुप्त\s?कुंजी|ગુપ્ત\s?(?:કી|ચાવી)|सीक्रेट|સીક્રેટ|टोकन|ટોકન|(?:API|アクセス)\s?キー|シークレット(?:キー)?|トークン|秘密鍵)'
)
_SECRETS = _OPENS[:-1] + '|पासकोड|પાસવર્ડ|પાસકોડ|パスワード|パスコード|パスフレーズ)'
_H = r'[^\S\n]'
_CHAR = r'[!#-&(-_a-~]'
_INSIDE = r'[ !#-&(-_a-~]'
_SIGN = r'[0-9!@#$%^&*~|?]'
# Looked for only near the start, so that a long run of labels takes no long time.
_HAS = f'(?={_CHAR}{{{{0,80}}}}{{}})'.format
_MIXED_VALUE = _HAS(r'\d') + _HAS('[A-Za-z]')
_STRONG = rf'(?={_CHAR}{{6}})(?![A-Za-z0-9_.+-]{{1,64}}@[A-Za-z0-9-]+\.|https?:){_MIXED_VALUE}{_HAS("[!@#$%^&*~|?]")}{_CHAR}{{6,}}+'
_END = (
    r'(?=[^\S\n]*(?:$|[\r\n.,;!?।。、，！？()（）\]」』】"\'”’]|है|था|थी|hai\b|tha\b|છે|હતો|હતું'
    r'|です|でした|だ(?!け)|ね|よ(?!り)|になります|[にを]?(?:設定|変更|して)|でログイン|रख(?!ने)|से[^\S\n]?लॉगिन|રાખ))'
)
_OPEN, _CLOSE = r'["\'`“‘「『]', r'["\'`”’」』]'
_QUOTED = rf'{_OPEN}(?={_INSIDE}{{0,80}}?{_SIGN}){_INSIDE}{{4,80}}{_CLOSE}|{_OPEN}{_INSIDE}{{4,80}}{_CLOSE}{_END}'
# One run of letters and digits this long, or changing from one to the other this often, is a key. A link, a path, an
# address or the name of a model has other marks in it.
_RANDOM = (
    r'(?=[A-Za-z0-9]{16}|(?=[A-Za-z0-9]{10})[A-Za-z]{0,20}(?:\d{1,20}[A-Za-z]{1,20}){2}\d)'
    r'(?=[A-Za-z]{0,80}\d)(?=\d{0,80}[A-Za-z])[A-Za-z0-9]{10,512}+(?![A-Za-z0-9_\-./\\:@+=])'
)
# Keys with marks in them: a UUID, a long stretch with small and capital letters and digits (JWT, Base64), or a long
# one behind a prefix such as “sk_live_”. Names of models and files are made of short words.
_MARKED = (
    r'(?![A-Za-z][A-Za-z0-9+.-]{0,20}:|[/~.]|[A-Za-z0-9_.+-]{1,64}@[A-Za-z0-9-]+\.)(?=[A-Za-z0-9_\-+=/.]{16})'
    r'(?:(?=(?i:[0-9a-f]{8}-[0-9a-f]{4}-))'
    r'|(?-i:(?=[A-Za-z0-9_\-+=/.]{0,80}?(?=[A-Za-z0-9]{10})'
    r'(?=[A-Za-z0-9]{0,30}?[a-z])(?=[A-Za-z0-9]{0,30}?[A-Z])(?=[A-Za-z0-9]{0,30}?\d)))'
    r'|(?=(?:[A-Za-z]{1,8}_){1,3}(?=[A-Za-z0-9]{16})(?=[A-Za-z]{0,80}\d)(?=\d{0,80}[A-Za-z])))'
    r'[A-Za-z0-9_\-+=/.]{16,2048}+'
)
_QUOTED_KEY = rf'{_OPEN}{_MIXED_VALUE}{_CHAR}{{6,80}}{_CLOSE}'
_COLON = rf'{_H}*(?:(?:は|が|है|છે|hai){_H}*)?[:=：＝]{_H}*(?!https?:)'
_LINK = rf'(?:(?:{_H}+|(?<![A-Za-z]))(?:is|was|hai|ist)(?![A-Za-z])|{_H}*(?:は|が|है|છે)){_H}*(?:[、,]{_H}*)?'
_NEXT = rf'(?:{_H}+(?:[-–—→]{_H}+)?|(?<![A-Za-z]){_H}*(?:を{_H}*)?)'
# Other words in between, such as “यह है” or “はこれです：”. Only what is surely a password is taken after them.
_FILL = rf'(?:[^\x00-\x7f。]|{_H}){{0,16}}?(?:[:：]{_H}*)?'


def _labelled(names, between, value):
    label = rf'(?<![A-Za-z])(?:{names})(?!(?<=[A-Za-z])[A-Za-z])(?:{_H}+value(?![A-Za-z]))?["\'`」』】*]{{0,4}}(?:{_H}*{_QUAL})?'
    return re.compile(rf'(?i)({label}{between})(?:{value})')


_FOREIGN = (
    _labelled(_SECRETS, _COLON, rf'{_QUOTED}|{_HAS(_SIGN)}{_CHAR}{{4,}}+|{_CHAR}{{4,512}}+{_END}|{_CHAR}{{4,512}}+(?={_H}+\d+{_H}+[A-Za-z])'),
    _labelled(_SECRETS, _LINK, rf'{_QUOTED}|{_HAS(chr(92) + "d")}{_CHAR}{{4,512}}+{_END}'),
    _labelled(_SECRETS, _NEXT, rf'{_QUOTED}|{_MIXED_VALUE}{_CHAR}{{6,512}}+{_END}|\d{{6,512}}+{_END}'),
    _labelled(_KEYS, _COLON, rf'{_QUOTED_KEY}|{_MIXED_VALUE}{_CHAR}{{6,}}+'),
    _labelled(_KEYS, rf'(?:{_LINK}|{_NEXT})', rf'{_QUOTED_KEY}|{_MIXED_VALUE}{_CHAR}{{6,512}}+{_END}|{_RANDOM}|{_MARKED}'),
    _labelled(f'{_SECRETS}|{_KEYS}', _FILL, _STRONG),
    # Alone on the line below its label.
    _labelled(
        f'{_SECRETS}|{_KEYS}',
        rf'(?:{_H}*(?:[:：=]|は|છે)|(?<=】)){_H}*\r?\n{_H}*',
        rf'(?![A-Za-z0-9_.+-]{{1,64}}@[A-Za-z0-9-]+\.|https?:){_MIXED_VALUE}{_CHAR}{{6,512}}+(?={_H}*(?:$|[\r\n]|です))',
    ),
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
    text = _SECRET.sub('[hidden]', _without_options(text))
    # Last, so that what the rules above take with the rest of its line is not left half there.
    for rule in _FOREIGN:
        text = rule.sub(r'\1[hidden]', text)
    return text
