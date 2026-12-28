"""When a schedule is due: dates, intervals, calendar expressions and time zones."""

import re
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def timezone_for(name):
    if not name:
        return None
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError) as missing:
        raise ValueError('Unknown time zone. Use a city such as Europe/London or leave blank.') from missing


def clock(minute, zone):
    return datetime.fromtimestamp(minute * 60, zone)


def fields(expr):
    if not isinstance(expr, str) or len(expr) > 1024:
        raise ValueError('Invalid schedule expression.')
    items = expr.split()
    if len(items) != 5:
        raise ValueError('Use five schedule fields. Monday is 1 and Sunday is 0.')
    result = []
    for item, (lo, hi) in zip(items, [(0, 59), (0, 23), (1, 31), (1, 12), (0, 6)], strict=True):
        values = set()
        for part in item.split(','):
            if not re.fullmatch(r'(?:\*|[0-9]+(?:-[0-9]+)?)(?:/[0-9]+)?', part):
                raise ValueError('Invalid schedule field.')
            base, _, step = part.partition('/')
            if base == '*':
                left, right = lo, hi
            else:
                first, _, last = base.partition('-')
                left, right = int(first), int(last or first)
            if not lo <= left <= right <= hi or int(step or 1) < 1:
                raise ValueError('Invalid schedule range.')
            values.update(range(left, right + 1, int(step or 1)))
        result.append(values)
    # February 29 is possible in leap years. Reject dates that can never occur.
    days = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    if min(result[2]) > max(days[m - 1] for m in result[3]):
        raise ValueError('No selected month contains the requested day.')
    return result


def latest(cron, zone_name, cursor, now, days=370):
    """The latest planned minute after cursor and not after now, as seconds, or None. Looks a year back at most."""
    zone = timezone_for(zone_name)
    rule = fields(cron)
    minute, end = int(now // 60), max(int(cursor // 60), int(now // 60) - days * 1440)
    while minute > end:
        at = clock(minute, zone)
        if at.day not in rule[2] or at.month not in rule[3] or at.isoweekday() % 7 not in rule[4]:
            # Go on with the day before. An hour less than needed is harmless when the clocks change.
            minute -= max(1, at.hour * 60 + at.minute + 1 - 60)
            continue
        if _matches(rule, at):
            return minute * 60
        minute -= 1
    return None


def upcoming(cron, zone_name, now, days=370):
    """The next planned minute after now, as seconds, or None."""
    zone = timezone_for(zone_name)
    rule = fields(cron)
    minute, end = int(now // 60) + 1, int(now // 60) + days * 1440
    while minute < end:
        at = clock(minute, zone)
        if at.day not in rule[2] or at.month not in rule[3] or at.isoweekday() % 7 not in rule[4]:
            # Go on with the next day. An hour less than needed is harmless when the clocks change.
            minute += max(1, (23 - at.hour) * 60 + 60 - at.minute - 60)
            continue
        if _matches(rule, at):
            return minute * 60
        minute += 1
    return None


def _matches(rule, at):
    parts = (at.minute, at.hour, at.day, at.month, at.isoweekday() % 7)
    return not at.fold and all(v in options for v, options in zip(parts, rule, strict=True))


DAYS = ('Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday')


def in_words(cron):
    """The usual schedules as a person would say them. Others are shown as they are."""
    try:
        minutes, hours, days, months, week = fields(cron)
    except ValueError:
        return cron
    if every := re.fullmatch(r'\*/(\d+) \* \* \* (\*|1-5)', cron):
        return f'Every {every[1]} minutes' + (' on weekdays' if every[2] != '*' else '')
    if len(days) < 31 or len(months) < 12 or len(minutes) != 1:
        return f'On the schedule {cron}'
    minute = min(minutes)
    if len(hours) == 24:
        return f'Every hour at {minute} minutes past'
    if len(hours) != 1:
        return f'On the schedule {cron}'
    at = f'{min(hours):02}:{minute:02}'
    if len(week) == 7:
        return f'Every day at {at}'
    if week == {1, 2, 3, 4, 5}:
        return f'Every weekday at {at}'
    return f'Every {", ".join(DAYS[d] for d in sorted(week, key=lambda d: d or 7))} at {at}'
