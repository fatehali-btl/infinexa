/** One app: its own interface in the normal view, its steps, versions and definition in the technical view. Both are the same version. */
import { Button, Card, Field, Input, makeStyles, Menu, MenuItem, MenuList, MenuPopover, MenuTrigger, MessageBar, MessageBarBody, Select, SpinButton, Spinner, Switch, Tab, TabList, Text, Textarea, tokens, Tooltip } from '@fluentui/react-components';
import { PRODUCT } from '../brand';
import { ArrowRedoRegular, ArrowUndoRegular, HistoryRegular, CodeRegular, InfoRegular, KeyRegular, MoreHorizontalRegular, PlayRegular, SaveRegular, SparkleRegular, StopRegular, TextboxRegular } from '@fluentui/react-icons';
import { lazy, Suspense, useEffect, useState } from 'react';
import { get, patch, post, put, seg } from '../api';
import { useCommand } from '../commands';
import { about, AppState, ago, Ask, Loading, Soft, StateMark, Views } from '../parts';
import { Columns, Page, Section, Split } from '../layout';
import { NARROW, useMedia } from '../media';
import { useData, useStudio } from '../studio';
import { Remembered } from '../view/Remembered';
import type { AppDetail, Definition, DraftSteps, Run, RunCard, Values } from '../types';
import { AppView } from '../view/AppView';
import { useHistory } from '../view/history';
import { ProjectSide } from '../view/ProjectSide';
import { Preview, Review } from '../view/Review';
import { known } from '../loaded';
import { asks, Recover } from '../view/Recover';
import { useCopy } from '../view/Safe';

