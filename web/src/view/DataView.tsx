/** The working screens of an app that keeps records. Everything comes from its definition, and the server decides what is allowed. */
import {
  Button, Card, Checkbox, Dialog, DialogActions, DialogBody, DialogContent, DialogSurface, DialogTitle, Field, Input, makeStyles, Menu, MenuItem, MenuList,
  MenuPopover, MenuTrigger, mergeClasses, MessageBar, MessageBarBody, Select, Tab, TableCell, TableRow, TabList, Text, Textarea, tokens, Tooltip, useRestoreFocusTarget,
} from '@fluentui/react-components';
import { AddRegular, ArrowDownloadRegular, ArrowUploadRegular, AttachRegular, BotSparkleFilled, BotSparkleRegular, DeleteRegular, EditRegular, HistoryRegular, MoreHorizontalRegular } from '@fluentui/react-icons';
import { useRef, useState } from 'react';
import { call, post, put } from '../api';
import { useAsked } from '../asked';
import { ASSISTANT } from '../brand';
import { ago, Ask, Loading, Soft } from '../parts';
import { Find, Grid } from '../layout';
import { PHONE, useMedia } from '../media';
import { useData, useStudio } from '../studio';
import type { DataField, DataInfo, DataRow, DataRows, Json, Values } from '../types';
import { RecordFiles } from './RecordFiles';

