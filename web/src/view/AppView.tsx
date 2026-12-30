/** Draws the interface that a definition describes. It knows a fixed list of blocks and carries out nothing from the definition. */
import {
  Button, Card, makeStyles, mergeClasses, MessageBar, MessageBarBody, Tab, Table, TableBody, TableCell, TableHeader, TableHeaderCell, TableRow, TabList, Text, tokens,
} from '@fluentui/react-components';
import { ArrowDownloadRegular, OpenRegular } from '@fluentui/react-icons';
import { seg } from '../api';
import { Fragment, useState } from 'react';
import { ago, lasted, Soft, StateMark } from '../parts';
import { Find } from '../layout';
import { useData, useStudio } from '../studio';
import type { Block, Definition, Gap, Group, Json, Run, RunCard, RunStep, Values } from '../types';
import { Chart, type Series } from './Chart';
import { FormFields } from './fields';

const useStyles = makeStyles({
  blocks: { display: 'flex', flexDirection: 'column', gap: '16px', paddingTop: '16px' },
  tiles: { display: 'flex', flexWrap: 'wrap', gap: '12px' },
  tile: { flex: '1 1 130px', minWidth: '120px', padding: '12px 16px' },
  big: { fontSize: tokens.fontSizeHero700, lineHeight: tokens.lineHeightHero700, fontWeight: tokens.fontWeightSemibold },
  detail: { whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', fontFamily: tokens.fontFamilyMonospace, fontSize: 'var(--code-size, 13px)', maxHeight: '260px', overflowY: 'auto', padding: '8px 12px', backgroundColor: tokens.colorNeutralBackground3, borderRadius: tokens.borderRadiusMedium, margin: 0 },
  scroll: { overflowX: 'auto' },
  bad: { boxShadow: `inset 3px 0 0 ${tokens.colorPaletteRedBorderActive}` },
  first: { minWidth: '200px', overflowWrap: 'anywhere' },
});
const RANK: Record<Group, number> = { bad: 0, warning: 1, busy: 2, waiting: 3, good: 4, neutral: 5 };
export const LABELS: Record<string, [string, string]> = { ms: ['Response time', 'ms'], free: ['Free space', 'GB'], duration: ['Duration', 's'] };

/** From a step that ran another app to what happened there. */
export function OtherRun({ step }: { step: RunStep }) {
  const { go } = useStudio();
  return step.other ? <Button size="small" icon={<OpenRegular />} style={{ margin: '8px 0' }} onClick={() => go(`/activity/${seg(step.other?.run)}`)}>Open the run of {step.other.name}</Button> : null;
}

/** What became of each row of a step, the problems first. */
function Rows({ step }: { step: RunStep }) {
  const [all, setAll] = useState(false);
  const rows = [...(step.rows ?? [])].sort((a, b) => RANK[a.group] - RANK[b.group] || a.n - b.n);
  const count = (...groups: Group[]) => rows.filter((r) => groups.includes(r.group)).length;
  const shown = all ? rows : rows.slice(0, 20);
  return (
    <div style={{ padding: '8px 0 12px' }}>
      <Soft>{[`${rows.length} ${rows.length === 1 ? 'row' : 'rows'}`, `${count('good')} worked`, count('bad') && `${count('bad')} with a problem`, count('warning', 'neutral') && `${count('warning', 'neutral')} not done`, count('busy', 'waiting') && `${count('busy', 'waiting')} to go`].filter(Boolean).join(', ')}</Soft>
      <Table size="small" aria-label={`Rows of ${step.title}`}><TableBody>
        {shown.map((r) => <TableRow key={r.n}><TableCell style={{ width: '35%', overflowWrap: 'anywhere' }}>{r.title}</TableCell><TableCell style={{ width: 150 }}><StateMark group={r.group} text={r.state} /></TableCell><TableCell style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}><Soft>{r.detail}</Soft></TableCell></TableRow>)}
      </TableBody></Table>
      {rows.length > shown.length && <Button size="small" appearance="subtle" onClick={() => setAll(true)}>Show all {rows.length} rows</Button>}
    </div>
  );
}

