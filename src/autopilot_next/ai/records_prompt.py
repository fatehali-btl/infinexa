"""What a model is told about apps that keep records, and how its answer is read. Its answer is data: checked like any file."""

import json
import re

from pydantic import ValidationError

from autopilot_next.domain import apps, formula
from autopilot_next.domain.apps import App, BadApp

FENCE = '```application'
BLOCK = re.compile(r'```application[^\n]*\n(.*?)(?:```|\Z)', re.DOTALL)

RULES = f"""When the user wants to KEEP information and work with it (people, requests, items, approvals, balances, reports),
answer with a block of this other kind instead of an automation. Say briefly what the app keeps and who does what.

{FENCE}
{{"name": "...", "description": "...", "icon": "people", "data": {{
 "roles": [{{"name": "staff", "label": "Staff"}}],
 "entities": [{{"name": "thing", "label": "Thing", "plural": "Things", "title": "name", "owner": "",
   "fields": [{{"name": "name", "label": "Name", "kind": "text", "required": true}}],
   "rules": [{{"check": "end >= start", "message": "The end is before the start."}}],
   "flow": {{"states": [{{"name": "new", "label": "New"}}, {{"name": "done", "label": "Done"}}],
            "moves": [{{"name": "finish", "label": "Finish", "start": ["new"], "end": "done", "roles": ["staff"], "not_own": false}}]}},
   "access": [{{"role": "staff", "may": ["view", "create", "edit", "delete"], "own": false}}]}}],
 "tallies": [], "reports": [], "figures": []}}}}
```

- names are lower case with underscores. A field may not be called id, status, created, updated, author or revision.
- field kinds: text, long_text, number, date, flag, choice (with "options"), link (with "to": entity name), person (a user who signs in).
  Also "required", "unique", "default", "low", "high", "help".
- "title" is the field that stands for a record in lists. "owner" is a person field, or a link to an entity whose owner is a person
  field; "own": true in "access" then limits a role to their own records.
- "formula" makes a calculated field. A formula reads fields and link.field, uses + - * /, comparisons, and, or, not, "x if test else y",
  "status in ('a', 'b')" and only these functions: {', '.join(formula.FUNCTIONS)}. workdays counts Monday to Friday.
- "tallies" are running balances: {{"name", "label", "source": entity, "by": [one or two link fields of it], "amount": formula,
  "start": formula of by.field, "direction": "subtract" or "add", "counts": formula, "period": "all", "year" or "month",
  "date": date field, "never_below_zero": true or false, "low": formula of the fields of the linked record, such as "minimum_level"}}.
  A balance with "low" shows each balance at or below its low level. For “how many are running low”, a figure has
  "balance": the name of that tally, and the same "entity" as the tally's source.
- "reports": {{"name", "label", "entity", "group": [1 or 2 of field, link.field, datefield:month, datefield:year], "measure": "count",
  "sum" or "average", "of": number field, "where": formula}}. "figures" are numbers on the first page with the same measure keys and "label".
- Screens, forms, tables, filters, export and permissions follow from this by themselves. Do not describe screens.
- To change an app that exists, send the whole block again with every entity and field that stays. When you rename a field or an
  entity, set "was" to its old name, so that nothing that was entered is lost. Give a new required field a "default".
- Never invent example records or people."""


def current(app: App) -> str:
    assert app.data  # noqa: S101
    body = {'name': app.name, 'description': app.description, 'icon': app.icon, 'data': app.data.model_dump(mode='json', exclude_defaults=True)}
    return 'The app as it is now. Answer with the whole changed block when the user wants a change:\n' + json.dumps(body, ensure_ascii=False)


def read(text: str, draft: App | None) -> tuple[App | None, str]:
    """The app in an answer, or what is wrong with it."""
    found = BLOCK.findall(text)
    if not found:
        return None, ''
    try:
        body = json.loads(found[-1])
        if not isinstance(body, dict) or not isinstance(body.get('data'), dict):
            raise ValueError('The block needs “name” and “data”.')
        # A model describes records. It does not choose steps that run on the computer in this kind of block.
        if extra := sorted(set(body) - {'name', 'description', 'icon', 'data'}):
            raise ValueError(f'The block may not contain {", ".join(extra)}.')
        given = {**body, 'name': str(body.get('name') or 'New app')[:80]}
        app = App.model_validate(draft.model_dump(mode='json') | given if draft else given)
        apps.check(app)
    except ValidationError as error:
        return None, '; '.join(f'{".".join(map(str, e["loc"]))}: {e["msg"]}' for e in error.errors()[:8])
    except (BadApp, ValueError) as error:
        return None, str(error)
    return app, ''
