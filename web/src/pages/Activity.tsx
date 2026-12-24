import { Button, Card, Input, MessageBar, MessageBarBody, Tab, TabList } from '@fluentui/react-components';
import { ArrowLeftRegular, SearchRegular, StopRegular } from '@fluentui/react-icons';
import { useEffect, useState } from 'react';
import { post } from '../api';
import { ago, Empty, lasted, Loading, Page, Soft, StateMark } from '../parts';
import { useData, useStudio } from '../studio';
import type { Definition, Run, RunCard } from '../types';
import { AppView } from '../view/AppView';

/** A run looks the same for every app, so it is drawn by the same blocks that apps use. */
const REPORT: Definition = {
  format: 'autopilot-app/1', name: '', description: '', icon: 'list', inputs: [], trigger: { kind: 'manual', schedule: '', folder: '', pattern: '' }, steps: [], on_failure: 'stop', parallel: 1, extensions: {},
  view: [{ title: 'Report', blocks: [{ component: 'summary', title: '', show_if: null }, { component: 'results', title: 'Steps', order: 'failed_first', filter: true, values: ['status', 'ms', 'free'], show_if: null }, { component: 'files', title: 'Files', show_if: null }] }],
};
function One({ id }: { id: string }) {
  const { go, act, may } = useStudio();
  const { data: run, problem, again } = useData<Run>(`runs/${id}`);
  const unseen = !!run && run.finished !== null && !run.seen;
  useEffect(() => { if (unseen) void post(`runs/${id}/seen`).catch(() => undefined); }, [unseen, id]);
  if (problem) return <Page title="Run"><MessageBar intent="error"><MessageBarBody>{problem}</MessageBarBody></MessageBar></Page>;
  if (!run) return <Loading />;
  return (
    <Page title={run.name} text={`${run.reason}, ${ago(run.started)}`} actions={<>
      <Button appearance="subtle" icon={<ArrowLeftRegular />} aria-label="Back to Activity" onClick={() => go('/activity')} /><Button onClick={() => go(`/apps/${run.app}?run=${run.id}`)}>Open app</Button>
      {run.group === 'busy' && may('run') && <Button icon={<StopRegular />} onClick={() => void act(() => post(`runs/${id}/cancel`), 'It stops after the current step.').then(again)}>Stop</Button>}
      {run.retry && may('run') && <Button appearance="primary" onClick={() => void act(async () => { const made = await post<{ run: string }>(`apps/${run.app}/run?retry=${id}`); go(`/activity/${made.run}`); })}>Try again what did not work</Button>}
    </>}>
      <StateMark group={run.group} text={run.state} />
      {run.explanation && <MessageBar intent="error" layout="multiline"><MessageBarBody><span style={{ whiteSpace: 'pre-wrap' }}>{run.explanation}</span></MessageBarBody></MessageBar>}
      <AppView definition={REPORT} values={{}} onValues={() => undefined} app="" run={run} runs={[]} gaps={[]} onOpenRun={() => undefined} tab="Report" onTab={() => undefined} />
    </Page>
  );
}
function All() {
  const { go, query } = useStudio();
  const [only, setOnly] = useState(query.get('only') ?? 'all');
  const [find, setFind] = useState('');
  const { data } = useData<RunCard[]>(`runs${only === 'problems' ? '?problems=true' : ''}`);
  const shown = data?.filter((r) => `${r.name} ${r.state} ${r.reason}`.toLowerCase().includes(find.toLowerCase()));
  return (
    <Page title="Activity" text="Every run with its result, newest first.">
      <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}><Input value={find} onChange={(_, d) => setFind(d.value)} contentBefore={<SearchRegular />} placeholder="Search runs" aria-label="Search runs" />
        <TabList size="small" selectedValue={only} onTabSelect={(_, d) => setOnly(String(d.value))}><Tab value="all">All</Tab><Tab value="problems">Problems</Tab></TabList></div>
      {!shown ? <Loading /> : shown.length === 0 ? <Empty text={only === 'problems' ? 'No run needs your attention.' : 'Nothing has run yet.'} /> : <Card>{shown.map((r) => (
        <div key={r.id} style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
          <Button appearance="transparent" style={{ flex: '1 1 220px', justifyContent: 'flex-start', textAlign: 'left', fontWeight: r.seen || r.group !== 'bad' ? 400 : 600 }} onClick={() => go(`/activity/${r.id}`)}>{r.name}</Button>
          <StateMark group={r.group} text={r.state} /><Soft>{r.reason}</Soft><Soft>{ago(r.started)}, {lasted(r.seconds)}</Soft>
        </div>
      ))}</Card>}
    </Page>
  );
}
export default function Activity({ id }: { id: string }) { return id ? <One key={id} id={id} /> : <All />; }
