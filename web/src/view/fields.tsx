/** One editor for each kind of setting. The kind decides everything, so a setting of a new extension needs no code here. */
import {
  Button, Checkbox, Combobox, Dialog, DialogActions, DialogBody, DialogContent, DialogSurface, DialogTitle, Field, Input, makeStyles, mergeClasses, Option, Select, SpinButton,
  Switch, Table, TableBody, TableCell, TableHeader, TableHeaderCell, TableRow, Text, Textarea, ToggleButton, tokens,
} from '@fluentui/react-components';
import { AddRegular, AppsRegular, ArrowUpRegular, BranchRegular, DeleteRegular, FolderOpenRegular, FolderRegular, FolderSearchRegular } from '@fluentui/react-icons';
import { useEffect, useState } from 'react';
import { get } from '../api';
import { Soft } from '../parts';
import { cronOf, DAYS, simple, type Simple } from '../schedule';
import { useData, useStudio } from '../studio';
import type { AppCard, Column, Input as InputSpec, Json, RecordStart, Schedule, Values } from '../types';

const useStyles = makeStyles({
  // As many fields beside each other as can be read well. Tables, schedules and long texts keep the whole line.
  fields: { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 340px), 1fr))', gap: '14px 20px', alignItems: 'start' },
  whole: { gridColumn: '1 / -1', minWidth: 0 },
  row: { display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' },
  // A week stays on one line. The days become narrower where there is less room.
  dayOn: { backgroundColor: tokens.colorBrandBackground2, color: tokens.colorBrandForeground2, border: `1px solid ${tokens.colorBrandStroke1}`, ':hover': { backgroundColor: tokens.colorBrandBackground2Hover, color: tokens.colorBrandForeground2Hover } },
  days: { display: 'grid', gridTemplateColumns: 'repeat(7, minmax(0, 64px))', gap: '6px', '& > button': { minWidth: 0, paddingLeft: '2px', paddingRight: '2px' } },
  grow: { flex: '1 1 160px', minWidth: 0 },
  list: { maxHeight: '340px', overflowY: 'auto', display: 'flex', flexDirection: 'column' },
  entry: { justifyContent: 'flex-start', fontWeight: tokens.fontWeightRegular },
  scroll: { overflowX: 'auto', containerType: 'inline-size' },
  // In a narrow panel two columns and the button to remove a row still fit.
  cell: { minWidth: '150px', verticalAlign: 'top', paddingTop: '6px', paddingBottom: '6px', '@container (max-width: 520px)': { minWidth: '84px', paddingLeft: '4px', paddingRight: '4px' }, '& .fui-Input': { width: '100%', minWidth: 0 }, '& .fui-Input__input': { minWidth: 0, width: '100%' } },
  folder: { minWidth: '260px', '@container (max-width: 520px)': { minWidth: '120px' } },
  // Where the columns do not fit beside each other, a row is a small form: its fields below each other, each with its name.
  block: { '@container (max-width: 430px)': { display: 'block' } },
  gone: { '@container (max-width: 430px)': { display: 'none' } },
  form: { '@container (max-width: 430px)': { display: 'grid', gridTemplateColumns: '1fr auto', alignItems: 'center', paddingBottom: '8px' } },
  line: { '@container (max-width: 430px)': { display: 'block', gridColumnStart: 1, gridColumnEnd: 3, height: 'auto' } },
  first: { '@container (max-width: 430px)': { display: 'flex', alignItems: 'center', gridRowStart: 1, gridColumnStart: 1 } },
  last: { '@container (max-width: 430px)': { display: 'flex', alignItems: 'center', gridRowStart: 1, gridColumnStart: 2 } },
  name: { display: 'none', '@container (max-width: 430px)': { display: 'block', paddingBottom: '2px' } },
});

interface Place { path: string; parent: string | null; entries: { path: string; name: string; folder: boolean; repository: boolean }[] }

