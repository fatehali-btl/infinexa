"""Definitions of data apps as a model would write them. They are test data: no product code knows any of these names."""

import copy
import datetime as dt

YEAR = dt.date.today().year


def day(month: int, number: int, year: int = YEAR) -> str:
    return dt.date(year, month, number).isoformat()


def monday(month: int, year: int = YEAR) -> dt.date:
    first = dt.date(year, month, 1)
    return first + dt.timedelta(days=(7 - first.weekday()) % 7)


def app(name: str, data: dict, **more) -> dict:
    return {'name': name, 'description': name, 'icon': 'people', 'data': data, **more}


def field(name: str, label: str, kind: str = 'text', **more) -> dict:
    return {'name': name, 'label': label, 'kind': kind, **more}


def entity(name: str, label: str, plural: str, title: str, fields: list, **more) -> dict:
    return {'name': name, 'label': label, 'plural': plural, 'title': title, 'fields': fields, **more}


BOTH = [{'role': 'employee'}, {'role': 'manager'}]


def leave() -> dict:
    request = entity(
        'request', 'Leave request', 'Leave requests', 'summary',
        [
            field('employee', 'Employee', 'link', to='employee', required=True),
            field('type', 'Leave type', 'link', to='leave_type', required=True),
            field('start', 'First day', 'date', required=True),
            field('end', 'Last day', 'date', required=True),
            field('reason', 'Reason', 'long_text'),
            field('days', 'Days', 'number', formula='workdays(start, end)'),
            field('summary', 'Request', formula="employee.name + ', ' + start"),
        ],
        owner='employee',
        rules=[{'check': 'end >= start', 'message': 'The last day is before the first.'}, {'check': 'days > 0', 'message': 'These dates have no working day.'}],
        flow={
            'states': [{'name': 'pending', 'label': 'Waiting'}, {'name': 'approved', 'label': 'Approved'}, {'name': 'rejected', 'label': 'Rejected'}],
            'moves': [
                {'name': 'approve', 'label': 'Approve', 'start': ['pending'], 'end': 'approved', 'roles': ['manager'], 'not_own': True},
                {'name': 'reject', 'label': 'Reject', 'start': ['pending'], 'end': 'rejected', 'roles': ['manager'], 'not_own': True},
            ],
        },
        access=[{'role': 'employee', 'may': ['view', 'create', 'edit', 'delete'], 'own': True}, {'role': 'manager'}],
    )  # fmt: skip
    return app('Leave management', {
        'roles': [{'name': 'employee', 'label': 'Employee'}, {'name': 'manager', 'label': 'Manager'}],
        'entities': [
            entity('department', 'Department', 'Departments', 'name', [field('name', 'Name', required=True, unique=True)], access=BOTH),
            entity('employee', 'Employee', 'Employees', 'name', [
                field('name', 'Name', required=True), field('department', 'Department', 'link', to='department'), field('user', 'Sign-in', 'person'),
            ], owner='user', access=[{'role': 'employee', 'own': True}, {'role': 'manager'}]),
            entity('leave_type', 'Leave type', 'Leave types', 'name', [
                field('name', 'Name', required=True, unique=True), field('per_year', 'Days each year', 'number', required=True, low=0),
            ], access=BOTH),
            request,
        ],
        'tallies': [{'name': 'left', 'label': 'Leave balance', 'source': 'request', 'by': ['employee', 'type'], 'amount': 'days', 'start': 'type.per_year',
                     'counts': "status == 'approved'", 'period': 'year', 'date': 'start', 'never_below_zero': True}],
        'reports': [{'name': 'monthly', 'label': 'Days of leave by month', 'entity': 'request', 'group': ['start:month'], 'measure': 'sum', 'of': 'days',
                     'where': "status == 'approved'"}],
        'figures': [{'label': 'Waiting for a decision', 'entity': 'request', 'where': "status == 'pending'"}],
    })  # fmt: skip


def with_half_days(first: dict) -> dict:
    """What “Add half-day leave support and department-wise reports” changes."""
    second = copy.deepcopy(first)
    request = second['data']['entities'][3]
    request['fields'].insert(4, field('half_day', 'Half day', 'flag', default=False))
    next(f for f in request['fields'] if f['name'] == 'days')['formula'] = '0.5 if half_day else workdays(start, end)'
    request['rules'].append({'check': 'not half_day or start == end', 'message': 'A half day starts and ends on the same day.'})
    second['data']['reports'].append({'name': 'departments', 'label': 'Days of leave by department', 'entity': 'request',
                                      'group': ['employee.department'], 'measure': 'sum', 'of': 'days', 'where': "status == 'approved'"})  # fmt: skip
    return second


