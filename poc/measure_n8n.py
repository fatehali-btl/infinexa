"""Measure n8n as the engine: start, memory, creation and execution latency, recovery. Writes poc/n8n_measurements.json.

python poc/measure_n8n.py        about a minute, with an n8n of its own on a free port
"""

import json
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / p) for p in ('src', 'scripts', 'tests')]
from autopilot_next.agent.process import Agent
from autopilot_next.domain.workflow import Step, Workflow
from autopilot_next.engine.n8n.adapter import KEY
from autopilot_next.kernel.vault import MemoryVault
from dev_n8n import DevN8n, free_ports
from helpers import approved, wait_for

COUNT = 20


def memory(pid: int) -> dict[str, float]:
    """Megabytes of a process and its descendants."""
    script = (
        f'$all=Get-CimInstance Win32_Process;$want=@({pid});do{{$n=$want.Count;$want=@($want+($all|?{{$want -contains $_.ParentProcessId}}|'
        '%{$_.ProcessId})|Select -Unique)}until($want.Count -eq $n);$p=$all|?{$want -contains $_.ProcessId};'
        '"$(($p|Measure WorkingSetSize -Sum).Sum) $(($p|Measure PrivatePageCount -Sum).Sum) $(@($p).Count)"'
    )
    out = subprocess.run(['powershell', '-NoProfile', '-Command', script], capture_output=True, text=True, check=True).stdout.split()
    return {'working_set_mb': round(int(out[0]) / 2**20), 'private_mb': round(int(out[1]) / 2**20), 'processes': int(out[2])}


def spread(values: list[float]) -> dict[str, float]:
    ordered = sorted(v * 1000 for v in values)
    return {
        'runs': len(ordered),
        'median_ms': round(statistics.median(ordered)),
        'p90_ms': round(ordered[int(0.9 * len(ordered)) - 1]),
        'max_ms': round(ordered[-1]),
    }


def timed(action) -> float:
    began = time.monotonic()
    action()
    return time.monotonic() - began


def main() -> None:
    folder = Path(tempfile.mkdtemp(prefix='measure-', dir=ROOT / '.work'))
    n8n = DevN8n(folder / 'n8n', free_ports(16790))
    result: dict = {'n8n': '2.49.9', 'first_start_s': round(n8n.start(), 1)}
    vault = MemoryVault()
    vault.set(KEY, n8n.key())
    agent = Agent(folder / 'home', vault)
    agent.executor.settings.set('n8n_address', n8n.address)
    thread = threading.Thread(target=agent.run)
    thread.start()
    try:
        time.sleep(10)
        result['idle_after_10_s'] = memory(n8n.process.pid)
        target = folder / 'target'
        target.mkdir()
        flow = Workflow(name='Measure', steps=(Step(id='find', capability='files.find', params={'folder': str(target)}),))
        saved = approved(agent.executor, flow.model_copy(update={'owner': 'n8n'}))
        create = []
        for n in range(COUNT):
            other = approved(agent.executor, flow.model_copy(update={'owner': 'n8n', 'name': f'M{n}'}))
            create.append(timed(lambda o=other: agent.n8n.publish(o)))
        result['create_and_publish'] = spread(create)
        agent.n8n.publish(saved)
        through, peak = [], None

        def whole(engine, item, key):
            run = engine.start(item, 'measure', key, [])
            wait_for(lambda: agent.executor.runs.steps(run)[0].finished, 30)
            finished_step.append(time.monotonic())
            wait_for(lambda: agent.executor.runs.get(run).finished, 30)

        finished_step: list[float] = []
        for n in range(COUNT):
            began = time.monotonic()
            whole(agent.n8n, saved, f'n{n}')
            through.append(finished_step[-1] - began)
        peak = memory(n8n.process.pid)
        result['start_until_step_done_n8n'] = spread(through)
        local = approved(agent.executor, flow.model_copy(update={'name': 'Local'}))
        direct = []
        for n in range(COUNT):
            began = time.monotonic()
            whole(agent.local, local, f'l{n}')
            direct.append(finished_step[-1] - began)
        result['start_until_step_done_local'] = spread(direct)
        result['after_executions'] = peak
        result['stop_s'] = round(timed(n8n.stop), 1)
        result['restart_until_ready_s'] = round(n8n.start(), 1)
        began = time.monotonic()
        agent.n8n.forget()
        whole(agent.n8n, saved, 'after')
        result['first_execution_after_restart_ms'] = round((finished_step[-1] - began) * 1000)
    finally:
        agent.ending.set()
        thread.join(20)
        n8n.stop()
    (ROOT / 'poc' / 'n8n_measurements.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