/** Looks through the folders of the computer where the automation runs. A browser itself cannot tell paths. */
export function PlaceDialog({ kind, start, onPick, onClose }: { kind: 'folder' | 'app'; start: string; onPick: (path: string) => void; onClose: () => void }) {
  const s = useStyles();
  const [path, setPath] = useState(kind === 'folder' ? start : '');
  const { data, problem } = useData<Place>(`places?kind=${kind}&path=${encodeURIComponent(path)}`);
  const programs = useData<{ path: string; name: string }[]>(kind === 'app' ? 'programs' : null);
  const [find, setFind] = useState('');
  const known = (programs.data ?? []).filter((p) => p.name.toLowerCase().includes(find.toLowerCase()));
  return (
    <Dialog open onOpenChange={(_, d) => { if (!d.open) onClose(); }}>
      <DialogSurface>
        <DialogBody>
          <DialogTitle>{kind === 'folder' ? 'Choose a folder' : 'Choose an application'}</DialogTitle>
          <DialogContent>
            {kind === 'app' && path === '' && (
              <>
                <Input value={find} onChange={(_, d) => setFind(d.value)} placeholder="Search installed applications" aria-label="Search installed applications" style={{ width: '100%' }} />
                <div className={s.list}>
                  {known.map((p) => <Button key={p.path} appearance="subtle" className={s.entry} icon={<AppsRegular />} onClick={() => onPick(p.path)}>{p.name}</Button>)}
                </div>
                <Text weight="semibold">Or look in a folder</Text>
              </>
            )}
            <div className={s.row}>
              <Button size="small" icon={<ArrowUpRegular />} disabled={!path} onClick={() => setPath(data?.parent ?? '')} aria-label="Up one folder" />
              <Text>{path || 'This computer'}</Text>
            </div>
            {problem && <Text role="alert">{problem} <Button size="small" onClick={() => setPath('')}>Start again</Button></Text>}
            <div className={s.list}>
              {data?.entries.map((e) => (
                <Button key={e.path} appearance="subtle" className={s.entry} icon={e.repository ? <BranchRegular /> : e.folder ? <FolderRegular /> : <AppsRegular />}
                  onClick={() => (e.folder ? setPath(e.path) : onPick(e.path))}>{e.name}{e.repository ? ' (repository)' : ''}</Button>
              ))}
              {data?.entries.length === 0 && <Soft>No folders here.</Soft>}
            </div>
          </DialogContent>
          <DialogActions>
            <Button onClick={onClose}>Cancel</Button>
            {kind === 'folder' && <Button appearance="primary" disabled={!path || !!problem} onClick={() => onPick(path)}>Use this folder</Button>}
          </DialogActions>
        </DialogBody>
      </DialogSurface>
    </Dialog>
  );
}

function BranchBox({ value, folder, label, remote, onChange, disabled }: { value: string; folder: string; label: string; remote: boolean; onChange: (v: string) => void; disabled?: boolean }) {
  const { may } = useStudio();
  const { data } = useData<{ branches: string[]; remote: string[] }>(/^([a-z]:|\/|\\\\)/i.test(folder) && may('computer') ? `branches?path=${encodeURIComponent(folder)}` : null);
  const known = (remote ? data?.remote : data?.branches) ?? [];
  return (
    <Combobox freeform aria-label={label} disabled={disabled} value={value} selectedOptions={[value]} style={{ minWidth: 130, width: '100%' }} input={{ style: { minWidth: 0, width: '100%' } }}
      onChange={(e) => onChange(e.target.value)} onOptionSelect={(_, d) => onChange(d.optionValue ?? '')}>
      {known.filter((b) => b.includes(value) || known.includes(value)).map((b) => <Option key={b}>{b}</Option>)}
    </Combobox>
  );
}

/** Another app of this workspace that has run or can run. */
function AppChoice({ value, label, onChange, disabled }: { value: string; label: string; onChange: (v: string) => void; disabled?: boolean }) {
  const { data } = useData<AppCard[]>('apps');
  const all = (data ?? []).filter((a) => a.workflow_id && (!a.archived || a.workflow_id === value));
  return <Select value={value} aria-label={label} disabled={disabled} onChange={(_, d) => onChange(d.value)}><option value="">Choose an app</option>{all.map((a) => <option key={a.id} value={a.workflow_id}>{a.name}</option>)}</Select>;
}

/** Which records start the app: new ones of a kind, or those that reach a state. The value is app/kind/state. */
function RecordChoice({ value, label, onChange, disabled }: { value: string; label: string; onChange: (v: string) => void; disabled?: boolean }) {
  const { data } = useData<RecordStart[]>('record-starts');
  const all = (data ?? []).map((r) => ({ app: r.app, name: r.name, choices: [
    [`${r.app}/${r.entity}/`, `New ${r.label.toLowerCase()}`], ...r.states.map((s) => [`${r.app}/${r.entity}/${s.name}`, `${r.label} is “${s.label}”`]),
  ] as [string, string][] }));
  const apps = [...new Map(all.map((r) => [r.app, r.name]))];
  const gone = !!value && !!data && !all.some((r) => r.choices.some(([v]) => v === value));
  return (
    <>
      <Select value={value} aria-label={label} disabled={disabled} onChange={(_, d) => onChange(d.value)}>
        <option value="">Choose what happens</option>
        {gone && <option value={value}>Something that is no longer there</option>}
        {apps.map(([id, name]) => <optgroup key={id} label={name}>{all.filter((r) => r.app === id).flatMap((r) => r.choices).map(([v, l]) => <option key={v} value={v}>{l}</option>)}</optgroup>)}
      </Select>
      {data?.length === 0 && <Soft>No app here keeps records yet.</Soft>}
    </>
  );
}