def expenses() -> dict:
    return app('Expenses', {
        'roles': [{'name': 'claimant', 'label': 'Claimant'}, {'name': 'approver', 'label': 'Approver'}],
        'entities': [
            entity('category', 'Category', 'Categories', 'name',
                [field('name', 'Name', required=True, unique=True), field('budget', 'Monthly budget', 'number')],
                   access=[{'role': 'claimant'}, {'role': 'approver'}]),
            entity('claim', 'Expense', 'Expenses', 'title', [
                field('title', 'What', required=True), field('category', 'Category', 'link', to='category', required=True),
                field('amount', 'Amount', 'number', required=True, low=0.01), field('spent', 'Spent on', 'date', required=True),
                field('who', 'Who', 'person'),
            ], owner='who', flow={
                'states': [{'name': 'submitted', 'label': 'Submitted'}, {'name': 'approved', 'label': 'Approved'}, {'name': 'paid', 'label': 'Paid back'}],
                'moves': [{'name': 'approve', 'label': 'Approve', 'start': ['submitted'], 'end': 'approved', 'roles': ['approver'], 'not_own': True},
                          {'name': 'pay', 'label': 'Mark as paid back', 'start': ['approved'], 'end': 'paid', 'roles': ['approver']}],
            }, access=[{'role': 'claimant', 'may': ['view', 'create', 'edit'], 'own': True}, {'role': 'approver'}]),
        ],
        'tallies': [{'name': 'budget', 'label': 'Budget left this month', 'source': 'claim', 'by': ['category'], 'amount': 'amount',
                     'start': 'category.budget', 'counts': "status in ('approved', 'paid')", 'period': 'month', 'date': 'spent'}],
        'reports': [{'name': 'categories', 'label': 'Spending by category', 'entity': 'claim', 'group': ['category'], 'measure': 'sum', 'of': 'amount'}],
    })  # fmt: skip


def inventory() -> dict:
    return app('Stock', {
        'entities': [
            entity('item', 'Item', 'Items', 'name',
                [field('name', 'Name', required=True, unique=True), field('opening', 'Opening stock', 'number', default=0, low=0),
                 field('minimum_level', 'Warn below', 'number', default=0, low=0)]),
            entity('movement', 'Movement', 'Movements', 'note', [
                field('item', 'Item', 'link', to='item', required=True), field('direction', 'In or out', 'choice', options=['In', 'Out'], required=True),
                field('quantity', 'Quantity', 'number', required=True, low=0.01), field('on', 'Date', 'date', required=True), field('note', 'Note'),
                field('change', 'Change', 'number', formula="quantity if direction == 'In' else -quantity"),
            ]),
        ],
        'tallies': [{'name': 'stock', 'label': 'Stock on hand', 'source': 'movement', 'by': ['item'], 'amount': 'change', 'start': 'item.opening',
                     'direction': 'add', 'never_below_zero': True, 'low': 'minimum_level'}],
        'reports': [{'name': 'moved', 'label': 'Movements by item', 'entity': 'movement', 'group': ['item', 'direction'], 'measure': 'sum', 'of': 'quantity'}],
        'figures': [{'label': 'Items running low', 'entity': 'movement', 'balance': 'stock'}],
    })  # fmt: skip


def monitoring() -> dict:
    """Checks addresses on the computer and keeps every answer."""
    return app(
        'API monitoring',
        {
            'entities': [entity('check', 'Check', 'Checks', 'address', [
                field('address', 'Address'), field('ms', 'Response time (ms)', 'number'), field('code', 'Status code', 'number'), field('result', 'Result'),
                field('slow', 'Slow', 'flag', formula='ms > 1000'),
            ])],
            'reports': [{'name': 'speed', 'label': 'Average response by address', 'entity': 'check', 'group': ['address'], 'measure': 'average', 'of': 'ms'}],
            'feeds': [{'step': 'check', 'entity': 'check', 'values': {'address': 'param.url', 'ms': 'output.ms', 'code': 'output.status', 'result': 'status'}}],
        },
        inputs=[{'name': 'addresses', 'label': 'Addresses', 'kind': 'table', 'columns': [{'name': 'url', 'label': 'Address', 'kind': 'url'}]}],
        steps=[{'id': 'check', 'capability': 'web.check', 'each': 'addresses', 'params': {'url': {'row': 'url'}}}],
        view=[{'title': 'Run', 'blocks': [{'component': 'form', 'inputs': ['addresses']}, {'component': 'results'}]}],
    )  # fmt: skip
