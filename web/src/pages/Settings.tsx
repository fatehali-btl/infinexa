/** Settings come from the list of the server. Each shows where its value comes from. */
import { Button, Card, Field, Input, makeStyles, MessageBar, MessageBarBody, Select, SpinButton, Switch, Tab, TabList, Text } from '@fluentui/react-components';
import { ArrowDownRegular, ArrowUpRegular, SearchRegular } from '@fluentui/react-icons';
import { Fragment, type ReactNode, useState } from 'react';
import { post, put, remove } from '../api';
import { ordered } from '../places';
import { COMMANDS, keysOf, problemWith, shortcutOf, shown } from '../commands';
import { ago, Ask, Loading, Page, Soft, StateMark } from '../parts';
import { useData, useStudio } from '../studio';
import type { Json, PreferenceSpec } from '../types';

const ORIGIN: Record<string, string> = { user: 'Your choice', workspace: 'Set for this workspace', device: 'Set for this computer', default: 'Standard' };
function One({ p }: { p: PreferenceSpec }) {
  const { me, act, setPref, reload, may } = useStudio();
  const now = me.preferences[p.key];
  // A setting of the whole computer has one value for everybody.
  const scope = p.scopes.includes('device') ? 'device' : 'user';
  const waits = p.needs ? me.schema.find((x) => x.key === p.needs?.[0]) : undefined;
  const off = !p.may || (!!p.needs && me.preferences[p.needs[0]]?.value !== p.needs[1]);
  const set = (value: Json) => void act(async () => {
    if (p.key === 'notifications.browser' && value === true && (!('Notification' in window) || (await Notification.requestPermission()) !== 'granted')) throw new Error('The browser does not allow notifications. Allow them for this page first.');
    await setPref(p.key, value, scope);
  });
  return (
    <div style={{ display: 'flex', gap: 16, alignItems: 'center', flexWrap: 'wrap', padding: '6px 0' }}>
      <div style={{ flex: '1 1 260px' }}><Text weight="semibold">{p.label}</Text><br /><Soft>{p.help} {ORIGIN[now?.from ?? 'default']}.{off && waits && p.may ? ` Needs “${waits.label}”.` : ''}{p.may ? '' : ' An administrator changes this.'}</Soft></div>
      {p.kind === 'flag' && <Switch checked={now?.value === true} disabled={off} aria-label={p.label} onChange={(_, d) => set(d.checked)} />}
      {p.kind === 'choice' && <Select value={String(now?.value)} disabled={off} aria-label={p.label} onChange={(_, d) => set(d.value)}>{p.options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select>}
      {p.kind === 'number' && <SpinButton value={Number(now?.value)} disabled={off} step={p.high - p.low > 60 ? 10 : 1} min={p.low} max={p.high} aria-label={p.label} style={{ width: 110 }} onChange={(_, d) => { const n = d.value ?? Number(d.displayValue); if (Number.isInteger(n) && n >= p.low && n <= p.high) set(n); }} />}
      {p.kind === 'time' && <Input type="time" value={String(now?.value)} disabled={off} aria-label={p.label} onChange={(_, d) => { if (d.value) set(d.value); }} />}
      {now?.from === scope && p.may && <Button size="small" appearance="subtle" onClick={() => void act(async () => { await put(`preferences/${p.key}`, { reset: true, scope }); await reload(); })}>Reset</Button>}
      {may('manage') && p.scopes.includes('workspace') && now?.from === 'user' && <Button size="small" appearance="subtle" onClick={() => void act(() => setPref(p.key, now.value, 'workspace'), 'This is now the standard for everybody in this workspace.')}>Use for everybody</Button>}
    </div>
  );
}
function Navigation() {
  const { pref, setPref, act } = useStudio();
  const hidden = pref<string[]>('navigation.hidden');
  const all = ordered(pref<string[]>('navigation.order'), []);
  const move = (n: number, by: number) => { const ids = all.map((p) => p.id); const [x] = ids.splice(n, 1); if (x) ids.splice(n + by, 0, x); void act(() => setPref('navigation.order', ids)); };
  return <Card><Text weight="semibold">Places in the navigation</Text><Soft>A hidden place stays reachable through search. Hiding or showing one changes no permission.</Soft>{all.map((p, n) => (
    <div key={p.id} style={{ display: 'flex', gap: 8, alignItems: 'center' }}><Switch checked={!hidden.includes(p.id)} disabled={p.id === 'approvals'} label={p.name} style={{ flex: 1 }} onChange={(_, d) => void act(() => setPref('navigation.hidden', d.checked ? hidden.filter((x) => x !== p.id) : [...hidden, p.id]))} />
      <Button size="small" appearance="subtle" icon={<ArrowUpRegular />} disabled={n === 0} aria-label={`Move ${p.name} up`} onClick={() => move(n, -1)} /><Button size="small" appearance="subtle" icon={<ArrowDownRegular />} disabled={n === all.length - 1} aria-label={`Move ${p.name} down`} onClick={() => move(n, 1)} /></div>
  ))}</Card>;
}
function Shortcuts({ find }: { find: string }) {
  const { me, act, reload } = useStudio();
  const [editing, setEditing] = useState('');
  const [problem, setProblem] = useState('');
  const save = (keys: Record<string, string>) => act(async () => { await put('shortcuts', { keys }); await reload(); });
  const fits = COMMANDS.filter((c) => `${c.title} ${c.words ?? ''} ${c.group} ${shortcutOf(c, me.shortcuts)}`.toLowerCase().includes(find.toLowerCase()));
  return <Card><div style={{ display: 'flex', gap: 12, alignItems: 'center' }}><div style={{ flex: 1 }}><Soft>Choose a command and press the new keys. Backspace removes the shortcut, Escape cancels. A shortcut never approves or deletes anything.</Soft></div>
    <Button size="small" disabled={!Object.keys(me.shortcuts).length} onClick={() => { setProblem(''); void save({}); }}>Restore all</Button></div>
    {problem && <MessageBar intent="warning"><MessageBarBody>{problem}</MessageBarBody></MessageBar>}
    {fits.map((c, n) => (<Fragment key={c.id}>{c.group !== fits[n - 1]?.group && <Text as="h3" weight="semibold" style={{ margin: '8px 0 0' }}>{c.group}</Text>}
      <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}><Text style={{ flex: 1 }}>{c.title}</Text>
        <Button size="small" appearance={editing === c.id ? 'primary' : 'secondary'} aria-label={`Shortcut for ${c.title}: ${shortcutOf(c, me.shortcuts) || 'none'}`} style={{ minWidth: 130 }} onClick={() => { setEditing(c.id); setProblem(''); }} onBlur={() => setEditing('')}
          onKeyDown={(e) => {
            if (editing !== c.id || e.key === 'Tab') return;
            e.preventDefault(); e.stopPropagation(); e.nativeEvent.stopImmediatePropagation();
            if (e.key === 'Escape') { setEditing(''); return; }
            const keys = e.key === 'Backspace' ? '' : keysOf(e.nativeEvent);
            if (!keys && e.key !== 'Backspace') return;
            const wrong = problemWith(c.id, keys, me.shortcuts);
            setProblem(wrong);
            if (!wrong) { setEditing(''); void save({ ...me.shortcuts, [c.id]: keys }); }
          }}>{editing === c.id ? 'Press keys…' : shown(shortcutOf(c, me.shortcuts)) || 'None'}</Button>
        <Button size="small" appearance="subtle" disabled={me.shortcuts[c.id] === undefined} onClick={() => { const wrong = problemWith(c.id, c.keys, me.shortcuts); setProblem(wrong); if (!wrong) void save(Object.fromEntries(Object.entries(me.shortcuts).filter(([k]) => k !== c.id))); }}>Reset</Button></div></Fragment>
    ))}</Card>;
}
interface Provider { name: string; title: string; ready: boolean; text: string; paid: boolean; billing: string; agreed: boolean; needs_key: boolean }
function Assistant() {
  const { act, may } = useStudio();
  const { data, again } = useData<{ providers: Provider[]; provider: string; model: string }>('models');
  const { data: models } = useData<string[]>(data && data.provider ? `models/${data.provider}` : null);
  const [key, setKey] = useState<Record<string, string>>({});
  const [cost, setCost] = useState<Provider | null>(null);
  if (!data) return <Loading />;
  const manage = may('manage');
  const choose = (body: object) => void act(() => put('models', body)).then(again);
  return <><Text>Who answers in the chat. A paid service is used only after you agree to its costs, and nothing changes to one by itself.</Text>{data.providers.map((p) => (
    <Card key={p.name}><div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}><div style={{ flex: '1 1 220px' }}><Text weight="semibold">{p.title}</Text><br /><StateMark group={p.ready ? 'good' : 'neutral'} text={p.text} /></div>
      {p.name === data.provider ? <Text>In use</Text> : <Button disabled={!manage} onClick={() => (p.paid && !p.agreed ? setCost(p) : choose({ provider: p.name }))}>Use</Button>}</div>
      {p.name === data.provider && !!models?.length && <Field label="Model"><Select value={data.model} disabled={!manage} onChange={(_, d) => choose({ provider: p.name, model: d.value })}><option value="">Standard</option>{models.map((m) => <option key={m}>{m}</option>)}</Select></Field>}
      {p.needs_key && manage && <form style={{ display: 'flex', gap: 8, alignItems: 'end' }} onSubmit={(e) => { e.preventDefault(); choose({ provider: data.provider === p.name || p.agreed ? p.name : data.provider, model: data.provider === p.name ? data.model : '', key: key[p.name] ?? '' }); setKey({}); }}>
        {p.agreed || data.provider === p.name ? <><Field label="API key"><Input type="password" autoComplete="off" value={key[p.name] ?? ''} onChange={(_, d) => setKey({ [p.name]: d.value })} /></Field><Button type="submit" disabled={!key[p.name]}>Save key</Button></> : <Soft>Choose Use to agree to its costs. Then you can enter a key.</Soft>}</form>}
    </Card>
  ))}<Ask open={!!cost} title={`${cost?.title} costs money`} text="Each answer is billed by the provider to your account there. AutoPilot Studio does not see or limit these costs." yes="Agree and use" onNo={() => setCost(null)} onYes={() => { const p = cost; setCost(null); if (p) choose({ provider: p.name, agree: true }); }} /></>;
}
const ROLES = ['owner', 'administrator', 'developer', 'reviewer', 'operator', 'viewer'];
function People() {
  const { act, may, me, reload } = useStudio();
  const { data, problem, again } = useData<{ id: string; name: string; role: string }[]>(may('manage') ? 'people' : null);
  const [name, setName] = useState(''); const [password, setPassword] = useState(''); const [role, setRole] = useState('operator'); const [space, setSpace] = useState('');
  if (!may('manage')) return <Text>You are {me.role} in this workspace. An owner manages the people.</Text>;
  return <><MessageBar><MessageBarBody>People sign in at this computer's address. AutoPilot Studio is reachable only from this computer.</MessageBarBody></MessageBar>{problem && <Text role="alert">{problem}</Text>}
    <Card>{data?.map((p) => <div key={p.id} style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}><Text style={{ flex: 1 }}>{p.name}</Text><Select aria-label={`Role of ${p.name}`} value={p.role} onChange={(_, d) => void act(() => put(`people/${p.id}`, { role: d.value })).then(again)}>{ROLES.map((r) => <option key={r}>{r}</option>)}</Select>{p.id !== me.user && <Button size="small" onClick={() => void act(() => put(`people/${p.id}`, { role: null })).then(again)}>Remove</Button>}</div>)}</Card>
    <Card><Text weight="semibold">Add a person</Text><form style={{ display: 'grid', gap: 10, maxWidth: 400 }} onSubmit={(e) => { e.preventDefault(); void act(() => post('people', { name, password, role }), 'Added.').then((ok) => { if (ok) { setName(''); setPassword(''); } again(); }); }}>
      <Field label="Name"><Input value={name} onChange={(_, d) => setName(d.value)} /></Field><Field label="Password" hint="At least 10 characters"><Input type="password" autoComplete="new-password" value={password} onChange={(_, d) => setPassword(d.value)} /></Field><Field label="Role"><Select value={role} onChange={(_, d) => setRole(d.value)}>{ROLES.map((r) => <option key={r}>{r}</option>)}</Select></Field><div><Button type="submit" disabled={!name || password.length < 10}>Add</Button></div></form></Card>
    <Card><Text weight="semibold">New workspace</Text><Soft>Apps and people of one workspace are not visible in another.</Soft><form style={{ display: 'flex', gap: 8 }} onSubmit={(e) => { e.preventDefault(); void act(() => post('workspaces', { name: space }), 'Made. Switch to it in the profile menu.').then(() => { setSpace(''); return reload(); }); }}><Input value={space} aria-label="Name of the workspace" onChange={(_, d) => setSpace(d.value)} /><Button type="submit" disabled={!space.trim()}>Create</Button></form></Card></>;
}
function Records() {
  const { data } = useData<{ at: number; event: string; detail: string }[]>('audit');
  return <Card>{data?.length === 0 && <Soft>Nothing yet.</Soft>}{data?.map((a, n) => <div key={n}><Text weight="semibold">{a.event}</Text> <Soft>{a.detail}, {ago(a.at)}</Soft></div>)}</Card>;
}
function System() {
  const { act, may } = useStudio();
  const { data } = useData<{ version: string; data: string }>('about');
  const [end, setEnd] = useState(false);
  return <Card><Text>AutoPilot Studio Next {data?.version}</Text>{data?.data && <Soft>Your data: {data.data}</Soft>}{may('manage') && <div><Button onClick={() => setEnd(true)}>End this interface</Button></div>}
    <Ask open={end} title="End the interface?" text="Your automations go on in the background. Start AutoPilot Studio again to open this page." yes="End" onNo={() => setEnd(false)} onYes={() => { setEnd(false); void act(() => post('quit')).then(() => location.reload()); }} /></Card>;
}
interface Known { id: number; name: string; value: string; created: number }
/** Everything the assistant remembers about a person. Only they see it. */
function Memory() {
  const { act } = useStudio();
  const { data, again } = useData<Known[]>('memory');
  const [name, setName] = useState('');
  const [value, setValue] = useState('');
  const [change, setChange] = useState<Known | null>(null);
  const [all, setAll] = useState(false);
  return <Card><Text as="h2" size={400} weight="semibold" style={{ margin: 0 }}>What the assistant remembers</Text>
    <Soft>Names that you use, such as “work folder”, and what they mean. You can also say “remember that my work folder is …” in a chat. Passwords and keys are refused.</Soft>
    {data?.length === 0 && <Soft>Nothing yet.</Soft>}
    {data?.map((m) => <div key={m.id} style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}><div style={{ flex: '1 1 240px', overflowWrap: 'anywhere' }}><Text weight="semibold">{m.name}</Text><br /><Soft>{m.value}</Soft></div>
      <Button size="small" onClick={() => setChange(m)}>Change</Button><Button size="small" aria-label={`Forget ${m.name}`} onClick={() => void act(() => remove(`memory/${m.id}`)).then(again)}>Forget</Button></div>)}
    <form style={{ display: 'flex', gap: 8, alignItems: 'end', flexWrap: 'wrap' }} onSubmit={(e) => { e.preventDefault(); void act(() => post('memory', { name, value })).then((ok) => { if (ok) { setName(''); setValue(''); } again(); }); }}>
      <Field label="Name"><Input value={name} maxLength={60} onChange={(_, d) => setName(d.value)} /></Field><Field label="Means" style={{ flex: '1 1 220px' }}><Input value={value} maxLength={300} onChange={(_, d) => setValue(d.value)} /></Field>
      <Button type="submit" disabled={!name.trim() || !value.trim()}>Add</Button>{!!data?.length && <Button onClick={() => setAll(true)}>Forget everything</Button>}</form>
    <Ask open={!!change} title="Change what is remembered" yes="Save" blocked={!change?.name.trim() || !change.value.trim()} onNo={() => setChange(null)} onYes={() => { const m = change; setChange(null); if (m) void act(() => put(`memory/${m.id}`, { name: m.name, value: m.value })).then(again); }}>
      {change && <><Field label="Name"><Input value={change.name} onChange={(_, d) => setChange({ ...change, name: d.value })} /></Field><Field label="Means"><Input value={change.value} onChange={(_, d) => setChange({ ...change, value: d.value })} /></Field></>}</Ask>
    <Ask open={all} danger title="Forget everything?" text="All entries of your memory are deleted for good. Your apps do not change." yes="Forget everything" onNo={() => setAll(false)} onYes={() => { setAll(false); void act(() => remove('memory/0')).then(again); }} />
  </Card>;
}
/** Where this person is signed in at the moment. */
function SignIns() {
  const { act } = useStudio();
  const { data, again } = useData<{ id: string; browser: string; since: number; idle: number; this: boolean }[]>('sessions');
  return <Card><Text as="h2" size={400} weight="semibold" style={{ margin: 0 }}>Where you are signed in</Text>
    {data?.map((x) => <div key={x.id} style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}><div style={{ flex: '1 1 240px' }}><Text>{x.browser || 'A browser'}{x.this ? ' (this one)' : ''}</Text><br /><Soft>Since {ago(x.since)}</Soft></div>
      {!x.this && <Button size="small" onClick={() => void act(() => remove(`sessions/${x.id}`), 'Signed out there.').then(again)}>Sign out</Button>}</div>)}
    {!!data && data.length > 1 && <div><Button onClick={() => void act(() => remove('sessions/others'), 'Signed out everywhere else.').then(again)}>Sign out everywhere else</Button></div>}</Card>;
}
const useStyles = makeStyles({
  frame: { display: 'grid', gridTemplateColumns: '200px minmax(0, 1fr)', gap: '24px', alignItems: 'start', '@media (max-width: 760px)': { gridTemplateColumns: 'minmax(0, 1fr)', gap: '12px' } },
  groups: { '@media (max-width: 760px)': { flexDirection: 'row', flexWrap: 'wrap' } },
  page: { display: 'flex', flexDirection: 'column', gap: '12px', minWidth: 0 },
});
/** Parts of the settings that are more than one value, with the words that find them. */
const MORE: { group: string; words: string; part: () => ReactNode; manage?: boolean }[] = [
  { group: 'General', words: 'navigation order hide places rail', part: () => <Navigation /> },
  { group: 'Privacy', words: 'memory remember forget personal names', part: () => <Memory /> },
  { group: 'Privacy', words: 'sessions signed in sign out browsers', part: () => <SignIns /> },
  { group: 'Assistant', words: 'assistant ai model provider claude openai ollama key cost billing', part: () => <Assistant /> },
  { group: 'People', words: 'people roles workspace password add person', part: () => <People /> },
  { group: 'Records', words: 'records audit log history', part: () => <Records />, manage: true },
  { group: 'System', words: 'version about data folder end quit', part: () => <System /> },
];
export default function Settings() {
  const s = useStyles();
  const { me, query, may, go, act, reload } = useStudio();
  const group = query.get('group') ?? 'Appearance';
  const [typed, setTyped] = useState<{ from: string; text: string }>({ from: '', text: '' });
  const asked = query.get('find') ?? '';
  // A link to one setting fills the search. What is typed afterwards counts.
  const find = typed.from === asked ? typed.text || (typed.from ? '' : asked) : asked;
  const more = MORE.filter((m) => !m.manage || may('manage'));
  const groups = [...new Set([...me.schema.map((p) => p.group), 'Shortcuts', ...more.map((m) => m.group)])];
  const words = find.toLowerCase().split(/\s+/).filter(Boolean);
  const fits = (text: string) => words.every((w) => text.toLowerCase().includes(w));
  const hits = me.schema.filter((p) => fits(`${p.group} ${p.label} ${p.help} ${p.words}`));
  const parts = more.filter((m) => fits(`${m.group} ${m.words}`));
  const here = me.schema.filter((p) => p.group === group);
  const own = here.filter((p) => me.preferences[p.key]?.from === 'user');
  return (
    <Page title="Settings" actions={<Input value={find} onChange={(_, d) => setTyped({ from: asked, text: d.value })} contentBefore={<SearchRegular />} placeholder="Search settings" aria-label="Search settings" />}>
      {words.length ? <><Card>{hits.map((p) => <One key={p.key} p={p} />)}{hits.length === 0 && <Soft>{parts.length ? 'Look at the parts below.' : 'No setting fits. Look at the shortcuts below.'}</Soft>}</Card>
        {parts.map((m) => <Fragment key={m.words}>{m.part()}</Fragment>)}<Shortcuts find={find} /></> : (
        <div className={s.frame}>
          <TabList vertical className={s.groups} selectedValue={group} aria-label="Groups of settings" onTabSelect={(_, d) => go(`/settings?group=${String(d.value)}`)}>{groups.map((g) => <Tab key={g} value={g}>{g}</Tab>)}</TabList>
          <div className={s.page} role="tabpanel" aria-label={group}>
            {here.length > 0 && <Card>{here.map((p) => <One key={p.key} p={p} />)}
              {own.length > 0 && <div><Button size="small" onClick={() => void act(async () => { for (const p of own) await put(`preferences/${p.key}`, { reset: true }); await reload(); }, 'This group has its standard values again.')}>Restore this group</Button></div>}</Card>}
            {group === 'Shortcuts' && <Shortcuts find="" />}
            {more.filter((m) => m.group === group).map((m) => <Fragment key={m.words}>{m.part()}</Fragment>)}
          </div>
        </div>)}
    </Page>
  );
}