/** The control alone, for a form or a cell of a table. folder is the folder of the same row or form. */
export function Editor({ spec, value, folder, onChange, disabled }: { spec: Column; value: Json; folder: string; onChange: (v: Json) => void; disabled?: boolean }) {
  const s = useStyles();
  const { may } = useStudio();
  const [picking, setPicking] = useState(false);
  const text = typeof value === 'string' ? value : value === null ? '' : String(value);
  switch (spec.kind) {
    case 'flag':
      return <Switch checked={value === true} disabled={disabled} onChange={(_, d) => onChange(d.checked)} aria-label={spec.label} />;
    case 'number':
      return (
        <SpinButton value={typeof value === 'number' ? value : 0} min={spec.low} max={spec.high} disabled={disabled} aria-label={spec.label} style={{ width: 130 }}
          onChange={(_, d) => { const n = d.value ?? Number(d.displayValue); if (Number.isInteger(n)) onChange(Math.min(spec.high, Math.max(spec.low, n))); }} />
      );
    case 'choice':
      return <Select value={text} disabled={disabled} onChange={(_, d) => onChange(d.value)} aria-label={spec.label}>{spec.options.map((o) => <option key={o}>{o}</option>)}</Select>;
    case 'long_text':
    case 'code':
      return <Textarea value={text} disabled={disabled} rows={4} resize="vertical" onChange={(_, d) => onChange(d.value)} aria-label={spec.label} style={{ width: '100%' }} />;
    case 'automation':
      return <AppChoice value={text} label={spec.label} onChange={onChange} disabled={disabled} />;
    case 'record':
      return <RecordChoice value={text} label={spec.label} onChange={onChange} disabled={disabled} />;
    case 'branch':
      return <BranchBox value={text} folder={folder} label={spec.label} remote={/from|with|source/i.test(spec.label + spec.name)} onChange={onChange} disabled={disabled} />;
    case 'folder':
    case 'app':
    case 'program':
      return (
        <>
          <Input value={text} disabled={disabled} onChange={(_, d) => onChange(d.value)} aria-label={spec.label} style={{ width: '100%' }} title={text}
            // The end of a path tells folders apart, so that is what stays visible.
            input={{ ref: (el) => { if (el && el !== document.activeElement) el.scrollLeft = el.scrollWidth; }, onBlur: (e) => { e.currentTarget.scrollLeft = e.currentTarget.scrollWidth; } }}
            contentAfter={may('computer') && !disabled
              ? <Button size="small" appearance="transparent" icon={<FolderOpenRegular />} aria-label={`Browse for ${spec.label}`} onClick={() => setPicking(true)} /> : undefined} />
          {picking && <PlaceDialog kind={spec.kind === 'folder' ? 'folder' : 'app'} start={text} onClose={() => setPicking(false)} onPick={(p) => { onChange(p); setPicking(false); }} />}
        </>
      );
    default:
      return <Input className={s.grow} type={spec.kind === 'url' ? 'url' : 'text'} value={text} disabled={disabled} onChange={(_, d) => onChange(d.value)} aria-label={spec.label} style={{ width: '100%' }} />;
  }
}

type Row = Record<string, Json>;
interface Repository { path: string; name: string; current: string; branches: string[]; remote: string[] }