function Results({ block, run }: { block: Extract<Block, { component: 'results' }>; run: Run | null }) {
  const s = useStyles();
  const [find, setFind] = useState('');
  const [only, setOnly] = useState('all');
  const [open, setOpen] = useState<string | null>(null);
  if (!run) return <Soft>Results appear here after the first run.</Soft>;
  const values = block.values.filter((v) => run.steps.some((x) => x.data[v] !== undefined && x.data[v] !== null));
  let steps = run.steps.filter((x) => (`${x.title} ${x.detail}`).toLowerCase().includes(find.toLowerCase()) && (only === 'all' || (only === 'bad') === (x.group === 'bad' || x.group === 'warning')));
  if (block.order === 'failed_first') steps = [...steps].sort((a, b) => RANK[a.group] - RANK[b.group]);
  return (
    <>
      {block.filter && (
        <div className={s.tiles}>
          <Find value={find} onFind={setFind} label="Filter results" placeholder="Filter" />
          <TabList size="small" selectedValue={only} onTabSelect={(_, d) => setOnly(String(d.value))}><Tab value="all">All</Tab><Tab value="bad">Problems</Tab><Tab value="good">Fine</Tab></TabList>
        </div>
      )}
      <div className={s.scroll}>
        <Table size="small" aria-label={block.title || 'Results'}>
          <TableHeader><TableRow><TableHeaderCell>What</TableHeaderCell><TableHeaderCell style={{ width: 150 }}>Result</TableHeaderCell>{values.map((v) => <TableHeaderCell key={v}>{LABELS[v]?.[0] ?? v}</TableHeaderCell>)}<TableHeaderCell style={{ width: 90 }}>Time</TableHeaderCell></TableRow></TableHeader>
          <TableBody>
            {steps.map((x) => (
              <Fragment key={x.id}>
                <TableRow className={mergeClasses(x.group === 'bad' && s.bad)}>
                  <TableCell className={s.first}><Button appearance="transparent" size="small" style={{ justifyContent: 'flex-start', textAlign: 'left' }} aria-expanded={open === x.id} onClick={() => setOpen(open === x.id ? null : x.id)}>{x.title}{!!x.rows?.length && `, ${x.rows.length} ${x.rows.length === 1 ? 'row' : 'rows'}`}</Button></TableCell>
                  <TableCell><StateMark group={x.group} text={x.state} /></TableCell>
                  {values.map((v) => <TableCell key={v}>{show(x.data[v])}{x.data[v] !== undefined && LABELS[v]?.[1] ? ` ${LABELS[v][1]}` : ''}</TableCell>)}
                  <TableCell>{x.started && x.finished ? lasted(x.finished - x.started) : ''}</TableCell>
                </TableRow>
                {open === x.id && <TableRow><TableCell colSpan={3 + values.length}>{x.rows?.length ? <Rows step={x} /> : <pre className={s.detail}>{x.detail || 'Nothing was reported.'}</pre>}{x.other && <OtherRun step={x} />}</TableCell></TableRow>}
              </Fragment>
            ))}
          </TableBody>
        </Table>
      </div>
      {steps.length === 0 && <Soft>Nothing fits this filter.</Soft>}
    </>
  );
}
const show = (v: Json | undefined) => (v === undefined || v === null ? '' : typeof v === 'boolean' ? (v ? 'yes' : 'no') : typeof v === 'number' ? v.toLocaleString() : String(v).slice(0, 80));

function Summary({ run }: { run: Run | null }) {
  const s = useStyles();
  const count = (...groups: Group[]) => run?.steps.filter((x) => groups.includes(x.group)).length ?? 0;
  const tiles: [string, string][] = run
    ? [['Worked', String(count('good'))], ['Problems', String(count('bad'))], ['Skipped', String(count('warning', 'neutral'))], ['Last run', ago(run.started)], ['Took', lasted(run.seconds)]]
    : [['Last run', 'Not yet']];
  return <div className={s.tiles}>{tiles.map(([name, value]) => <Card key={name} className={s.tile}><Soft>{name}</Soft><span className={s.big} style={value.length > 5 ? { fontSize: tokens.fontSizeBase500 } : undefined}>{value}</span></Card>)}</div>;
}

function ChartOf({ app, block }: { app: string; block: Extract<Block, { component: 'chart' }> }) {
  const { data } = useData<Series[]>(app ? `apps/${seg(app)}/series?value=${encodeURIComponent(block.value)}` : null);
  const [name, unit] = LABELS[block.value] ?? [block.title || block.value, ''];
  return <Chart series={data ?? []} kind={block.kind} unit={unit} label={name} />;
}

