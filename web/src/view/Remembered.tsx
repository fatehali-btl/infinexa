/** What the assistant remembers in one place: about a person, a workspace, a project, an app or a chat. */
import { Button, Field, Input, makeStyles, Select, Switch, Text, tokens } from '@fluentui/react-components';
import { BrainCircuitRegular } from '@fluentui/react-icons';
import { useState } from 'react';
import { post, put, remove, seg } from '../api';
import { Section } from '../layout';
import { Ask, Soft } from '../parts';
import { useData, useStudio } from '../studio';
import type { Memory } from '../types';

const useStyles = makeStyles({
  line: { display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap', minHeight: '44px', padding: '4px 0', boxSizing: 'border-box', ':not(:first-child)': { borderTop: `1px solid ${tokens.colorNeutralStroke2}` } },
  wide: { flex: '1 1 160px', minWidth: 0, overflowWrap: 'anywhere' },
  form: { display: 'flex', gap: '8px', alignItems: 'end', flexWrap: 'wrap' },
});
const TIMES: [number, string][] = [[0, 'Always'], [1, 'For one day'], [7, 'For a week'], [30, 'For 30 days'], [90, 'For 90 days']];
const left = (m: Memory) => (m.until ? Math.max(1, Math.ceil((m.until * 1000 - Date.now()) / 86_400_000)) : 0);

export function Remembered({ scope = 'personal', place = '', title, text, edit = true }: { scope?: string; place?: string; title: string; text: string; edit?: boolean }) {
  const s = useStyles();
  const { act } = useStudio();
  const where = `scope=${scope}&place_id=${encodeURIComponent(place)}`;
  const { data, problem, again } = useData<Memory[]>(`memory?${where}`);
  const [name, setName] = useState('');
  const [value, setValue] = useState('');
  const [days, setDays] = useState(0);
  const [change, setChange] = useState<Memory | null>(null);
  const [all, setAll] = useState(false);
  const save = (m: Memory) => void act(() => put(`memory/${seg(m.id)}`, { name: m.name, value: m.value, scope, place, days: left(m) })).then(again);
  return <Section title={title} icon={BrainCircuitRegular} text={text}>
    {problem && <Soft>{problem}</Soft>}
    {data?.length === 0 && <Soft>Nothing yet.</Soft>}
    {data?.map((m) => <div key={m.id} className={s.line}><div className={s.wide}><Text weight="semibold">{m.name}</Text><br /><Soft>{m.value}{m.until ? `. Forgotten in ${left(m)} ${left(m) === 1 ? 'day' : 'days'}` : ''}</Soft></div>
      {edit && <><Switch checked={m.enabled} aria-label={`Use ${m.name}`} onChange={(_, d) => void act(() => post(`memory/${seg(m.id)}/use?${where}`, { on: d.checked })).then(again)} />
        <Button size="small" aria-label={`Change ${m.name}`} onClick={() => setChange(m)}>Change</Button><Button size="small" aria-label={`Forget ${m.name}`} onClick={() => void act(() => remove(`memory/${seg(m.id)}?${where}`)).then(again)}>Forget</Button></>}</div>)}
    {edit && <form className={s.form} onSubmit={(e) => { e.preventDefault(); void act(() => post('memory', { name, value, scope, place, days })).then((ok) => { if (ok) { setName(''); setValue(''); } again(); }); }}>
      <Field label="Name"><Input value={name} maxLength={60} onChange={(_, d) => setName(d.value)} /></Field><Field label="Means" style={{ flex: '1 1 220px' }}><Input value={value} maxLength={300} onChange={(_, d) => setValue(d.value)} /></Field>
      <Field label="Keep it"><Select value={String(days)} onChange={(_, d) => setDays(Number(d.value))}>{TIMES.map(([n, t]) => <option key={n} value={n}>{t}</option>)}</Select></Field>
      <Button type="submit" disabled={!name.trim() || !value.trim()}>Add</Button>{!!data?.length && <Button onClick={() => setAll(true)}>Forget everything</Button>}</form>}
    <Ask open={!!change} title="Change what is remembered" yes="Save" blocked={!change?.name.trim() || !change.value.trim()} onNo={() => setChange(null)} onYes={() => { const m = change; setChange(null); if (m) save(m); }}>
      {change && <><Field label="Name"><Input value={change.name} maxLength={60} onChange={(_, d) => setChange({ ...change, name: d.value })} /></Field><Field label="Means"><Input value={change.value} maxLength={300} onChange={(_, d) => setChange({ ...change, value: d.value })} /></Field></>}</Ask>
    <Ask open={all} danger title="Forget everything?" text="All entries of this list are deleted for good. Your apps do not change." yes="Forget everything" onNo={() => setAll(false)} onYes={() => { setAll(false); void act(() => remove(`memory/0?${where}`)).then(again); }} />
  </Section>;
}