function FindRepositories({ spec, onAdd, onClose }: { spec: InputSpec; onAdd: (rows: Row[]) => void; onClose: () => void }) {
  const s = useStyles();
  const [root, setRoot] = useState('');
  const [found, setFound] = useState<Repository[] | null>(null);
  const [chosen, setChosen] = useState<Set<string>>(new Set());
  const { act } = useStudio();
  useEffect(() => {
    if (!root) return;
    let current = true;
    void act(async () => {
      const all = await get<Repository[]>(`repositories?path=${encodeURIComponent(root)}`);
      if (current) { setFound(all); setChosen(new Set(all.map((r) => r.path))); }
    });
    return () => { current = false; };
  }, [root, act]);
  if (!root) return <PlaceDialog kind="folder" start="" onClose={onClose} onPick={setRoot} />;
  const folder = spec.columns.find((c) => c.kind === 'folder')?.name ?? '';
  const target = spec.columns.find((c) => c.kind === 'branch' && c.required && !c.default)?.name;
  return (
    <Dialog open onOpenChange={(_, d) => { if (!d.open) onClose(); }}>
      <DialogSurface>
        <DialogBody>
          <DialogTitle>Repositories in {root}</DialogTitle>
          <DialogContent>
            {found === null ? <Text>Looking…</Text> : found.length === 0 ? <Text>There is no repository in this folder.</Text> : (
              <div className={s.list}>
                {found.map((r) => (
                  <Checkbox key={r.path} label={`${r.name}, on ${r.current || 'no branch'}`} checked={chosen.has(r.path)}
                    onChange={(_, d) => setChosen((old) => { const next = new Set(old); if (d.checked) next.add(r.path); else next.delete(r.path); return next; })} />
                ))}
              </div>
            )}
          </DialogContent>
          <DialogActions>
            <Button onClick={onClose}>Cancel</Button>
            <Button appearance="primary" disabled={!chosen.size} onClick={() => onAdd((found ?? []).filter((r) => chosen.has(r.path)).map((r) => ({ [folder]: r.path, ...(target ? { [target]: r.current } : {}) })))}>
              Use {chosen.size} {chosen.size === 1 ? 'repository' : 'repositories'}
            </Button>
          </DialogActions>
        </DialogBody>
      </DialogSurface>
    </Dialog>
  );
}

