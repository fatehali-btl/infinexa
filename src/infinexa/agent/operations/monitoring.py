"""Steps that check a drive or a web service."""

import shutil
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from infinexa.agent.operations.base import Field, Step
from infinexa.kernel.network import NoRedirect


def disk_space(task, a, dry):
    gb = shutil.disk_usage(task.folder).free / 1e9
    task.log(f'{gb:.2f} GB free')
    task.data['free'] = round(gb, 2)
    if gb < a['minimumGB']:
        raise ValueError(f'Less than {a["minimumGB"]} GB is free on this drive.')


def http_check(task, a, dry):
    with urllib.request.build_opener(NoRedirect()).open(a['url'], timeout=min(15, max(0.2, task.deadline - time.monotonic()))) as response:
        task.log('HTTP ' + str(response.status))


def web_check(task, a, dry):
    """One request without a password. Redirects are not followed, because they could lead to another place than the approved one."""
    if dry:
        task.log(f'Would call {a["url"]} and expect an answer within {a["maxMs"]} ms')
        return
    limit = max(1.0, min(a['maxMs'] / 1000 + 10, task.deadline - time.monotonic()))
    began = time.perf_counter()
    try:
        with urllib.request.build_opener(NoRedirect()).open(a['url'], timeout=limit) as answer:
            answer.read(1_000_000)
            status = answer.status
    except urllib.error.HTTPError as error:
        status = error.code
        error.close()
    except OSError as error:
        why = getattr(error, 'reason', error)
        task.log(f'{a["url"]}: {why}')
        what = 'did not answer in time' if isinstance(why, TimeoutError) else 'could not be reached'
        raise ValueError(f'{a["name"] or a["url"]} {what}. Check the address, and whether the service runs.') from error
    ms = round((time.perf_counter() - began) * 1000)
    task.data.update(ms=ms, status=status)
    name = a['name'] or a['url']
    if status != a['status']:
        raise ValueError(f'{name} answered with status {status} after {ms} ms.')
    if ms > a['maxMs']:
        raise ValueError(f'{name} took {ms} ms, more than {a["maxMs"]} ms.')
    task.log(f'{name} answered in {ms} ms')


def check_url(a, folder, check_resources):
    u = urlsplit(a['url'])
    if u.scheme != 'https' or not u.hostname or u.username is not None or u.port == 0 or u.query or u.fragment or any(c.isspace() for c in a['url']):
        raise ValueError('Use HTTPS without credentials, query parameters or fragments.')


DISK_SPACE = Step(
    'Disk space',
    'drive',
    'Monitoring',
    'Check remaining space on a drive.',
    'Folder and minimum free space',
    'Read disk usage.',
    disk_space,
    fields=(Field('minimumGB', 'Minimum free space (GB)', 'size', 5, 'optional'),),
    summary=lambda a: f'At least {a["minimumGB"]} GB free',
    read_only=True,
)

HTTP_CHECK = Step(
    'HTTP check',
    'globe',
    'Monitoring',
    'Check a secure web service.',
    'Working folder and HTTPS URL',
    'Send an external HTTPS GET request.',
    http_check,
    fields=(Field('url', 'HTTPS address', 'url', 'https://'),),
    check=check_url,
    summary=lambda a: a['url'],
    sensitive=True,
    manual=True,
)