const Steps = lazy(() => import('../view/Steps'));
const DataView = lazy(() => import('../view/DataView'));
const useStyles = makeStyles({
  code: { fontFamily: tokens.fontFamilyMonospace, width: '100%', '& textarea': { fontFamily: tokens.fontFamilyMonospace, fontSize: 'var(--code-size, 13px)', minHeight: '420px' } },
  row: { display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' },
});
interface VersionInfo { version: number; created: number; author: string; note: string }

function Versions({ app, again }: { app: AppDetail; again: () => void }) {
  const s = useStyles();
  const { act, may } = useStudio();
  const { data } = useData<VersionInfo[]>(`apps/${seg(app.id)}/versions`);
  const [shown, setShown] = useState<{ version: number; lines: string[] } | null>(null);
  const [back, setBack] = useState<number | null>(null);
  return (
    <Section title="Versions" icon={HistoryRegular}>
      {data?.map((v) => (
        <div key={v.version}>
          <div className={s.row}><Text weight={v.version === app.version ? 'semibold' : 'regular'}>Version {v.version}{v.version === app.version ? ' (now)' : ''}</Text><Soft>{v.author}, {ago(v.created)}{v.note ? `: ${v.note}` : ''}</Soft>
            {v.version !== app.version && <><Button size="small" onClick={() => void act(async () => setShown({ version: v.version, lines: await get<string[]>(`apps/${seg(app.id)}/compare?old=${encodeURIComponent(v.version)}&new=${encodeURIComponent(app.version)}`) }))}>Compare with now</Button>{may('edit') && <Button size="small" onClick={() => setBack(v.version)}>Restore</Button>}</>}
          </div>
          {shown?.version === v.version && <ul style={{ margin: '6px 0' }}>{shown.lines.length ? shown.lines.map((l) => <li key={l}>{l}</li>) : <li>No difference</li>}</ul>}
        </div>
      ))}
      <Ask open={back !== null} title={`Restore version ${back}?`} text="It becomes a new version. If its steps differ from what you approved, it needs approval again." yes="Restore" onNo={() => setBack(null)} onYes={() => { const n = back; setBack(null); void act(() => post(`apps/${seg(app.id)}/restore`, { version: n }), 'Restored.').then(again); }} />
    </Section>
  );
}

type Place = { definition: Definition; values: Values };
function Technical({ app, at, onChange, run, again }: { app: AppDetail; at: Place; onChange: (p: Place) => void; run: Run | null; again: () => void }) {
  const s = useStyles();
  const { may } = useStudio();
  const { definition, values } = at;
  const [tab, setTab] = useState('steps');
  const [steps, setSteps] = useState<DraftSteps | null>(null);
  const [code, setCode] = useState('');
  const [problem, setProblem] = useState('');
  useEffect(() => {
    let current = true;
    const timer = setTimeout(() => post<DraftSteps>('draft', { definition, values }).then((d) => { if (current) setSteps(d); }, (e: Error) => { if (current) setSteps({ workflow: null, gaps: [], problems: [e.message], lines: [] }); }), 250);
    return () => { current = false; clearTimeout(timer); };
  }, [definition, values]);
  const edit = may('edit') && !app.archived;
  const set = (more: Partial<Definition>) => onChange({ definition: { ...definition, ...more }, values });
  const use = () => void (async () => {
    try {
      const wanted = JSON.parse(code) as Definition;
      await post('draft', { definition: wanted, values });
      onChange({ definition: wanted, values }); setProblem('');
    } catch (e) { setProblem(e instanceof SyntaxError ? `This is not valid JSON: ${e.message}` : e instanceof Error ? e.message : 'This does not fit.'); }
  })();
  return (
    <>
      <div style={{ overflowX: 'auto', flexShrink: 0 }}><TabList selectedValue={tab} onTabSelect={(_, d) => { setTab(String(d.value)); if (d.value === 'code') setCode(JSON.stringify(definition, null, 2)); }}><Tab value="steps">Steps</Tab><Tab value="settings">Behaviour</Tab><Tab value="exact">What runs</Tab><Tab value="code">Definition</Tab><Tab value="versions">Versions</Tab><Tab value="memory">Memory</Tab></TabList></div>
      {tab === 'steps' && <Suspense fallback={<Spinner />}><Steps project={app.project} definition={definition} values={values} onChange={onChange} run={run} when={steps?.when ?? ''} problems={steps?.problems ?? []} /></Suspense>}
      {tab === 'settings' && <Columns><Section title="About this app" icon={InfoRegular}>
        <Field label="Name"><Input value={definition.name} disabled={!edit} onChange={(_, d) => set({ name: d.value })} /></Field>
        <Field label="What it is for"><Textarea value={definition.description} disabled={!edit} onChange={(_, d) => set({ description: d.value })} /></Field>
        <Field label="When a step fails"><Select value={definition.on_failure} disabled={!edit} onChange={(_, d) => set({ on_failure: d.value })}><option value="continue">Go on with the other steps</option><option value="stop">Stop</option></Select></Field>
        <Field label="Steps at the same time"><SpinButton min={1} max={8} value={definition.parallel} disabled={!edit} onChange={(_, d) => { const n = d.value ?? Number(d.displayValue); if (n >= 1 && n <= 8) set({ parallel: n }); }} style={{ width: 120 }} /></Field>
        </Section><Section title="Fields of the app" icon={TextboxRegular}>{definition.inputs.length === 0 && <Soft>It has no fields.</Soft>}
        {definition.inputs.map((x) => <div key={x.name} className={s.row}><Field label={`Label of ${x.name}`} style={{ flex: '1 1 220px' }}><Input value={x.label} disabled={!edit} onChange={(_, d) => set({ inputs: definition.inputs.map((y) => (y.name === x.name ? { ...y, label: d.value } : y)) })} /></Field>
          <Field label="Shown when"><Select value={x.show_if ? `${x.show_if.input}=${String(x.show_if.equals)}` : ''} disabled={!edit} onChange={(_, d) => {
            const [name = '', wanted = ''] = d.value.split('=');
            const by = definition.inputs.find((y) => y.name === name);
            set({ inputs: definition.inputs.map((y) => (y.name === x.name ? { ...y, show_if: by ? { input: name, equals: by.kind === 'flag' ? wanted === 'true' : wanted } : null } : y)) });
          }}><option value="">always</option>
            {definition.inputs.filter((y) => y.name !== x.name).flatMap((y) => (y.kind === 'flag' ? ['true', 'false'] : y.kind === 'choice' ? y.options : []).map((v) => <option key={`${y.name}=${v}`} value={`${y.name}=${v}`}>{y.label} is {v === 'true' ? 'on' : v === 'false' ? 'off' : v}</option>))}</Select></Field></div>)}
      </Section></Columns>}
      {tab === 'exact' && <Card><Soft>These are the steps with your settings filled in, exactly as they are approved and run.</Soft>
        {steps?.lines.length ? steps.lines.map((l) => <div key={l.id}><Text weight="semibold">{l.title}</Text><br /><Soft>{l.settings}</Soft></div>) : <Soft>The steps appear here as soon as nothing is missing.</Soft>}</Card>}
      {tab === 'code' && <Card>
        <Soft>This definition describes the whole app. It can use only steps and interface parts that {PRODUCT} knows, and contains no code.</Soft>
        <Textarea className={s.code} value={code} readOnly={!edit} onChange={(_, d) => setCode(d.value)} aria-label="Definition" resize="vertical" />
        {problem && <MessageBar intent="error" layout="multiline"><MessageBarBody>{problem}</MessageBarBody></MessageBar>}
        {edit && <div><Button onClick={use}>Check and use</Button></div>}
      </Card>}
      {tab === 'versions' && <Versions app={app} again={again} />}
      {tab === 'memory' && <Remembered scope="app" place={app.id} title="What the assistant remembers about this app" text="Everybody who sees the app sees it. It is used when somebody changes the app or asks about it." edit={edit} />}
    </>
  );
}

export default function AppPage({ id }: { id: string }) {
  const s = useStyles();
  const { act, go, may, pref, setDirty, query } = useStudio();
  const { data: app, problem, again } = useData<AppDetail>(`apps/${seg(id)}`);
  const { data: runs, problem: listProblem } = useData<RunCard[]>(`apps/${seg(id)}/runs`);
  const [base, setBase] = useState<AppDetail | null>(null);
  const history = useHistory<Place>();
  const [definition, values] = [history.now?.definition ?? null, history.now?.values ?? {}];
  const [name, setName] = useState<string | null>(null);
  const [asking, setAsking] = useState('');
  const [key, setKey] = useState<{ address: string; header: string; key: string } | null>(null);
  const [newKey, setNewKey] = useState(false);
  const copy = useCopy();
  const [technical, setTechnical] = useState(pref<string>('apps.view') === 'technical');
  const [tab, setTab] = useState('');
  const [picked, setPicked] = useState(query.get('run') ?? '');
  const latest = picked || runs?.[0]?.id || '';
  const { data: run, problem: runProblem } = useData<Run>(latest ? `runs/${seg(latest)}` : null);
  const [recover, setRecover] = useState(false);
  const changed = !!base && (JSON.stringify(definition) !== JSON.stringify(base.definition) || JSON.stringify(values) !== JSON.stringify(base.values));
  // Another version from elsewhere never overwrites what is being typed here.
  if (app && (!base || (base.version !== app.version && !changed))) { setBase(app); history.reset({ definition: app.definition, values: app.values }); }
  useEffect(() => { setDirty(`app:${id}`, changed); return () => setDirty(`app:${id}`, false); }, [changed, id, setDirty]);
  // What the project decided counts for its apps. An extra question that a person wants is never taken away.
  const inProject = app?.preferences['apps.view'];
  const [seen, setSeen] = useState(false);
  if (app && !seen) { setSeen(true); if (inProject !== undefined) setTechnical(inProject === 'technical'); }
  const wide = useMedia('(min-width: 1201px)');
  const narrow = useMedia(NARROW);
  const editing = may('edit') && !app?.archived;
  const save = () => void act(async () => {
    const saved = await put<AppDetail>(`apps/${seg(id)}`, { definition, values });
    setBase(saved); history.reset({ definition: saved.definition, values: saved.values }); setDirty(`app:${id}`, false);
  }, 'Saved.').then(again);
  const running = run?.group === 'busy';
  // Run now waits until it is known whether the last run did not finish, so that the question always comes first.
  const loaded = known(runs !== null, latest, run, !!listProblem || !!runProblem);
  const possible = !!app && loaded && !changed && !running && (app.state === 'ready' || app.state === 'on' || app.state === 'off') && may('run');
  const begin = (retry = '') => void act(async () => { const made = await post<{ run: string }>(`apps/${seg(id)}/run${retry ? `?retry=${encodeURIComponent(retry)}` : ''}`); setPicked(made.run); const results = definition?.view.find((t) => t.blocks.some((b) => b.component === 'results')); if (results) setTab(results.title); });
  // An empty text means that nothing is asked.
  const start = (retry = '') => { if (!retry && asks(run)) setRecover(true); else if (pref<boolean>('apps.confirm') || app?.preferences['apps.confirm'] === true) setAsking(retry || 'all'); else begin(retry); };
  const rename = (wanted: string) => void act(() => patch(`apps/${seg(id)}`, { name: wanted }), 'Renamed.').then(again);
  useCommand('app.undo', editing && history.canUndo ? history.undo : null);
  useCommand('app.redo', editing && history.canRedo ? history.redo : null);
  useCommand('app.rename', app && editing && !changed ? () => setName(app.name) : null);
  useCommand('app.duplicate', app && editing && !changed ? () => void act(async () => { go(`/apps/${seg((await post<AppDetail>(`apps/${seg(id)}/duplicate`)).id)}`); }, 'Duplicated. The copy needs its own approval.') : null);
  useCommand('app.save', changed && editing ? save : null);
  useCommand('app.run', possible ? () => start() : null);
  useCommand('app.view', () => setTechnical((x) => !x));
  if (problem) return <Page title="App"><MessageBar intent="error"><MessageBarBody>{problem}</MessageBarBody></MessageBar><div><Button onClick={() => go('/apps')}>Back to My Apps</Button></div></Page>;
  if (!app || !definition) return <Page title="App" back={{ label: 'Back to My Apps', go: () => go('/apps') }}><Loading /></Page>;
  const timed = app.workflow && app.workflow.trigger.kind !== 'manual';
  // An app that only keeps records has nothing to run.
  const runnable = definition.steps.length > 0;
  const talk = () => void act(async () => { go(`/chat/${seg((await post<{ id: string }>(`chats?app_id=${encodeURIComponent(id)}`)).id)}`); });
  const page = (
    <Page layout={technical ? 'editor' : 'workspace'} back={app.project ? { label: 'Back to the project', go: () => go(`/projects/${seg(app.project)}?tab=apps`) } : { label: 'Back to My Apps', go: () => go('/apps') }} title={app.name} text={about(app)} more={narrow && (
      <Menu>
        <MenuTrigger disableButtonEnhancement><Tooltip content="More for this app" relationship="label"><Button icon={<MoreHorizontalRegular />} /></Tooltip></MenuTrigger>
        <MenuPopover><MenuList>
          <MenuItem icon={<CodeRegular />} onClick={() => setTechnical(!technical)}>{technical ? 'Go to the normal view' : 'Go to the technical view'}</MenuItem>
          {editing && <MenuItem icon={<SparkleRegular />} onClick={talk}>Change with the assistant</MenuItem>}
          {editing && (runnable || technical) && <><MenuItem icon={<ArrowUndoRegular />} disabled={!history.canUndo} onClick={history.undo}>Undo</MenuItem><MenuItem icon={<ArrowRedoRegular />} disabled={!history.canRedo} onClick={history.redo}>Redo</MenuItem></>}
        </MenuList></MenuPopover>
      </Menu>
    )} actions={<>
      {!narrow && <Views technical={technical} onChange={setTechnical} />}
      {editing && !narrow && <Button icon={<SparkleRegular />} onClick={talk}>Change with the assistant</Button>}
      {editing && !narrow && (runnable || technical) && <><Tooltip content="Undo (Ctrl+Z)" relationship="label"><Button appearance="subtle" icon={<ArrowUndoRegular />} disabled={!history.canUndo} onClick={history.undo} /></Tooltip>
        <Tooltip content="Redo (Ctrl+Shift+Z)" relationship="label"><Button appearance="subtle" icon={<ArrowRedoRegular />} disabled={!history.canRedo} onClick={history.redo} /></Tooltip></>}
      {editing && (runnable || technical) && <Button icon={<SaveRegular />} disabled={!changed} onClick={save}>Save</Button>}
      {runnable && (running && may('run') ? <Button icon={<StopRegular />} onClick={() => void act(() => post(`runs/${seg(latest)}/cancel`), 'It stops after the current step.')}>Stop</Button>
        : <Button appearance="primary" icon={<PlayRegular />} disabled={!possible} onClick={() => start()}>Run now</Button>)}
    </>} tools={<><AppState state={app.state} /><Soft>{app.text}</Soft>
        {timed && may('run') && (app.state === 'on' || app.state === 'off') && <Switch checked={app.state === 'on'} label="Start by itself" onChange={(_, d) => void act(() => post(`apps/${seg(id)}/switch`, { on: d.checked })).then(again)} />}
        {app.workflow?.trigger.kind === 'hook' && may('approve') && (app.state === 'on' || app.state === 'off') && <Button size="small" icon={<KeyRegular />} onClick={() => setNewKey(true)}>Make a key for other programs</Button>}</>}>
      {changed && base && base.version !== app.version && <MessageBar intent="warning"><MessageBarBody>Version {app.version} was saved elsewhere while you were editing. Saving makes your state the newest version. The other one stays under Versions.</MessageBarBody></MessageBar>}
      {app.state === 'review' && !changed && <Review app={app} again={again} />}
      {app.state === 'rejected' && <MessageBar intent="info"><MessageBarBody>You did not approve this version. Change something and save to get asked again.</MessageBarBody></MessageBar>}
      {run && !running && run.explanation && <MessageBar intent="error" layout="multiline"><MessageBarBody><b>Last run, {ago(run.started)}:</b> <span style={{ whiteSpace: 'pre-wrap' }}>{run.explanation}</span></MessageBarBody></MessageBar>}
      {run?.retry && !run.changed && may('run') && !changed && <div className={s.row}><Button onClick={() => start(run.id)}>Try again what did not work</Button><Soft>Steps that worked are not repeated.</Soft></div>}
      {run && !changed && may('run') && asks(run) && (run.changed || !run.retry) && <div className={s.row}><Button onClick={() => setRecover(true)}>Go on with the last run</Button><Soft>{run.changed ? 'The app was changed since then. See first what can stay.' : 'See first what can stay.'}</Soft></div>}
      {running && <Card><StateMark group="busy" text={`Running: ${run.steps.filter((x) => x.finished).length} of ${run.steps.length} steps done`} /></Card>}
      {technical ? <Technical app={app} at={{ definition, values }} onChange={history.change} run={run} again={again} />
        : <>
          {app.definition.data && <Suspense fallback={<Spinner />}><DataView key={app.version} app={id} archived={app.archived} /></Suspense>}
          {runnable && <AppView definition={definition} values={values} onValues={(v) => history.change({ definition, values: v })} app={id} run={run} runs={runs ?? []} gaps={app.gaps} disabled={!editing} onOpenRun={setPicked} tab={tab} onTab={setTab} />}
        </>}
      {!technical && possible && runnable && <Preview id={id} />}
      <Ask open={name !== null} title="Rename app" yes="Rename" blocked={!name?.trim()} onNo={() => setName(null)} onYes={() => { if (name) rename(name); setName(null); }}><Input value={name ?? ''} onChange={(_, d) => setName(d.value)} aria-label="Name" style={{ width: '100%' }} /></Ask>
      {recover && run && <Recover run={run.id} onClose={() => setRecover(false)} onStarted={(made) => { setRecover(false); setPicked(made); }} />}
      <Ask open={!!asking} title={`Run “${app.name}” now?`} text={app.text} yes="Run" onNo={() => setAsking('')} onYes={() => { const retry = asking === 'all' ? '' : asking; setAsking(''); begin(retry); }} />
      <Ask open={newKey} title="Make a new key?" text="A program on this computer that has the key can start this app. An earlier key stops working." yes="Make a key" onNo={() => setNewKey(false)} onYes={() => { setNewKey(false); void act(async () => setKey(await post(`apps/${seg(id)}/key`))); }} />
      <Ask open={!!key} title="Key for other programs" yes="Copy the key" onNo={() => setKey(null)} onYes={() => { if (key) copy(key.key); setKey(null); }}>
        <Text block>The key is shown only now. Send a POST request to the address with the key in the header.</Text>
        <Field label="Address"><Input readOnly value={key?.address ?? ''} /></Field><Field label="Header"><Input readOnly value={key?.header ?? ''} /></Field><Field label="Key"><Input readOnly value={key?.key ?? ''} /></Field></Ask>
    </Page>
  );
  return app.project ? <Split side={wide && !technical && <ProjectSide id={app.project} tab="apps" />}>{page}</Split> : page;
}
