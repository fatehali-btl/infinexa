import { Button, Card, makeStyles, MessageBar, MessageBarActions, MessageBarBody, Tab, Table, TableBody, TableCell, TableHeader, TableHeaderCell, TableRow, TabList, tokens } from '@fluentui/react-components';
import { SparkleRegular, StopRegular } from '@fluentui/react-icons';
import { useEffect, useState } from 'react';
import { post } from '../api';
import { ago, Empty, lasted, Loading, Soft, StateMark } from '../parts';
import { Find, Page, Sidebar, SideItem, Split } from '../layout';
import { PHONE, useMedia } from '../media';
import { useData, useStudio } from '../studio';
import type { Definition, Run, RunCard } from '../types';
import { AppView, OtherRun } from '../view/AppView';
import { asks, Recover } from '../view/Recover';

/** A run looks the same for every app, so it is drawn by the same blocks that apps use. */
const REPORT: Definition = {
  format: 'infinexa-app/1', name: '', description: '', icon: 'list', inputs: [], trigger: { kind: 'manual', schedule: '', folder: '', pattern: '' }, steps: [], on_failure: 'stop', parallel: 1, extensions: {},
  view: [{ title: 'Report', blocks: [{ component: 'summary', title: '', show_if: null }, { component: 'results', title: 'Steps', order: 'failed_first', filter: true, values: ['status', 'ms', 'free'], show_if: null }, { component: 'files', title: 'Files', show_if: null }] }],
};
const useStyles = makeStyles({
  row: { cursor: 'pointer' },
  name: { justifyContent: 'flex-start', textAlign: 'left', padding: 0, minWidth: 0 },
  line: { display: 'flex', justifyContent: 'space-between', gap: '8px', fontWeight: tokens.fontWeightRegular },
});
function useRuns() {
  const { query } = useStudio();
  const [only, setOnly] = useState(query.get('only') ?? 'all');
  const [find, setFind] = useState('');
  const { data } = useData<RunCard[]>(`runs${only === 'problems' ? '?problems=true' : ''}`);
  const tools = <><Find main value={find} onFind={setFind} label="Search runs" />
    <TabList size="small" selectedValue={only} onTabSelect={(_, d) => setOnly(String(d.value))}><Tab value="all">All</Tab><Tab value="problems">Problems</Tab></TabList></>;
  return { only, tools, shown: data?.filter((r) => `${r.name} ${r.state} ${r.reason}`.toLowerCase().includes(find.toLowerCase())) };
}
function RunItem({ r, on }: { r: RunCard; on?: boolean }) {
  const s = useStyles();
  const { go } = useStudio();
  return <SideItem text={r.name} on={on} title={r.reason} more={<span className={s.line}><StateMark group={r.group} text={r.state} /><Soft>{ago(r.started)}</Soft></span>} onClick={() => go(`/activity/${r.id}`)} />;
}
/** One run, with the others beside it where there is room. */
function One({ id }: { id: string }) {
  const { go, act, may } = useStudio();
  const { shown, tools } = useRuns();
  const narrow = useMedia('(max-width: 1100px)');
  const { data: run, problem, again } = useData<Run>(`runs/${id}`);
  const [recover, setRecover] = useState(false);
  const unseen = !!run && run.finished !== null && !run.seen;
  useEffect(() => { if (unseen) void post(`runs/${id}/seen`).catch(() => undefined); }, [unseen, id]);
  const inside = run?.steps.some((x) => x.state === 'Unknown' && x.other?.state === 'Unknown');
  const back = { label: 'Back to Activity', go: () => go('/activity') };
  const side = narrow ? null : (
    <Sidebar title="Activity" label="Runs" tools={tools}>
      {shown?.map((r) => <RunItem key={r.id} r={r} on={r.id === id} />)}
    </Sidebar>
  );
  return (
    <Split side={side}>
      {problem ? <Page title="Run" back={back}><MessageBar intent="error"><MessageBarBody>{problem}</MessageBarBody></MessageBar></Page> : !run ? <Loading /> : (
        <Page title={run.name} text={`${run.reason}, ${ago(run.started)}`} back={back} actions={<>
          <Button onClick={() => go(`/apps/${run.app}?run=${run.id}`)}>Open app</Button>
          {run.group === 'busy' && may('run') && <Button icon={<StopRegular />} onClick={() => void act(() => post(`runs/${id}/cancel`), 'It stops after the current step.').then(again)}>Stop</Button>}
          {run.correct && may('edit') && <Button icon={<SparkleRegular />} onClick={() => void act(async () => { go(`/chat/${(await post<{ id: string }>(`runs/${id}/correct`)).id}`); })}>Propose a correction</Button>}
          {asks(run) && (run.changed || !run.retry) && may('run') && <Button appearance="primary" onClick={() => setRecover(true)}>Go on with this run</Button>}
          {run.retry && !run.changed && may('run') && <Button appearance="primary" onClick={() => void act(async () => { const made = await post<{ run: string }>(`apps/${run.app}/run?retry=${id}`); go(`/activity/${made.run}`); })}>Try again what did not work</Button>}
        </>}>
          {recover && <Recover run={run.id} onClose={() => setRecover(false)} onStarted={(made) => { setRecover(false); go(`/activity/${made}`); }} />}
          <StateMark group={run.group} text={run.state} />
          {/* With an app inside, the message below says the same and opens its run. */}
          {run.explanation && !(may('run') && inside) && <MessageBar intent="error" layout="multiline"><MessageBarBody><span style={{ whiteSpace: 'pre-wrap' }}>{run.explanation}</span></MessageBarBody></MessageBar>}
          {may('run') && run.finished !== null && run.steps.filter((x) => x.state === 'Unknown').flatMap((x) => { const rows = x.rows?.filter((r) => r.state === 'Unknown') ?? []; return rows.length ? rows.map((r) => ({ ...x, id: `${x.id}.${r.n}`, title: `${x.title}: ${r.title}`, path: `${x.id}/settle?row=${r.n}` })) : [{ ...x, path: `${x.id}/settle` }]; }).map((x) => <MessageBar key={x.id} intent="warning" layout="multiline"><MessageBarBody>{x.other?.state === 'Unknown' ? run.explanation : `Did “${x.title}” take effect? Look at the folder, repository or service first. A step that took effect is not repeated.`}</MessageBarBody>
            <MessageBarActions>{x.other?.state === 'Unknown' ? <OtherRun step={x} /> : [true, false].map((on) => <Button key={String(on)} size="small" onClick={() => void act(() => post(`runs/${id}/steps/${x.path}`, { on }), 'Noted in the history.').then(again)}>{on ? 'Yes, it did' : 'No, it did not'}</Button>)}</MessageBarActions></MessageBar>)}
          <AppView definition={REPORT} values={{}} onValues={() => undefined} app="" run={run} runs={[]} gaps={[]} onOpenRun={() => undefined} tab="Report" onTab={() => undefined} />
        </Page>
      )}
    </Split>
  );
}
function All() {
  const s = useStyles();
  const { go } = useStudio();
  const { shown, only, tools } = useRuns();
  const phone = useMedia(PHONE);
  return (
    <Page title="Activity" text="Every run with its result, newest first." tools={tools}>
      {!shown ? <Loading /> : shown.length === 0 ? <Empty text={only === 'problems' ? 'No run needs your attention.' : 'Nothing has run yet.'} /> : phone ? <Card style={{ padding: 4, gap: 0 }}>{shown.map((r) => <RunItem key={r.id} r={r} />)}</Card> : <Card style={{ overflowX: 'auto', padding: '4px 16px' }}>
        <Table aria-label="Runs" style={{ minWidth: 640 }}><TableHeader><TableRow><TableHeaderCell>App</TableHeaderCell><TableHeaderCell>Result</TableHeaderCell><TableHeaderCell>Why it ran</TableHeaderCell><TableHeaderCell>Started</TableHeaderCell><TableHeaderCell style={{ width: 90 }}>Took</TableHeaderCell></TableRow></TableHeader>
          <TableBody>{shown.map((r) => (
            <TableRow key={r.id} className={s.row} onClick={() => go(`/activity/${r.id}`)}>
              <TableCell><Button appearance="transparent" className={s.name} style={{ fontWeight: r.seen || r.group !== 'bad' ? 400 : 600 }} onClick={(e) => { e.stopPropagation(); go(`/activity/${r.id}`); }}>{r.name}</Button></TableCell>
              <TableCell><StateMark group={r.group} text={r.state} /></TableCell><TableCell>{r.reason}</TableCell><TableCell>{ago(r.started)}</TableCell><TableCell>{lasted(r.seconds)}</TableCell>
            </TableRow>
          ))}</TableBody></Table>
      </Card>}
    </Page>
  );
}
export default function Activity({ id }: { id: string }) { return id ? <One key="one" id={id} /> : <All />; }