type Entity = DataInfo['entities'][number];
const useStyles = makeStyles({
  all: { display: 'flex', flexDirection: 'column', gap: '12px', minWidth: 0 },
  row: { display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' },
  tabs: { overflowX: 'auto' },
  tiles: { display: 'flex', flexWrap: 'wrap', gap: '12px' },
  tile: { flex: '1 1 150px', maxWidth: '260px', padding: '12px 16px' },
  big: { fontSize: tokens.fontSizeHero700, lineHeight: tokens.lineHeightHero700, fontWeight: tokens.fontWeightSemibold },
  cell: { minWidth: '90px', maxWidth: '320px', whiteSpace: 'pre-wrap', overflowWrap: 'break-word', paddingRight: '12px' },
  // On a phone a record is a card: its name, its values below each other, and what can be done with it.
  card: { gap: '8px' },
  chosen: { backgroundColor: tokens.colorBrandBackground2 },
  values: { display: 'grid', gridTemplateColumns: 'minmax(90px, 2fr) 3fr', gap: '4px 12px', margin: 0, '& dt': { color: tokens.colorNeutralForeground3 }, '& dd': { margin: 0, overflowWrap: 'anywhere' } },
  form: { display: 'flex', flexDirection: 'column', gap: '10px' },
  bar: { height: '10px', borderRadius: tokens.borderRadiusSmall, backgroundColor: tokens.colorBrandBackground, minWidth: '2px' },
});

/** A date as people write it where they are. */
const day = (iso: string) => (/^\d{4}-\d\d-\d\d$/.test(iso) ? new Date(`${iso}T00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : iso);

function One({ field, value, options, people, onChange }: { field: DataField; value: Json; options: { id: string; title: string }[]; people: DataInfo['people']; onChange: (v: Json) => void }) {
  const text = value === null || value === undefined ? '' : String(value);
  if (field.kind === 'flag') return <Checkbox label={field.label} checked={value === true} onChange={(_, d) => onChange(d.checked === true)} />;
  const choices = field.kind === 'choice' ? (field.options ?? []).map((o) => ({ id: o, title: o })) : field.kind === 'link' ? options : field.kind === 'person' ? people.map((p) => ({ id: p.id, title: p.name })) : null;
  return (
    <Field label={field.label} required={field.required} hint={field.help || undefined}>
      {choices ? <Select value={text} onChange={(_, d) => onChange(d.value)}><option value="">{field.required ? 'Choose' : 'None'}</option>{choices.map((c) => <option key={c.id} value={c.id}>{c.title}</option>)}</Select>
        : field.kind === 'long_text' ? <Textarea value={text} onChange={(_, d) => onChange(d.value)} />
          : <Input value={text} type={field.kind === 'date' ? 'date' : 'text'} inputMode={field.kind === 'number' ? 'decimal' : undefined} onChange={(_, d) => onChange(d.value)} />}
    </Field>
  );
}

function Form({ app, entity, row, options, people, onClose }: { app: string; entity: Entity; row: DataRow | null; options: DataRows['options']; people: DataInfo['people']; onClose: (saved: boolean) => void }) {
  const s = useStyles();
  const entered = entity.fields.filter((f) => !f.calculated);
  const [values, setValues] = useState<Values>(() => Object.fromEntries(entered.map((f) => [f.name, row ? row.values[f.name] ?? (f.kind === 'flag' ? false : '') : f.default ?? (f.kind === 'flag' ? false : '')])));
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true); setProblem('');
    // What was not touched is not sent, so that the server can fill in what the person may only have as their own.
    const given = Object.fromEntries(Object.entries(values).filter(([k, v]) => (row ? v !== (row.values[k] ?? (typeof v === 'boolean' ? false : '')) : v !== '')));
    try {
      if (row) await put(`apps/${encodeURIComponent(app)}/data/${encodeURIComponent(entity.name)}/${encodeURIComponent(row.id)}`, { values: given, revision: row.revision });
      else await post(`apps/${app}/data/${entity.name}`, { values: given });
      onClose(true);
    } catch (e) { setProblem(e instanceof Error ? e.message : 'This did not work.'); setBusy(false); }
  };
  return (
    <Dialog open onOpenChange={(_, d) => { if (!d.open) onClose(false); }}>
      <DialogSurface>
        <form onSubmit={(e) => { e.preventDefault(); void save(); }}>
          <DialogBody>
            <DialogTitle>{row ? `Change ${entity.label.toLowerCase()}` : `New ${entity.label.toLowerCase()}`}</DialogTitle>
            <DialogContent className={s.form}>
              {problem && <MessageBar intent="error" layout="multiline"><MessageBarBody>{problem}</MessageBarBody></MessageBar>}
              {entered.map((f) => <One key={f.name} field={f} value={values[f.name] ?? ''} options={options[f.name] ?? []} people={people} onChange={(v) => setValues((old) => ({ ...old, [f.name]: v }))} />)}
            </DialogContent>
            <DialogActions><Button onClick={() => onClose(false)}>Cancel</Button><Button appearance="primary" type="submit" disabled={busy}>Save</Button></DialogActions>
          </DialogBody>
        </form>
      </DialogSurface>
    </Dialog>
  );
}

function History({ app, row, onClose }: { app: string; row: DataRow; onClose: () => void }) {
  const { data } = useData<{ at: number; by: string; action: string; changes: Record<string, unknown> }[]>(`apps/${encodeURIComponent(app)}/records/${encodeURIComponent(row.id)}/history`);
  return (
    <Ask open title="History" yes="Close" onNo={onClose} onYes={onClose}>
      {!data ? <Loading /> : <ul>{data.map((h, n) => <li key={n}>{h.by}: {h.action}, {ago(h.at)}{Object.keys(h.changes).length > 0 && h.action !== 'created' ? ` (${Object.keys(h.changes).join(', ')})` : ''}</li>)}</ul>}
    </Ask>
  );
}

function Records({ app, entity, people, archived, changed }: { app: string; entity: Entity; people: DataInfo['people']; archived: boolean; changed: () => void }) {
  const s = useStyles();
  const { act, tell, may } = useStudio();
  const { record: asked, ask } = useAsked();
  const [find, setFind] = useState('');
  const [state, setState] = useState('');
  const [sort, setSort] = useState<{ by: string; desc: boolean }>({ by: '', desc: false });
  const [form, setForm] = useState<{ row: DataRow | null } | null>(null);
  const [gone, setGone] = useState<DataRow | null>(null);
  const [past, setPast] = useState<DataRow | null>(null);
  const [filesOf, setFilesOf] = useState<DataRow | null>(null);
  const [filesOpen, setFilesOpen] = useState(false);
  const [wrong, setWrong] = useState<string[]>([]);
  const picker = useRef<HTMLInputElement>(null);
  const query = new URLSearchParams({ q: find, sort: sort.by, desc: String(sort.desc), ...(state ? { 'f.status': state } : {}) });
  const { data: fresh, problem, again } = useData<DataRows>(`apps/${app}/data/${entity.name}?${query.toString()}`);
  // What was there stays until the answer comes. Otherwise the focus would fall out of the table when somebody sorts it.
  const [last, setLast] = useState<DataRows | null>(null);
  if (fresh && fresh !== last) setLast(fresh);
  const data = fresh ?? (problem ? null : last);
  const after = () => { again(); changed(); };
  // A calculated title only repeats the other columns.
  const shown = entity.fields.filter((f) => f.kind !== 'long_text' && !(f.calculated && f.name === entity.title)).slice(0, 8);
  const head = (key: string, label: string) => ({ label, sorted: sort.by === key ? (sort.desc ? 'descending' as const : 'ascending' as const) : undefined, onSort: () => setSort({ by: key, desc: sort.by === key && !sort.desc }) });
  const phone = useMedia(PHONE);
  // The keyboard comes back to the button that opened the files.
  const back = useRestoreFocusTarget();
  const text = (r: DataRow, f: DataField) => (f.kind === 'date' ? day(r.texts[f.name] ?? '') : r.texts[f.name]);
  // A title that is made of values has its dates like the values below it.
  const title = (r: DataRow) => (r.texts[entity.title] || entity.label).replace(/\d{4}-\d\d-\d\d/g, day);
  const moves = (r: DataRow) => !archived && r.moves.map((m) => <Button key={m.name} size="small" onClick={() => void act(() => post(`apps/${encodeURIComponent(app)}/data/${encodeURIComponent(entity.name)}/${encodeURIComponent(r.id)}/move`, { move: m.name, revision: r.revision }), `${m.label}: done.`).then(after)}>{m.label}</Button>);
  const others = (r: DataRow) => [
    ...(!archived && r.edit ? [{ name: 'Change', icon: <EditRegular />, go: () => setForm({ row: r }) }] : []),
    ...(may('edit') ? [{ name: `Ask ${ASSISTANT} about this`, icon: asked?.id === r.id ? <BotSparkleFilled /> : <BotSparkleRegular />, on: asked?.id === r.id, go: () => ask(asked?.id === r.id ? null : { app, id: r.id, title: `${entity.label} “${r.texts[entity.title] || 'no name'}”` }) }] : []),
    ...(r.files || (!archived && r.edit) ? [{ name: r.files ? `Files (${r.files})` : 'Files', id: 'files', icon: <AttachRegular />, go: () => { setFilesOf(r); setFilesOpen(true); } }] : []),
    { name: 'History', icon: <HistoryRegular />, go: () => setPast(r) },
    ...(!archived && r.delete ? [{ name: 'Delete', icon: <DeleteRegular />, go: () => setGone(r) }] : []),
  ];
  const load = (file: File) => void act(async () => {
    const answer = await call<{ added: number; problems: string[] }>('POST', `apps/${app}/import/${entity.name}`, file);
    setWrong(answer.problems);
    if (!answer.problems.length) { tell(`${answer.added} added.`, 'success'); after(); }
  });
  return (
    <div className={s.all}>
      <div className={s.row}>
        {entity.can.create && !archived && <Button appearance="primary" icon={<AddRegular />} onClick={() => setForm({ row: null })}>New {entity.label.toLowerCase()}</Button>}
        <Find value={find} onFind={setFind} label={`Search ${entity.plural.toLowerCase()}`} placeholder="Search" />
        {entity.flow && <Select value={state} onChange={(_, d) => setState(d.value)} aria-label="Status"><option value="">Every status</option>{entity.flow.states.map((x) => <option key={x.name} value={x.name}>{x.label}</option>)}</Select>}
        {phone && <Select aria-label="Sort by" value={sort.by ? `${sort.by} ${sort.desc}` : ''} onChange={(_, d) => { const [by = '', desc] = d.value.split(' '); setSort({ by, desc: desc === 'true' }); }}>
          <option value="">Not sorted</option>{[...shown.map((f) => [f.name, f.label]), ...(entity.flow ? [['status', 'Status']] : [])].flatMap(([k, label]) => [<option key={`${k} false`} value={`${k} false`}>{label} ↑</option>, <option key={`${k} true`} value={`${k} true`}>{label} ↓</option>])}</Select>}
        <span style={{ flex: 1 }} />
        {entity.can.create && !archived && <><input ref={picker} type="file" hidden accept=".csv,.xlsx" onChange={(e) => { const f = e.target.files?.[0]; if (f) load(f); e.target.value = ''; }} />
          <Button size="small" icon={<ArrowUploadRegular />} onClick={() => picker.current?.click()}>Import</Button></>}
        <Button size="small" as="a" icon={<ArrowDownloadRegular />} href={`/api/apps/${app}/export/${entity.name}?kind=csv`} download>CSV</Button>
        <Button size="small" as="a" icon={<ArrowDownloadRegular />} href={`/api/apps/${app}/export/${entity.name}?kind=xlsx`} download>Excel</Button>
      </div>
      {wrong.length > 0 && <MessageBar intent="error" layout="multiline"><MessageBarBody>Nothing was added. {wrong.map((w) => <div key={w}>{w}</div>)}</MessageBarBody></MessageBar>}
      {problem && <MessageBar intent="error"><MessageBarBody>{problem}</MessageBarBody></MessageBar>}
      {!data ? <Loading /> : data.rows.length === 0 ? <Soft>{find || state ? 'Nothing fits.' : `No ${entity.plural.toLowerCase()} yet.`}</Soft> : (
        phone ? data.rows.map((r) => (
          <Card key={r.id} role="group" aria-label={title(r)} aria-current={asked?.id === r.id ? 'true' : undefined} className={mergeClasses(s.card, asked?.id === r.id && s.chosen)}>
            <div className={s.row}><Text weight="semibold" style={{ flex: 1, minWidth: 0, overflowWrap: 'anywhere' }}>{title(r)}</Text>{entity.flow && <Text>{r.state}</Text>}
              <Menu><MenuTrigger disableButtonEnhancement><Button size="small" appearance="subtle" icon={<MoreHorizontalRegular />} aria-label={`More for ${title(r)}`} /></MenuTrigger>
                <MenuPopover><MenuList>{others(r).map((o) => <MenuItem key={o.name} icon={o.icon} onClick={o.go}>{o.on ? 'Stop asking about this record' : o.name}</MenuItem>)}</MenuList></MenuPopover></Menu></div>
            <dl className={s.values}>{shown.filter((f) => f.name !== entity.title && r.texts[f.name]).map((f) => <div key={f.name} style={{ display: 'contents' }}><dt>{f.label}</dt><dd>{text(r, f)}</dd></div>)}</dl>
            {!archived && r.moves.length > 0 && <div className={s.row}>{moves(r)}</div>}
          </Card>
        )) : <Grid wide label={entity.plural} head={[...shown.map((f) => head(f.name, f.label)), ...(entity.flow ? [head('status', 'Status')] : []), 'Actions']}>
          {data.rows.map((r) => (
            <TableRow key={r.id} appearance={asked?.id === r.id ? 'brand' : 'none'}>
              {shown.map((f) => <TableCell key={f.name} className={s.cell}>{text(r, f)}</TableCell>)}
              {entity.flow && <TableCell>{r.state}</TableCell>}
              <TableCell><div className={s.row}>
                {moves(r)}
                {others(r).map((o) => <Tooltip key={'id' in o ? o.id : o.name} content={o.name} relationship="label"><Button size="small" appearance="subtle" aria-pressed={o.on} icon={o.icon} onClick={o.go} {...('id' in o ? back : {})} /></Tooltip>)}
              </div></TableCell>
            </TableRow>
          ))}
        </Grid>
      )}
      {data && data.total > data.rows.length && <Soft>{data.rows.length} of {data.total} are shown. Search to find the others.</Soft>}
      {form && data && <Form app={app} entity={entity} row={form.row} options={data.options} people={people} onClose={(saved) => { setForm(null); if (saved) after(); }} />}
      {past && <History app={app} row={past} onClose={() => setPast(null)} />}
      {filesOf && <RecordFiles key={filesOf.id} open={filesOpen} app={app} entity={entity.name} record={filesOf.id} title={title(filesOf)} archived={archived} onChanged={after} onClose={() => setFilesOpen(false)} />}
      <Ask open={!!gone} danger title={`Delete this ${entity.label.toLowerCase()}?`} text={gone ? `${Object.values(gone.texts).filter(Boolean).slice(0, 3).join(', ')}${gone.files ? `. ${gone.files === 1 ? 'Its file is' : `Its ${gone.files} files are`} deleted with it.` : ''}` : ''} yes="Delete" onNo={() => setGone(null)}
        onYes={() => { const r = gone; setGone(null); if (r) void act(() => post(`apps/${encodeURIComponent(app)}/data/${encodeURIComponent(entity.name)}/${encodeURIComponent(r.id)}/remove`, { revision: r.revision }), 'Deleted.').then((ok) => { if (ok && asked?.id === r.id) ask(null); after(); }); }} />
    </div>
  );
}

function Balance({ app, name, label }: { app: string; name: string; label: string }) {
  const { data } = useData<{ columns: string[]; direction: string; rows: { keys: string[]; start: number; used: number; left: number }[] }>(`apps/${app}/balances/${name}`);
  if (!data) return <Loading />;
  return (
    <Card>
      <Text as="h2" size={400} weight="semibold" style={{ margin: 0 }}>{label}</Text>
      {data.rows.length === 0 ? <Soft>Nothing to show yet.</Soft> : (
        <Grid wide label={label} head={[...data.columns, 'Start', data.direction === 'subtract' ? 'Used' : 'Change', 'Left']}>
          {data.rows.map((r) => <TableRow key={r.keys.join('|')}>{r.keys.map((k, n) => <TableCell key={n}>{k}</TableCell>)}<TableCell>{r.start}</TableCell><TableCell>{r.used}</TableCell><TableCell><b>{r.left}</b></TableCell></TableRow>)}
        </Grid>
      )}
    </Card>
  );
}

function Report({ app, name }: { app: string; name: string }) {
  const s = useStyles();
  const { data, problem } = useData<{ columns: string[]; measure: string; rows: { keys: string[]; value: number }[] }>(`apps/${app}/reports/${name}`);
  if (problem) return <MessageBar intent="error"><MessageBarBody>{problem}</MessageBarBody></MessageBar>;
  if (!data) return <Loading />;
  const most = Math.max(...data.rows.map((r) => Math.abs(r.value)), 1);
  if (!data.rows.length) return <Soft>Nothing to report yet.</Soft>;
  return (
    <Grid label="Report" head={[...data.columns, data.measure, '']}>
      {data.rows.map((r) => (
        <TableRow key={r.keys.join('|')}>
          {r.keys.map((k, n) => <TableCell key={n}>{k}</TableCell>)}<TableCell>{r.value}</TableCell>
          <TableCell style={{ width: '45%' }}><div aria-hidden className={s.bar} style={{ width: `${(Math.abs(r.value) / most) * 100}%` }} /></TableCell>
        </TableRow>
      ))}
    </Grid>
  );
}

function Access({ app, roles }: { app: string; roles: DataInfo['roles'] }) {
  const s = useStyles();
  const { act } = useStudio();
  const { data, again } = useData<{ id: string; name: string; role: string; app_roles: string[] }[]>(`apps/${app}/members`);
  if (!data) return <Loading />;
  return (
    <Card>
      <Soft>Who has which role in this app. Owners, administrators and developers of the workspace may do everything. Add people under Settings.</Soft>
      {data.map((m) => (
        <div key={m.id} className={s.row} role="group" aria-label={`Roles of ${m.name}`}>
          <Text style={{ minWidth: 160 }}>{m.name}</Text>
          {roles.map((r) => <Checkbox key={r.name} label={r.label} checked={m.app_roles.includes(r.name)}
            onChange={(_, d) => void act(async () => { await put(`apps/${app}/members/${m.id}`, { roles: d.checked ? [...m.app_roles, r.name] : m.app_roles.filter((x) => x !== r.name) }); }).then(again)} />)}
        </div>
      ))}
    </Card>
  );
}

export default function DataView({ app, archived }: { app: string; archived: boolean }) {
  const s = useStyles();
  const { data, problem, again } = useData<DataInfo>(`apps/${app}/data`);
  const [chosen, setChosen] = useState('');
  const [report, setReport] = useState('');
  if (problem) return <MessageBar intent="error"><MessageBarBody>{problem}</MessageBarBody></MessageBar>;
  if (!data) return <Loading />;
  const overview = data.figures.length > 0 || data.tallies.length > 0;
  const tabs: [string, string][] = [
    ...(overview ? [['overview', 'Overview'] as [string, string]] : []),
    ...data.entities.map((e) => [`e:${e.name}`, e.plural] as [string, string]),
    ...(data.reports.length ? [['reports', 'Reports'] as [string, string]] : []),
    ...(data.manages && data.roles.length ? [['access', 'Access'] as [string, string]] : []),
  ];
  if (!tabs.length) return <MessageBar intent="info"><MessageBarBody>You have no role in this app yet. Ask who manages it.</MessageBarBody></MessageBar>;
  const tab = tabs.some(([k]) => k === chosen) ? chosen : tabs[0]?.[0] ?? '';
  const entity = data.entities.find((e) => `e:${e.name}` === tab);
  const shownReport = report || data.reports[0]?.name || '';
  return (
    <div className={s.all}>
      <div className={s.tabs}><TabList selectedValue={tab} onTabSelect={(_, d) => setChosen(String(d.value))}>{tabs.map(([k, label]) => <Tab key={k} value={k}>{label}</Tab>)}</TabList></div>
      {tab === 'overview' && <>
        <div className={s.tiles}>{data.figures.map((f) => <Card key={f.label} className={s.tile}><Soft>{f.label}</Soft><span className={s.big}>{f.value}</span></Card>)}</div>
        {data.tallies.map((t) => <Balance key={t.name} app={app} name={t.name} label={t.label} />)}
      </>}
      {entity && <Records key={entity.name} app={app} entity={entity} people={data.people} archived={archived} changed={again} />}
      {tab === 'reports' && <Card>
        <Select value={shownReport} onChange={(_, d) => setReport(d.value)} aria-label="Report">{data.reports.map((r) => <option key={r.name} value={r.name}>{r.label}</option>)}</Select>
        <Report key={shownReport} app={app} name={shownReport} />
      </Card>}
      {tab === 'access' && <Access app={app} roles={data.roles} />}
    </div>
  );
}