export function TableEditor({ spec, value, onChange, disabled }: { spec: InputSpec; value: Row[]; onChange: (v: Row[]) => void; disabled?: boolean }) {
  const s = useStyles();
  const { may } = useStudio();
  const [finding, setFinding] = useState(false);
  const blank = (): Row => ({ on: true, ...Object.fromEntries(spec.columns.map((c) => [c.name, c.default])) });
  const set = (n: number, change: Row) => onChange(value.map((r, i) => (i === n ? { ...r, ...change } : r)));
  const folder = spec.columns.find((c) => c.kind === 'folder');
  const repositories = folder && spec.columns.some((c) => c.kind === 'branch') || (folder && /repositor/i.test(folder.label));
  const empty = (r: Row) => folder ? !r[folder.name] : false;
  return (
    <>
      <div className={s.scroll}>
        <Table size="small" role="table" className={s.block} aria-label={spec.label} style={{ tableLayout: 'auto' }}>
          <TableHeader className={s.gone}><TableRow>
            <TableHeaderCell style={{ width: 52 }}>Use</TableHeaderCell>
            {spec.columns.map((c) => <TableHeaderCell key={c.name}>{c.label}{c.required ? ' *' : ''}</TableHeaderCell>)}
            <TableHeaderCell style={{ width: 44 }} aria-label="Remove" />
          </TableRow></TableHeader>
          <TableBody role="rowgroup" className={s.block}>
            {value.map((row, n) => (
              <TableRow key={n} role="row" className={s.form}>
                <TableCell role="cell" className={s.first}><Checkbox checked={row.on !== false} disabled={disabled} onChange={(_, d) => set(n, { on: d.checked === true })} aria-label={`Use row ${n + 1}`} /><span aria-hidden className={s.name}>Use</span></TableCell>
                {spec.columns.map((c) => (
                  <TableCell key={c.name} role="cell" className={mergeClasses(s.cell, s.line, (c.kind === 'folder' || c.kind === 'url' || c.kind === 'app') && s.folder)}>
                    <span aria-hidden className={s.name}>{c.label}{c.required ? ' *' : ''}</span>
                    <Editor spec={{ ...c, label: `${c.label}, row ${n + 1}` }} value={row[c.name] ?? c.default} folder={folder ? String(row[folder.name] ?? '') : ''} disabled={disabled} onChange={(v) => set(n, { [c.name]: v })} />
                  </TableCell>
                ))}
                <TableCell role="cell" className={s.last}><Button size="small" appearance="subtle" icon={<DeleteRegular />} disabled={disabled} aria-label={`Remove row ${n + 1}`} onClick={() => onChange(value.filter((_, i) => i !== n))} /></TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      {!disabled && (
        <div className={s.row}>
          <Button size="small" icon={<AddRegular />} onClick={() => onChange([...value, blank()])}>Add row</Button>
          {repositories && may('computer') && <Button size="small" icon={<FolderSearchRegular />} onClick={() => setFinding(true)}>Find repositories</Button>}
        </div>
      )}
      {finding && <FindRepositories spec={spec} onClose={() => setFinding(false)} onAdd={(rows) => { onChange([...value.filter((r) => !empty(r)), ...rows.map((r) => ({ ...blank(), ...r }))]); setFinding(false); }} />}
    </>
  );
}

export function ScheduleEditor({ value, onChange, disabled }: { value: Schedule; onChange: (v: Schedule) => void; disabled?: boolean }) {
  const s = useStyles();
  const found = simple(value.cron);
  const [own, setOwn] = useState(found === null);
  const set = (change: Partial<Simple>) => onChange({ ...value, cron: cronOf({ ...(found ?? { how: 'days', every: 1, time: '09:00', days: [] }), ...change }) });
  const how = own || !found ? 'own' : found.how;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      <Switch checked={value.on} disabled={disabled} label="Run on a schedule" onChange={(_, d) => onChange({ ...value, on: d.checked })} />
      {value.on && (
        <>
          <div className={s.row}>
            <Select aria-label="How often" value={how} disabled={disabled} onChange={(_, d) => {
              setOwn(d.value === 'own');
              if (d.value !== 'own') set({ how: d.value as Simple['how'], every: d.value === 'minutes' ? 5 : 1 });
            }}>
              <option value="days">On days</option><option value="hours">Every few hours</option><option value="minutes">Every few minutes</option><option value="own">Cron expression</option>
            </Select>
            {how === 'days' && <Input type="time" aria-label="Time" disabled={disabled} value={found?.time ?? '09:00'} onChange={(_, d) => { if (d.value) set({ time: d.value }); }} />}
            {(how === 'minutes' || how === 'hours') && (
              <SpinButton aria-label={how === 'minutes' ? 'Minutes' : 'Hours'} disabled={disabled} min={1} max={how === 'minutes' ? 59 : 23} value={found?.every ?? 1} style={{ width: 90 }} onChange={(_, d) => { const n = d.value ?? Number(d.displayValue); if (n >= 1 && Number.isInteger(n)) set({ every: n }); }} />
            )}
            {how === 'own' && <Input aria-label="Cron expression" disabled={disabled} value={value.cron} onChange={(_, d) => onChange({ ...value, cron: d.value })} />}
          </div>
          {how === 'days' && (
            <div className={s.days} role="group" aria-label="Days">
              {DAYS.map((name, d) => {
                const every = found?.days.length === 0;
                const on = every || (found?.days.includes(d) ?? false);
                return <ToggleButton key={name} size="small" className={on ? s.dayOn : undefined} disabled={disabled} checked={on} onClick={() => {
                  const now = every ? [0, 1, 2, 3, 4, 5, 6] : (found?.days ?? []);
                  const next = on ? now.filter((x) => x !== d) : [...now, d];
                  if (next.length) set({ days: next });
                }}>{name}</ToggleButton>;
              })}
            </div>
          )}
          <Checkbox label="Run once afterwards when the computer was off" disabled={disabled} checked={value.missed === 'run_once'} onChange={(_, d) => onChange({ ...value, missed: d.checked ? 'run_once' : 'skip' })} />
        </>
      )}
    </div>
  );
}

export function FormFields({ inputs, values, onChange, disabled, missing }: { inputs: InputSpec[]; values: Values; onChange: (v: Values) => void; disabled?: boolean; missing: Set<string> }) {
  const s = useStyles();
  const folder = inputs.find((i) => i.kind === 'folder');
  return (
    <div className={s.fields}>
      {inputs.filter((i) => !i.show_if || values[i.show_if.input] === i.show_if.equals).map((spec) => {
        const value = values[spec.name] ?? spec.default;
        const set = (v: Json) => onChange({ ...values, [spec.name]: v });
        if (spec.kind === 'table') return <div key={spec.name} className={s.whole}><TableEditor spec={spec} value={Array.isArray(value) ? (value as Row[]) : []} onChange={set} disabled={disabled} /></div>;
        if (spec.kind === 'schedule') return <div key={spec.name} className={s.whole}><ScheduleEditor value={(value as unknown as Schedule) || { on: false, cron: '0 9 * * *', zone: '', missed: 'run_once' }} onChange={(v) => set(v as unknown as Json)} disabled={disabled} /></div>;
        return (
          <Field key={spec.name} className={spec.kind === 'long_text' || spec.kind === 'code' ? s.whole : undefined} label={spec.label} required={spec.required} hint={spec.help || undefined} validationState={missing.has(spec.name) ? 'warning' : 'none'} validationMessage={missing.has(spec.name) ? 'Still missing' : undefined}>
            <Editor spec={spec} value={value} folder={folder ? String(values[folder.name] ?? '') : ''} onChange={set} disabled={disabled} />
          </Field>
        );
      })}
    </div>
  );
}
