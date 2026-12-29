/** Steps and their connections, changed by hand. It changes only the definition: nothing here runs, except a try without effect. */
import {
  Badge, Button, Card, Checkbox, Dialog, DialogActions, DialogBody, DialogContent, DialogSurface, DialogTitle, Field, Input, makeStyles, Menu, MenuItem, MenuList, MenuPopover, MenuTrigger,
  MessageBar, MessageBarBody, Select, SpinButton, Spinner, Text,
} from '@fluentui/react-components';
import { AddRegular, BeakerRegular, DeleteRegular, SearchRegular } from '@fluentui/react-icons';
import { lazy, Suspense, useState } from 'react';
import { post } from '../api';
import { Icon, Soft, StateMark } from '../parts';
import { useData, useStudio } from '../studio';
import type { AppStart, AppStep, Capability, Column, Definition, Json, Named, RecordChoice, RecordStart, Run, Values } from '../types';
import { Editor, FormFields } from './fields';
import { before } from './order';
import { Code } from './Safe';

const FlowPicture = lazy(() => import('./Flow'));
const useStyles = makeStyles({
  frame: { display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) clamp(320px, 30%, 520px)', gap: '16px', alignItems: 'start', '@media (max-width: 1000px)': { gridTemplateColumns: 'minmax(0, 1fr)' } },
  row: { display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' },
  column: { display: 'flex', flexDirection: 'column', gap: '12px', minWidth: 0 },
  list: { display: 'flex', flexDirection: 'column', gap: '4px', maxHeight: '55vh', overflowY: 'auto' },
  offer: { justifyContent: 'flex-start', textAlign: 'left', gap: '10px' },
});
const STARTS: [string, string][] = [
  ['manual', 'When you start it'], ['schedule', 'On a schedule'], ['file', 'When files change'], ['run', 'After another app'], ['record', 'When something happens to a record'], ['git', 'After a new commit'], ['system', 'After you sign in'], ['hook', 'When another program asks'],
];
const FROM_TRIGGER = 'trigger';
type Place = { definition: Definition; values: Values };
const inputOf = (value: Json | undefined) => (value && typeof value === 'object' && !Array.isArray(value) && 'input' in value ? String(value.input) : '');
const rowOf = (value: Json | undefined) => (value && typeof value === 'object' && !Array.isArray(value) && 'row' in value ? String(value.row) : '');
function Offers({ all, onPick, onClose }: { all: Capability[]; onPick: (id: string) => void; onClose: () => void }) {
  const s = useStyles();
  const [find, setFind] = useState('');
  const words = find.toLowerCase().split(/\s+/).filter(Boolean);
  const fits = all.filter((c) => words.every((w) => `${c.title} ${c.summary} ${c.category}`.toLowerCase().includes(w)));
  return (
    <Dialog open onOpenChange={(_, d) => { if (!d.open) onClose(); }}><DialogSurface><DialogBody><DialogTitle>Add a step</DialogTitle>
      <DialogContent><Input autoFocus value={find} onChange={(_, d) => setFind(d.value)} contentBefore={<SearchRegular />} placeholder="Search what a step can do" aria-label="Search steps" style={{ width: '100%', marginBottom: 8 }} />
        <div className={s.list}>{[...new Set(fits.map((c) => c.category))].map((group) => <div key={group}><Text weight="semibold">{group}</Text>
          {fits.filter((c) => c.category === group).map((c) => <Button key={c.id} appearance="subtle" className={s.offer} style={{ width: '100%' }} onClick={() => onPick(c.id)}><Icon name={c.icon} /><span><Text block>{c.title}</Text><Soft>{c.summary}</Soft></span></Button>)}</div>)}
          {fits.length === 0 && <Soft>No step fits. An extension may add one.</Soft>}</div></DialogContent>
      <DialogActions><Button onClick={onClose}>Cancel</Button></DialogActions></DialogBody></DialogSurface></Dialog>
  );
}

/** One value of a step: fixed, asked in the form of the app, taken from its table row, or put together from earlier results. */
function Mapping({ step, param, at, record, givers, all, edit, onSet, onAsk, onValues }: {
  step: AppStep; param: Capability['params'][number]; at: Place; record: Named[]; givers: AppStep[]; all: Capability[]; edit: boolean; onSet: (v: Json) => void; onAsk: () => void; onValues: (v: Values) => void;
}) {
  const s = useStyles();
  const value = step.params[param.name];
  const [input, row] = [inputOf(value), rowOf(value)];
  const table = at.definition.inputs.find((i) => i.name === step.each);
  const ofRecord = step.over === FROM_TRIGGER && at.definition.trigger.kind === 'record';
  const cells = ofRecord ? record : step.over ? rowNames(at, all, step.over).map((name) => ({ name, label: name })) : [];
  const simple = at.definition.inputs.filter((i) => i.kind !== 'table' && i.kind !== 'schedule' && (i.kind === param.kind || ['text', 'long_text', 'url'].includes(param.kind)));
  const spec: Column = { name: param.name, label: param.label, kind: param.kind, help: '', default: '', required: param.required, options: param.options, low: 0, high: 1_000_000, advanced: false };
  const field = at.definition.inputs.find((i) => i.name === input);
  const text = typeof value === 'string' || value === undefined || value === null;
  const known = field ? at.values[input] ?? field.default : value;
  return (
    <Field label={param.label} required={param.required}>
      <div className={s.column} style={{ gap: 6 }}>
        <Select aria-label={`${param.label} comes from`} size="small" disabled={!edit} value={input ? `input:${input}` : row ? `row:${row}` : 'fixed'} onChange={(_, d) => {
          if (d.value === 'ask') onAsk();
          else if (d.value === 'fixed') onSet(field ? (at.values[input] ?? field.default) : param.kind === 'flag' ? false : param.kind === 'number' ? 0 : '');
          else onSet(d.value.startsWith('row:') ? { row: d.value.slice(4) } : { input: d.value.slice(6) });
        }}>
          <option value="fixed">Written here</option>{!input && <option value="ask">Asked in the app (new field)</option>}
          {simple.map((i) => <option key={i.name} value={`input:${i.name}`}>Field: {i.label}</option>)}
          {table?.columns.map((c) => <option key={c.name} value={`row:${c.name}`}>Column: {c.label}</option>)}
        </Select>
        {!row && (field ? <FormFields inputs={[{ ...field, label: field.label }]} values={at.values} onChange={onValues} disabled={!edit} missing={new Set()} /> : <Editor spec={spec} value={value ?? ''} folder="" disabled={!edit} onChange={onSet} />)}
        {param.kind === 'code' && typeof known === 'string' && known && <Code text={known} language={String(resolved(step, 'language', at) ?? 'powershell').toLowerCase()} />}
        {edit && !input && !row && text && (cells.length > 0 ? ['text', 'long_text'] : ['text', 'long_text', 'url']).includes(param.kind) && (givers.length > 0 || cells.length > 0) && (
          <Menu><MenuTrigger disableButtonEnhancement><Button size="small" appearance="subtle" icon={<AddRegular />}>Insert a result</Button></MenuTrigger><MenuPopover style={{ maxHeight: 'min(420px, 60vh)', overflowY: 'auto' }}><MenuList>
            {cells.map((c) => <MenuItem key={`row.${c.name}`} onClick={() => onSet(`${typeof value === 'string' ? value : ''}[[row.${c.name}]]`)}>{ofRecord ? 'The record' : 'This row'}: {c.label}</MenuItem>)}
            {givers.flatMap((g) => { const c = all.find((x) => x.id === g.capability); const name = g.title || c?.title || g.id; return [
              <MenuItem key={g.id} onClick={() => onSet(`${typeof value === 'string' ? value : ''}[[${g.id}]]`)}>{name}: what happened</MenuItem>,
              ...(g.each ? [] : (c?.outputs ?? []).map((o) => <MenuItem key={`${g.id}.${o.name}`} onClick={() => onSet(`${typeof value === 'string' ? value : ''}[[${g.id}.${o.name}]]`)}>{name}: {o.label || o.name}</MenuItem>)),
            ]; })}
          </MenuList></MenuPopover></Menu>)}
      </div>
    </Field>
  );
}
const capabilityOf = (at: Place, all: Capability[], id: string) => all.find((c) => c.id === at.definition.steps.find((x) => x.id === id)?.capability);
/** Whether what a step finds are files. One that runs for each file hands on the files it worked for. The server checks it again. */
function findsFiles(at: Place, all: Capability[], id: string): boolean {
  if (id === FROM_TRIGGER) return at.definition.trigger.kind === 'file';
  const giver = at.definition.steps.find((x) => x.id === id);
  return !!giver && (!!capabilityOf(at, all, id)?.gives_files || (!!giver.over && giver.over !== id && findsFiles(at, all, giver.over)));
}
/** The values that each found row has. */
function rowNames(at: Place, all: Capability[], id: string): string[] {
  const giver = at.definition.steps.find((x) => x.id === id);
  const c = capabilityOf(at, all, id);
  const columns = giver && c?.gives_rows ? String(resolved(giver, 'columns', at) ?? '').split(',').map((x) => x.trim()).filter(Boolean) : [];
  return [...new Set([...(findsFiles(at, all, id) ? ['name', 'path', 'folder'] : []), ...columns, ...(giver?.over && giver.over !== id ? [...rowNames(at, all, giver.over), ...(c?.outputs.map((o) => o.name) ?? [])] : [])])];
}
function resolved(step: AppStep, name: string, at: Place): Json | undefined {
  const input = inputOf(step.params[name]);
  return input ? at.values[input] ?? at.definition.inputs.find((i) => i.name === input)?.default : step.params[name];
}

function Start({ at, edit, onChange, change }: { at: Place; edit: boolean; onChange: (p: Place) => void; change: (body: object) => void }) {
  const s = useStyles();
  const start = at.definition.trigger;
  const names = [start.schedule, start.folder, start.branch, start.follows, start.record].filter(Boolean);
  const set = (more: Partial<AppStart>) => onChange({ ...at, definition: { ...at.definition, trigger: { ...start, ...more } } });
  return (
    <Card aria-label="When it starts"><Text as="h3" weight="semibold" style={{ margin: 0 }}>When it starts</Text>
      <Select aria-label="How it starts" value={start.kind} disabled={!edit} onChange={(_, d) => change({ do: 'trigger', kind: d.value })}>{STARTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select>
      {start.kind === 'file' && <div className={s.row}>
        <Field label="What happens"><Select value={start.event} disabled={!edit} onChange={(_, d) => set({ event: d.value })}>{['New file', 'Changed file', 'Renamed file', 'Deleted file'].map((x) => <option key={x}>{x}</option>)}</Select></Field>
        <Field label="Names that fit"><Input value={start.pattern} disabled={!edit} onChange={(_, d) => set({ pattern: d.value })} /></Field></div>}
      {start.kind === 'run' && <Field label="Only when the other app"><Select value={start.result} disabled={!edit} onChange={(_, d) => set({ result: d.value })}><option value="success">worked</option><option value="failure">failed</option><option value="any">ended, whatever came out</option></Select></Field>}
      {names.length > 0 && <FormFields inputs={at.definition.inputs.filter((i) => names.includes(i.name))} values={at.values} onChange={(values) => onChange({ ...at, values })} disabled={!edit} missing={new Set()} />}
      {start.kind === 'record' && <Soft>It starts once for each record, one after the other. A step that runs for “the record that starts the app” can use its values. Who sees the results of this app sees those values too.</Soft>}
      {start.kind === 'hook' && <Soft>After you approve it, make a key on the page of the app. Only a program that knows the key can start it, and it can hand over nothing.</Soft>}
    </Card>
  );
}

interface Tried { good: boolean; steps: { id: string; title: string; good: boolean; lines: string[] }[] }
export default function Steps({ project = '', definition, values, onChange, run, when, problems }: { project?: string; definition: Definition; values: Values; onChange: (p: Place) => void; run: Run | null; when: string; problems: string[] }) {
  const s = useStyles();
  const { act, may } = useStudio();
  const all = useData<Capability[]>('capabilities').data ?? [];
  const [picked, setPicked] = useState('');
  const [adding, setAdding] = useState(false);
  const [tried, setTried] = useState<{ step: string; found: Tried } | null>(null);
  const starts = useData<RecordStart[]>(definition.trigger.kind === 'record' ? 'record-starts' : null).data ?? [];
  const chosen = values[definition.trigger.record ?? ''] as RecordChoice | '' | undefined;
  const offered = chosen ? starts.find((r) => r.app === chosen.app && r.entity === chosen.entity)?.values : undefined;
  const event = (chosen && chosen.event) || 'added';
  const record = offered ? (event === 'low' ? offered.low : ['changed', 'field', 'state'].includes(event) ? offered.compared : offered.now) : [];
  const edit = may('edit');
  const at = { definition, values };
  const step = definition.steps.find((x) => x.id === picked);
  const capability = step && all.find((c) => c.id === step.capability);
  const change = (body: object) => act(async () => onChange(await post<Place>('draft/edit', { ...at, change: body, project })));
  const set = (id: string, more: Partial<AppStep>) => onChange({ ...at, definition: { ...definition, steps: definition.steps.map((x) => (x.id === id ? { ...x, ...more } : x)) } });
  /** What may come before a step: everything that does not itself wait for it. */
  const possible = (id: string) => definition.steps.filter((x) => x.id !== id && !before(definition.steps, x.id).some((y) => y.id === id));
  const join = (from: string, to: string) => { const x = definition.steps.find((y) => y.id === to); if (x && !x.after.includes(from) && possible(to).some((p) => p.id === from)) set(to, { after: [...x.after, from] }); };
  const part = (from: string, to: string) => { const x = definition.steps.find((y) => y.id === to); if (x) set(to, { after: x.after.filter((p) => p !== from), ...(x.over === from ? { over: '', most: 0 } : {}) }); };
  const add = (id: string) => {
    setAdding(false);
    const ends = definition.steps.filter((x) => !definition.steps.some((y) => y.after.includes(x.id))).map((x) => x.id);
    void change({ do: 'add', capability: id, after: step ? [step.id] : ends.slice(-1) });
  };
  const drawn = definition.steps.map((x) => {
    const c = all.find((y) => y.id === x.capability);
    const table = definition.inputs.find((i) => i.name === x.each);
    return { id: x.id, title: x.title || c?.title || x.capability, capability: x.capability, after: x.after, when: x.when, icon: c?.icon, sub: x.over === FROM_TRIGGER && definition.trigger.kind === 'record' ? `${c?.title ?? x.capability}, with the record that starts it` : x.over ? `${c?.title ?? x.capability}, for each one found, ${x.most} at most` : table ? `${c?.title ?? x.capability}, for each row of ${table.label}` : c?.summary ?? x.capability };
  });
  const fromRecord = (source: string) => source === FROM_TRIGGER && definition.trigger.kind === 'record';
  // In a workflow of n8n a run cannot go on from where it stopped, so trying again repeats every row, also those that worked.
  const inN8n = definition.steps.some((x) => all.find((c) => c.id === x.capability)?.runs_on === 'n8n');
  const givers = step ? before(definition.steps, step.id) : [];
  const files = givers.filter((g) => all.find((c) => c.id === g.capability)?.gives_files && !g.each);
  // Whether there were files can be asked only of steps that hand on files.
  const asked = !!step && step.after.length > 0 && step.after.every((p) => all.find((c) => c.id === definition.steps.find((x) => x.id === p)?.capability)?.gives_files);
  // A step can run for each file or row that one before it finds, unless it has a table of its own.
  const sources = !step || step.each || capability?.runs_on === 'n8n' || capability?.id === 'app.run' ? [] : [
    ...(definition.trigger.kind === 'record' ? [[FROM_TRIGGER, 'the record that starts the app'] as const] : []),
    ...(definition.trigger.kind === 'file' ? [[FROM_TRIGGER, 'each file that starts the app'] as const] : []),
    ...definition.steps.filter((g) => step.after.includes(g.id) && !g.each && rowNames(at, all, g.id).length > 0).map((g) => [g.id, `each ${findsFiles(at, all, g.id) ? 'file' : 'row'} of ${g.title || capabilityOf(at, all, g.id)?.title || g.id}`] as const),
  ];
  return (
    <div className={s.frame}>
      <div className={s.column}>
        <div className={s.row}>{edit && <Button icon={<AddRegular />} onClick={() => setAdding(true)}>{step ? 'Add a step after this one' : 'Add a step'}</Button>}
          <Soft>{edit ? 'Choose a step to change it. Draw a line from one step to another to connect them, double-click a line to remove it.' : 'You can look at the steps. Changing them needs another role.'}</Soft></div>
        <Suspense fallback={<Spinner />}><FlowPicture tall steps={drawn} run={run} when={when || STARTS.find(([k]) => k === definition.trigger.kind)?.[1] || ''} changes={edit ? { picked, pick: setPicked, join, part } : { picked, pick: setPicked, join: () => undefined, part: () => undefined }} /></Suspense>
        {/* The same choice without a mouse. */}
        <Field label="Step"><Select value={step?.id ?? ''} onChange={(_, d) => setPicked(d.value)}><option value="">Start of the app</option>{drawn.map((x) => <option key={x.id} value={x.id}>{x.title}</option>)}</Select></Field>
        {problems.map((p) => <MessageBar key={p} intent="warning" layout="multiline"><MessageBarBody>{p}</MessageBarBody></MessageBar>)}
      </div>
      {!step ? <Start at={at} edit={edit} onChange={onChange} change={(b) => void change(b)} /> : (
        <Card aria-label={`Step ${step.title || capability?.title || step.id}`}>
          <div className={s.row}><Icon name={capability?.icon ?? 'grid'} /><div style={{ flex: 1, minWidth: 140 }}><Text as="h3" weight="semibold" block style={{ margin: 0 }}>{capability?.title ?? step.capability}</Text><Soft>{step.id}</Soft></div>{capability && <Badge appearance="tint" color={capability.risk === 'Read only' ? 'success' : 'warning'}>{capability.risk}</Badge>}</div>
          {capability ? <Soft>{capability.access}</Soft> : <MessageBar intent="error"><MessageBarBody>What this step needs is not available now. Look at Extensions.</MessageBarBody></MessageBar>}
          <Field label="Name"><Input value={step.title} maxLength={60} disabled={!edit} placeholder={capability?.title} onChange={(_, d) => set(step.id, { title: d.value })} /></Field>
          <Field label="Comes after"><div>{possible(step.id).map((x) => <Checkbox key={x.id} label={x.title || all.find((c) => c.id === x.capability)?.title || x.id} disabled={!edit} checked={step.after.includes(x.id)} onChange={(_, d) => { if (d.checked) join(x.id, step.id); else part(x.id, step.id); }} />)}{possible(step.id).length === 0 && <Soft>It is the first step.</Soft>}</div></Field>
          {step.after.length > 0 && <Field label="Runs"><Select value={step.when} disabled={!edit} onChange={(_, d) => set(step.id, { when: d.value })}><option value="success">when the step before worked</option><option value="failure">when the step before failed</option><option value="always">always</option>{(asked || step.when === 'found') && <option value="found">when the step before found files</option>}{(asked || step.when === 'empty') && <option value="empty">when the step before found nothing</option>}</Select></Field>}
          {(sources.length > 0 || !!step.over) && <div className={s.row}>
            <Field label="Runs for" style={{ flex: 1, minWidth: 160 }}><Select value={step.over} disabled={!edit} onChange={(_, d) => set(step.id, { over: d.value, most: !d.value ? 0 : fromRecord(d.value) ? 1 : step.most > 1 ? step.most : 50, ...(d.value ? { files_from: '' } : capability?.needs_files ? { files_from: step.over } : {}) })}>
              <option value="">{capability?.needs_files ? 'all files at once' : 'everything once'}</option>{sources.map(([v, l]) => <option key={v} value={v}>{l}</option>)}{step.over && !sources.some(([v]) => v === step.over) && <option value={step.over}>a step that it no longer follows</option>}</Select></Field>
            {step.over && !fromRecord(step.over) && <Field label="At most"><SpinButton min={1} max={500} value={step.most} disabled={!edit} onChange={(_, d) => { const n = d.value ?? Number(d.displayValue); if (n >= 1 && n <= 500) set(step.id, { most: n }); }} style={{ width: 90 }} /></Field>}</div>}
          {step.over && !fromRecord(step.over) && <Soft>More than {step.most} are refused before the first one. {inN8n ? 'An app with a step in n8n runs as a whole: trying again repeats every one, also those that worked.' : 'Each has its own result, and trying again repeats only what did not work.'}</Soft>}
          {capability?.needs_files && !step.over && <Field label="Files from"><Select value={step.files_from} disabled={!edit} onChange={(_, d) => set(step.id, { files_from: d.value })}><option value="">Choose</option>{definition.trigger.kind === 'file' && definition.trigger.event !== 'Deleted file' && <option value={FROM_TRIGGER}>The files that start the app</option>}{files.map((g) => <option key={g.id} value={g.id}>{g.title || g.id}</option>)}</Select></Field>}
          {capability?.params.map((p) => <Mapping key={`${step.id}.${p.name}`} step={step} param={p} at={at} record={record} givers={givers} all={all} edit={edit} onSet={(v) => set(step.id, { params: { ...step.params, [p.name]: v } })} onAsk={() => void change({ do: 'ask', step: step.id, param: p.name })} onValues={(v) => onChange({ definition, values: v })} />)}
          {!!capability?.outputs.length && <Soft>Later steps can use: {capability.outputs.map((o) => `${o.label || o.name} [[${step.id}.${o.name}]]`).join(', ')}</Soft>}
          <div className={s.row}>
            <Field label="Longest time in seconds"><SpinButton min={5} max={14400} value={step.timeout} disabled={!edit} onChange={(_, d) => { const n = d.value ?? Number(d.displayValue); if (n >= 5 && n <= 14400) set(step.id, { timeout: n }); }} style={{ width: 120 }} /></Field>
            <Field label="Try again when it fails"><SpinButton min={0} max={5} value={step.retries} disabled={!edit} onChange={(_, d) => { const n = d.value ?? Number(d.displayValue); if (n >= 0 && n <= 5) set(step.id, { retries: n }); }} style={{ width: 90 }} /></Field>
          </div>
          <div className={s.row}>
            {may('edit') && <Button icon={<BeakerRegular />} onClick={() => void act(async () => setTried({ step: step.id, found: await post<Tried>('draft/try', { ...at, step: step.id }) }))}>Try this step without its effect</Button>}
            {edit && definition.steps.length > 1 && <Button icon={<DeleteRegular />} onClick={() => { void change({ do: 'remove', step: step.id }).then((ok) => { if (ok) setPicked(''); }); }}>Remove step</Button>}
          </div>
          {tried?.step === step.id && <div role="status"><StateMark group={tried.found.good ? 'good' : 'warning'} text={tried.found.good ? 'It can run. Nothing was changed.' : 'It would not run as it is. Nothing was changed.'} />{tried.found.steps.map((x) => <div key={x.id}><Text size={200} weight="semibold">{x.title}</Text>{x.lines.map((l, n) => <div key={n}><Soft>{l}</Soft></div>)}</div>)}</div>}
        </Card>
      )}
      {adding && <Offers all={all} onPick={add} onClose={() => setAdding(false)} />}
    </div>
  );
}