function Files({ run }: { run: Run | null }) {
  const { act, me, may } = useStudio();
  const files = run?.steps.flatMap((x) => x.files.map((path, n) => ({ path, step: x.id, n }))) ?? [];
  if (!run || files.length === 0) return <Soft>Files that a run makes appear here.</Soft>;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      {files.slice(0, 100).map((f) => (
        <div key={f.path + f.step} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <Text style={{ flex: 1, overflowWrap: 'anywhere' }}>{f.path.split(/[\\/]/).pop()}</Text>
          {me.local && may('computer') && <Button size="small" appearance="subtle" onClick={() => void act(() => import('../api').then((a) => a.post('folder', { run: run.id, step: f.step, number: f.n })))}>Show in folder</Button>}
          <Button size="small" appearance="subtle" as="a" href={`/api/runs/${seg(run.id)}/files/${seg(f.step)}/${seg(f.n)}`} download icon={<ArrowDownloadRegular />}>Save</Button>
        </div>
      ))}
    </div>
  );
}

export function History({ runs, only, onOpen }: { runs: RunCard[]; only: 'all' | 'problems'; onOpen: (id: string) => void }) {
  const shown = only === 'problems' ? runs.filter((r) => r.group === 'bad') : runs;
  if (shown.length === 0) return <Soft>{only === 'problems' ? 'No failures so far.' : 'No runs yet.'}</Soft>;
  return (
    <Table size="small" aria-label="Earlier runs">
      <TableHeader><TableRow><TableHeaderCell>Started</TableHeaderCell><TableHeaderCell>Result</TableHeaderCell><TableHeaderCell>Why it ran</TableHeaderCell><TableHeaderCell>Took</TableHeaderCell></TableRow></TableHeader>
      <TableBody>{shown.map((r) => (
        <TableRow key={r.id}>
          <TableCell><Button appearance="transparent" size="small" onClick={() => onOpen(r.id)}>{ago(r.started)}</Button></TableCell>
          <TableCell><StateMark group={r.group} text={r.state} /></TableCell><TableCell>{r.reason}</TableCell><TableCell>{lasted(r.seconds)}</TableCell>
        </TableRow>
      ))}</TableBody>
    </Table>
  );
}

/** app is '' for a draft that is not saved yet. Everything about runs is empty then. */
export function AppView({ definition, values, onValues, app, run, runs, gaps, disabled, onOpenRun, tab, onTab }: {
  definition: Definition; values: Values; onValues: (v: Values) => void; app: string; run: Run | null; runs: RunCard[]; gaps: Gap[]; disabled?: boolean;
  onOpenRun: (id: string) => void; tab: string; onTab: (title: string) => void;
}) {
  const s = useStyles();
  const missing = new Set(gaps.map((g) => g.input));
  const asks = definition.view.find((t) => t.blocks.some((b) => b.component === 'form' && b.inputs.some((i) => missing.has(i))));
  // Until the person chooses, what is missing comes first.
  const current = definition.view.find((t) => t.title === tab) ?? asks ?? definition.view[0];
  if (!current) return <MessageBar intent="warning"><MessageBarBody>This app has no interface. Ask the assistant to add one.</MessageBarBody></MessageBar>;
  return (
    <div>
      <TabList selectedValue={current.title} onTabSelect={(_, d) => onTab(String(d.value))}>{definition.view.map((t) => <Tab key={t.title} value={t.title}>{t.title}</Tab>)}</TabList>
      <div className={s.blocks} role="tabpanel" aria-label={current.title}>
        {current.blocks.filter((b) => !b.show_if || values[b.show_if.input] === b.show_if.equals).map((b, n) => (
          b.component === 'summary' ? <Summary key={n} run={run} /> : (
            <Card key={n}>
              {b.title && <Text as="h2" size={400} weight="semibold" style={{ margin: 0 }}>{b.title}</Text>}
              {b.component === 'form' && <FormFields inputs={b.inputs.flatMap((i) => definition.inputs.filter((x) => x.name === i))} values={values} onChange={(v) => { onTab(current.title); onValues(v); }} disabled={disabled} missing={missing} />}
              {b.component === 'text' && <Text style={{ whiteSpace: 'pre-wrap' }}>{b.text}</Text>}
              {b.component === 'results' && <Results block={b} run={run} />}
              {b.component === 'chart' && <ChartOf app={app} block={b} />}
              {b.component === 'files' && <Files run={run} />}
              {b.component === 'history' && <History runs={runs} only={b.only} onOpen={onOpenRun} />}
            </Card>
          )
        ))}
      </div>
    </div>
  );
}
