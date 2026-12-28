/** Parts of the settings that are more than one value. Settings.tsx decides where each is shown. */
import { Avatar, Badge, Button, Field, Input, Link, makeStyles, mergeClasses, MessageBar, MessageBarBody, Select, Spinner, Switch, Text, tokens, Tooltip } from '@fluentui/react-components';
import { BRAND, PRODUCT } from '../brand';
import {
  ArchiveRegular, ArrowDownloadRegular, ArrowDownRegular, ArrowResetRegular, ArrowUploadRegular, ArrowUpRegular, BotRegular, BuildingRegular, DesktopRegular, HistoryRegular, InfoRegular, KeyboardRegular, NavigationRegular, PeopleRegular, PersonAddRegular, PowerRegular, ShieldKeyholeRegular,
} from '@fluentui/react-icons';
import { useRef, useState } from 'react';
import { download, post, put, remove } from '../api';
import { COMMANDS, keysOf, problemWith, shortcutOf, shown } from '../commands';
import { Columns, Section } from '../layout';
import { ago, Ask, Loading, Soft, StateMark } from '../parts';
import { ordered } from '../places';
import { useData, useStudio } from '../studio';
import { Remembered } from '../view/Remembered';

const useStyles = makeStyles({
  line: { display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap', minHeight: '44px', padding: '4px 0', boxSizing: 'border-box', '& > svg': { fontSize: '20px', flexShrink: 0 }, ':not(:first-child)': { borderTop: `1px solid ${tokens.colorNeutralStroke2}` } },
  wide: { flex: '1 1 160px', minWidth: 0, overflowWrap: 'anywhere', '& > label': { flex: 1 } },
  command: { flexBasis: '90px' },
  intro: { display: 'flex', gap: '12px', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap' },
});
export function Navigation() {
  const s = useStyles();
  const { pref, setPref, act } = useStudio();
  const hidden = pref<string[]>('navigation.hidden');
  const all = ordered(pref<string[]>('navigation.order'), []);
  const move = (n: number, by: number) => { const ids = all.map((p) => p.id); const [x] = ids.splice(n, 1); if (x) ids.splice(n + by, 0, x); void act(() => setPref('navigation.order', ids)); };
  return <Section title="Places in the navigation" icon={NavigationRegular} text="A hidden place stays reachable through search. Hiding or showing one changes no permission."><div>{all.map((p, n) => (
    <div key={p.id} className={s.line}><p.icon /><Switch checked={!hidden.includes(p.id)} disabled={p.id === 'approvals'} label={p.name} labelPosition="before" className={s.wide} onChange={(_, d) => void act(() => setPref('navigation.hidden', d.checked ? hidden.filter((x) => x !== p.id) : [...hidden, p.id]))} />
      <Button size="small" appearance="subtle" icon={<ArrowUpRegular />} disabled={n === 0} aria-label={`Move ${p.name} up`} onClick={() => move(n, -1)} /><Button size="small" appearance="subtle" icon={<ArrowDownRegular />} disabled={n === all.length - 1} aria-label={`Move ${p.name} down`} onClick={() => move(n, 1)} /></div>
  ))}</div></Section>;
}
/** One section for each group of commands. */
export function Shortcuts({ find }: { find: string }) {
  const s = useStyles();
  const { me, act, reload } = useStudio();
  const [editing, setEditing] = useState('');
  const [problem, setProblem] = useState('');
  const save = (keys: Record<string, string>) => act(async () => { await put('shortcuts', { keys }); await reload(); });
  const fits = COMMANDS.filter((c) => find.toLowerCase().split(/\s+/).every((w) => `${c.title} ${c.words ?? ''} ${c.group} ${shortcutOf(c, me.shortcuts)}`.toLowerCase().includes(w)));
  if (!fits.length) return null;
  return <><div className={s.intro}><Soft>Choose a command and press the new keys. Backspace removes the shortcut, Escape cancels. A shortcut never approves or deletes anything.</Soft>
    <Button disabled={!Object.keys(me.shortcuts).length} onClick={() => { setProblem(''); void save({}); }}>Restore all</Button></div>
    {problem && <MessageBar intent="warning"><MessageBarBody>{problem}</MessageBarBody></MessageBar>}
    <Columns>{[...new Set(fits.map((c) => c.group))].map((group) => <Section key={group} title={group} icon={KeyboardRegular}><div>{fits.filter((c) => c.group === group).map((c) => (
      <div key={c.id} className={s.line}><Text className={mergeClasses(s.wide, s.command)}>{c.title}</Text>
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
        <Tooltip content={`Standard keys for ${c.title}`} relationship="label"><Button size="small" appearance="subtle" icon={<ArrowResetRegular />} disabled={me.shortcuts[c.id] === undefined} onClick={() => { const wrong = problemWith(c.id, c.keys, me.shortcuts); setProblem(wrong); if (!wrong) void save(Object.fromEntries(Object.entries(me.shortcuts).filter(([k]) => k !== c.id))); }} /></Tooltip></div>
    ))}</div></Section>)}</Columns></>;
}
interface Provider { name: string; title: string; ready: boolean; text: string; paid: boolean; billing: string; agreed: boolean; needs_key: boolean }
export function Assistant() {
  const { act, may } = useStudio();
  const { data, again } = useData<{ providers: Provider[]; provider: string; model: string }>('models');
  const { data: models } = useData<string[]>(data && data.provider ? `models/${data.provider}` : null);
  const [key, setKey] = useState<Record<string, string>>({});
  const [cost, setCost] = useState<Provider | null>(null);
  if (!data) return <Loading />;
  const manage = may('manage');
  const choose = (body: object) => void act(() => put('models', body)).then(again);
  return <><Soft>A paid service is used only after you agree to its costs, and nothing changes to one by itself.</Soft><Columns>{data.providers.map((p) => (
    <Section key={p.name} title={p.title} icon={BotRegular} actions={p.name === data.provider ? <Badge appearance="tint" color="brand">In use</Badge> : <Button disabled={!manage} aria-label={`Use ${p.title}`} onClick={() => (p.paid && !p.agreed ? setCost(p) : choose({ provider: p.name }))}>Use</Button>}>
      <StateMark group={p.ready ? 'good' : 'neutral'} text={p.text} />
      {p.name === data.provider && !!models?.length && <Field label="Model"><Select value={data.model} disabled={!manage} onChange={(_, d) => choose({ provider: p.name, model: d.value })}><option value="">Standard</option>{models.map((m) => <option key={m}>{m}</option>)}</Select></Field>}
      {p.needs_key && manage && <form style={{ display: 'flex', gap: 8, alignItems: 'end', flexWrap: 'wrap' }} onSubmit={(e) => { e.preventDefault(); choose({ provider: data.provider === p.name || p.agreed ? p.name : data.provider, model: data.provider === p.name ? data.model : '', key: key[p.name] ?? '' }); setKey({}); }}>
        {p.agreed || data.provider === p.name ? <><Field label="API key"><Input type="password" autoComplete="off" value={key[p.name] ?? ''} onChange={(_, d) => setKey({ [p.name]: d.value })} /></Field><Button type="submit" disabled={!key[p.name]}>Save key</Button></> : <Soft>Choose Use to agree to its costs. Then you can enter a key.</Soft>}</form>}
    </Section>
  ))}</Columns><Ask open={!!cost} title={`${cost?.title} costs money`} text={`Each answer is billed by the provider to your account there. ${PRODUCT} does not see or limit these costs.`} yes="Agree and use" onNo={() => setCost(null)} onYes={() => { const p = cost; setCost(null); if (p) choose({ provider: p.name, agree: true }); }} /></>;
}
const ROLES = ['owner', 'administrator', 'developer', 'reviewer', 'operator', 'viewer'];
export function People() {
  const s = useStyles();
  const { act, may, me, reload } = useStudio();
  const { data, problem, again } = useData<{ id: string; name: string; role: string; password: boolean }[]>(may('manage') ? 'people' : null);
  const [name, setName] = useState(''); const [password, setPassword] = useState(''); const [role, setRole] = useState('operator'); const [space, setSpace] = useState('');
  const [fresh, setFresh] = useState<{ id: string; name: string; text: string } | null>(null);
  if (!may('manage')) return <Text>You are {me.role} in this workspace. An owner manages the people.</Text>;
  return <><MessageBar layout="multiline"><MessageBarBody>People sign in at this computer's address. {PRODUCT} is reachable only from this computer.</MessageBarBody></MessageBar>{problem && <Text role="alert">{problem}</Text>}
    <Columns><Section title="People" icon={PeopleRegular}><div>{data?.map((p) => <div key={p.id} className={s.line}><Avatar name={p.name} size={28} color="colorful" /><div className={s.wide}><Text>{p.name}</Text>{p.id !== 'owner' && !p.password && <><br /><Soft>Has no password, so cannot sign in</Soft></>}</div><Select aria-label={`Role of ${p.name}`} value={p.role} onChange={(_, d) => void act(() => put(`people/${p.id}`, { role: d.value })).then(again)}>{ROLES.map((r) => <option key={r}>{r}</option>)}</Select>{me.user === 'owner' && p.id !== 'owner' && <Button size="small" onClick={() => setFresh({ id: p.id, name: p.name, text: '' })}>New password</Button>}{p.id !== me.user && <Button size="small" onClick={() => void act(() => put(`people/${p.id}`, { role: null })).then(again)}>Remove</Button>}</div>)}</div>
      <Ask open={!!fresh} title={`New password for ${fresh?.name ?? ''}`} text="The one before stops working, and this person is signed out everywhere." yes="Set it" blocked={(fresh?.text.length ?? 0) < 10} onNo={() => setFresh(null)} onYes={() => { const f = fresh; setFresh(null); if (f) void act(() => put(`people/${f.id}/password`, { password: f.text }), 'The password is set.').then(again); }}><Field label="Password" hint="At least 10 characters"><Input type="password" autoComplete="new-password" value={fresh?.text ?? ''} onChange={(_, d) => setFresh(fresh && { ...fresh, text: d.value })} /></Field></Ask></Section>
    <Section title="Add a person" icon={PersonAddRegular}><form style={{ display: 'grid', gap: 10 }} onSubmit={(e) => { e.preventDefault(); void act(() => post('people', { name, password, role }), 'Added.').then((ok) => { if (ok) { setName(''); setPassword(''); } again(); }); }}>
      <Field label="Name"><Input value={name} onChange={(_, d) => setName(d.value)} /></Field><Field label="Password" hint="At least 10 characters"><Input type="password" autoComplete="new-password" value={password} onChange={(_, d) => setPassword(d.value)} /></Field><Field label="Role"><Select value={role} onChange={(_, d) => setRole(d.value)}>{ROLES.map((r) => <option key={r}>{r}</option>)}</Select></Field><div><Button type="submit" disabled={!name || password.length < 10}>Add</Button></div></form></Section>
    <Section title="New workspace" icon={BuildingRegular} text="Apps and people of one workspace are not visible in another."><form style={{ display: 'flex', gap: 8 }} onSubmit={(e) => { e.preventDefault(); void act(() => post('workspaces', { name: space }), 'Made. Switch to it in the profile menu.').then(() => { setSpace(''); return reload(); }); }}><Input style={{ flex: 1, minWidth: 0 }} value={space} aria-label="Name of the workspace" onChange={(_, d) => setSpace(d.value)} /><Button type="submit" disabled={!space.trim()}>Create</Button></form></Section></Columns></>;
}
export function Records() {
  const s = useStyles();
  const { data } = useData<{ at: number; event: string; detail: string }[]>('audit');
  return <Section title="What was changed" icon={HistoryRegular} text="Decisions, changes of rights and settings, newest first."><div>{data?.length === 0 && <Soft>Nothing yet.</Soft>}{data?.map((a, n) => <div key={n} className={s.line}><span className={s.wide}><Text weight="semibold">{a.event}</Text><br /><Soft>{a.detail}</Soft></span><Soft>{ago(a.at)}</Soft></div>)}</div></Section>;
}
export function System() {
  const { act, may, go, off } = useStudio();
  const [end, setEnd] = useState(false);
  return <><Section title="Background process" icon={DesktopRegular} text="It runs your automations, also when this page is closed."><div><Button onClick={() => go('/devices')}>Open Devices</Button></div></Section>
    {may('manage') && <Section title="This interface" icon={PowerRegular} text="Your automations go on in the background after you end it."><div><Button onClick={() => setEnd(true)}>End this interface</Button></div></Section>}
    <Ask open={end} title="End the interface?" text={`Your automations go on in the background. Start ${PRODUCT} again to open this page.`} yes="End" onNo={() => setEnd(false)} onYes={() => { setEnd(false); void act(() => post('quit')).then((ok) => { if (ok) off(); }); }} /></>;
}
export function About() {
  const { data } = useData<{ version: string; build: string; data: string }>('about');
  return <Section title={PRODUCT} icon={InfoRegular}><img src="/mark.png" alt="" width={88} height={44} /><Text>{BRAND.tagline}</Text>{data && <Text>Version {data.version}{data.build && `, build ${data.build}`}</Text>}{data?.data && <Soft>Your data: {data.data}</Soft>}{BRAND.publisher && <Soft>{BRAND.publisher}</Soft>}
    {[['Website', BRAND.website], ['Support', BRAND.support]].map(([name, at]) => at && <Link key={name} href={at} target="_blank" rel="noreferrer">{name}</Link>)}</Section>;
}
interface Holds { made: number; version: string; holds: Record<string, number> }
const HELD: [string, string, string][] = [['apps', 'app', 'apps'], ['projects', 'project', 'projects'], ['chats', 'chat', 'chats'], ['runs', 'run', 'runs'], ['records', 'record', 'records'], ['extensions', 'extension', 'extensions'], ['people', 'other person', 'other people']];
/** A backup holds everything of everybody, so only the owner of this computer sees this. */
export function Backup() {
  const { me, act, off } = useStudio();
  const mine = me.user === 'owner';
  const { data, again } = useData<{ empty: boolean; waiting: Holds | null; problem: string }>(mine ? 'backup' : null);
  const [busy, setBusy] = useState('');
  const picker = useRef<HTMLInputElement>(null);
  if (!mine) return null;
  const work = async (what: string, job: () => Promise<unknown>, done?: string) => { setBusy(what); await act(job, done); setBusy(''); again(); };
  const found = data?.waiting;
  return <Section title="Backup" icon={ArchiveRegular} text="One file with your apps, chats, projects, records, extensions and history.">
    <MessageBar intent="warning" layout="multiline"><MessageBarBody>The file is not encrypted. Keep it where only you can read it. Keys and passwords are not in it.</MessageBarBody></MessageBar>
    <div><Button disabled={!!busy} icon={busy === 'make' ? <Spinner size="tiny" /> : <ArrowDownloadRegular />} onClick={() => void work('make', () => download('backup', {}), 'The backup is in your downloads.')}>{busy === 'make' ? 'Making the backup' : 'Make a backup'}</Button></div>
    <Text weight="semibold">Put a backup back</Text>
    {data?.problem && <MessageBar intent="error" layout="multiline"><MessageBarBody>The backup was not put back. {data.problem}</MessageBarBody></MessageBar>}
    {data && !data.empty ? <Soft>This works only where nothing was made yet, so that nothing is overwritten. There are data here already.</Soft> : <>
      <Soft>Afterwards everything is switched off. Each app needs your approval again, and keys, addresses of services and passwords of other people have to be entered again.</Soft>
      <input ref={picker} type="file" hidden accept=".zip,application/zip" aria-label="Backup file" onChange={(e) => { const file = e.target.files?.[0]; e.target.value = ''; if (file) void work('read', () => post('backup/file', file)); }} />
      <div><Button disabled={!data || !!busy} icon={busy === 'read' ? <Spinner size="tiny" /> : <ArrowUploadRegular />} onClick={() => picker.current?.click()}>{busy === 'read' ? 'Checking the file' : 'Choose a backup'}</Button></div></>}
    <Ask open={!!found && !data?.problem && !busy} title="Put this backup back?" text={found ? `Made ${new Date(found.made * 1000).toLocaleString()} with version ${found.version}. It holds ${HELD.filter(([k]) => found.holds[k]).map(([k, one, many]) => `${found.holds[k]} ${found.holds[k] === 1 ? one : many}`).join(', ') || 'only settings'}. ${PRODUCT} ends now and puts it back when you start it again.` : ''} yes="Put it back and end"
      onNo={() => void act(() => remove('backup/file')).then(again)} onYes={() => { setBusy('end'); void act(() => post('backup/restore')).then((ok) => { if (ok) off(); else { setBusy(''); again(); } }); }} /></Section>;
}
/** Everything the assistant remembers about a person. Only they see it. */
export function Memory() {
  return <Remembered title="What the assistant remembers" text="Names that you use, such as “work folder”, and what they mean. You can also say “remember that my work folder is …” in a chat. Passwords and keys are refused." />;
}
/** What everybody of the workspace shares. */
export function Common() {
  const { may } = useStudio();
  return <Remembered scope="workspace" title="What the assistant remembers for the workspace" text="Everybody in this workspace sees it, and it is used in all chats and projects here." edit={may('edit')} />;
}
/** “Edge on Windows” from what a browser says about itself. */
function browserName(text: string) {
  const first = (names: [string, string][]) => names.find(([mark]) => text.includes(mark))?.[1];
  const name = first([['Edg', 'Edge'], ['OPR', 'Opera'], ['Firefox', 'Firefox'], ['Chrom', 'Chrome'], ['Safari', 'Safari']]) ?? 'A browser';
  const system = first([['Android', 'Android'], ['iPhone', 'iPhone'], ['iPad', 'iPad'], ['Windows', 'Windows'], ['Mac OS', 'Mac'], ['Linux', 'Linux']]);
  return system ? `${name} on ${system}` : name;
}
/** Where this person is signed in at the moment. */
export function SignIns() {
  const s = useStyles();
  const { act } = useStudio();
  const { data, again } = useData<{ id: string; browser: string; since: number; idle: number; this: boolean }[]>('sessions');
  return <Section title="Where you are signed in" icon={ShieldKeyholeRegular}>
    <div>{data?.map((x) => <div key={x.id} className={s.line}><div className={s.wide}><Text title={x.browser}>{browserName(x.browser)}{x.this ? ' (this one)' : ''}</Text><br /><Soft>Since {ago(x.since)}</Soft></div>
      {!x.this && <Button size="small" onClick={() => void act(() => remove(`sessions/${x.id}`), 'Signed out there.').then(again)}>Sign out</Button>}</div>)}</div>
    {!!data && data.length > 1 && <div><Button onClick={() => void act(() => remove('sessions/others'), 'Signed out everywhere else.').then(again)}>Sign out everywhere else</Button></div>}</Section>;
}
