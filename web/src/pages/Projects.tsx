/** Projects: what belongs together, with its own chats, apps, resources, memory and people. */
import { Avatar, Badge, Button, Card, Field, Input, MessageBar, MessageBarActions, MessageBarBody, Radio, RadioGroup, Select, Switch, Tab, TabList, Text, Textarea } from '@fluentui/react-components';
import {
  AddRegular, AppsRegular, ArchiveRegular, CalendarClockRegular, ChatRegular, CopyRegular, DeleteRegular, FolderRegular, InfoRegular, PeopleRegular,
} from '@fluentui/react-icons';
import { type ComponentType, useEffect, useState } from 'react';
import { patch, post, put, remove, seg } from '../api';
import { Columns, Find, Heading, Page, Section, Split } from '../layout';
import { PHONE, useMedia } from '../media';
import { about, ago, AppState, Ask, Empty, Icon, Loading, Soft, StateMark } from '../parts';
import { useData, useStudio } from '../studio';
import { dayOf, timeOf } from '../times';
import type { AppCard, ChatCard, Json, Project, ProjectCard, ProjectItem, ProjectPlan } from '../types';
import { AutomationList } from '../view/AutomationList';
import { PlaceDialog } from '../view/fields';
import { PLACES, placeOf, ProjectSide } from '../view/ProjectSide';
import { Remembered } from '../view/Remembered';
import { useCards } from './Home';

const KINDS: Record<string, string> = { repository: 'Repository', folder: 'Folder', file: 'File', extension: 'Connection or extension', variable: 'Variable', note: 'Knowledge' };
const SYMBOLS: Record<string, string> = { repository: 'git', folder: 'folder', file: 'template', extension: 'bolt', variable: 'code', note: 'list' };
const PICTURES = [['folder', 'Folder'], ['bolt', 'Lightning'], ['branch', 'Branch'], ['chart', 'Chart'], ['code', 'Code'], ['files', 'Documents'], ['globe', 'Globe'], ['grid', 'Grid'], ['shield', 'Shield'], ['send', 'Message']];
const row = { display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' } as const;
const wide = { flex: '1 1 200px', minWidth: 0, overflowWrap: 'anywhere' } as const;

function Entry({ project, kinds, old, onClose }: { project: string; kinds: string[]; old: ProjectItem | null; onClose: (changed: boolean) => void }) {
  const { act, may } = useStudio();
  const [kind, setKind] = useState(old?.kind ?? kinds[0] ?? 'folder');
  const [name, setName] = useState(old?.name ?? '');
  const [value, setValue] = useState(old?.value ?? '');
  const [more, setMore] = useState<Record<string, string>>(old?.more ?? {});
  const [picking, setPicking] = useState(false);
  const { data: extensions } = useData<{ installed: { id: string; name: string }[] }>(kind === 'extension' ? 'extensions' : null);
  const place = kind === 'folder' || kind === 'repository' || kind === 'file';
  const pick = (path: string) => { setPicking(false); setValue(path); if (!name) setName(path.split(/[\\/]/).filter(Boolean).pop() ?? ''); };
  const save = () => {
    const body = { kind, name, value, more: kind === 'repository' ? { source: more.source ?? '', target: more.target ?? '' } : {} };
    void act(() => (old ? put(`projects/${seg(project)}/items/${seg(old.id)}`, body) : post(`projects/${seg(project)}/items`, body))).then((ok) => { if (ok) onClose(true); });
  };
  return (
    <Ask open title={old ? `Change ${old.name}` : 'Add to the project'} yes={old ? 'Save' : 'Add'} blocked={!name.trim() || !value.trim()} onNo={() => onClose(false)} onYes={save}>
      <div style={{ display: 'grid', gap: 12 }}>
        {!old && kinds.length > 1 && <Field label="Kind"><Select value={kind} onChange={(_, d) => { setKind(d.value); setValue(''); }}>{kinds.map((k) => <option key={k} value={k}>{KINDS[k]}</option>)}</Select></Field>}
        {kind === 'extension' ? <Field label="Extension" hint="Its keys stay in the vault. The project only points at it."><Select value={value} onChange={(_, d) => { setValue(d.value); if (!name) setName(extensions?.installed.find((x) => x.id === d.value)?.name ?? ''); }}><option value="">Choose</option>{extensions?.installed.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</Select></Field>
          : <Field label={place ? 'Path' : 'Text'} hint={place ? 'The files stay where they are. The project only points at them.' : 'No passwords or keys.'}>
            {kind === 'note' ? <Textarea rows={8} resize="vertical" value={value} maxLength={20_000} onChange={(_, d) => setValue(d.value)} />
              : <Input value={value} onChange={(_, d) => setValue(d.value)} contentAfter={place && kind !== 'file' && may('computer') ? <Button size="small" appearance="transparent" onClick={() => setPicking(true)}>Choose</Button> : undefined} />}</Field>}
        <Field label="Name"><Input value={name} maxLength={80} onChange={(_, d) => setName(d.value)} /></Field>
        {kind === 'repository' && <><Field label="Merge from" hint="The branch that others work on, such as main."><Input value={more.source ?? ''} onChange={(_, d) => setMore({ ...more, source: d.value })} /></Field>
          <Field label="Merge into" hint="Your branch. Empty means the one that is checked out."><Input value={more.target ?? ''} onChange={(_, d) => setMore({ ...more, target: d.value })} /></Field></>}
      </div>
      {picking && <PlaceDialog kind="folder" start={value} onClose={() => setPicking(false)} onPick={pick} />}
    </Ask>
  );
}

function Items({ project, kinds, title, icon, text, again }: { project: Project; kinds: string[]; title: string; icon?: ComponentType; text: string; again: () => void }) {
  const { act } = useStudio();
  const [asked, setAsked] = useState<ProjectItem | 'new' | null>(null);
  const edit = project.may.includes('edit');
  const found = project.items.filter((i) => kinds.includes(i.kind));
  return (
    <Section title={title} icon={icon} text={text} actions={edit && <Button icon={<AddRegular />} onClick={() => setAsked('new')}>Add</Button>}>
      {found.length === 0 && <Soft>Nothing yet.</Soft>}
      {found.map((i) => <div key={i.id} style={row}><Icon name={SYMBOLS[i.kind] ?? 'folder'} /><div style={wide}><Text weight="semibold">{i.name}</Text> <Badge appearance="outline" size="small">{KINDS[i.kind]}</Badge><br />
        <Soft>{i.value.length > 240 ? `${i.value.slice(0, 240)}…` : i.value}{i.more.source || i.more.target ? `. ${i.more.source || 'main'} into ${i.more.target || 'the branch that is checked out'}` : ''}</Soft>{project.missing[i.id] && <div style={{ marginTop: 4 }}><StateMark group="warning" text={project.missing[i.id] ?? ''} /></div>}</div>
        {edit && <><Button size="small" aria-label={`Change ${i.name}`} onClick={() => setAsked(i)}>Change</Button><Button size="small" aria-label={`Remove ${i.name}`} onClick={() => void act(() => remove(`projects/${seg(project.id)}/items/${seg(i.id)}`), 'Removed from the project. The files are unchanged.').then(again)}>Remove</Button></>}</div>)}
      {asked && <Entry project={project.id} kinds={kinds} old={asked === 'new' ? null : asked} onClose={(changed) => { setAsked(null); if (changed) again(); }} />}
    </Section>
  );
}

/** Text that waits to be saved. It stays while the person looks at another project or page. */
function Instructions({ project, again }: { project: Project; again: () => void }) {
  const { act, pref } = useStudio();
  const key = `draft:project:${project.id}`;
  const [text, setText] = useState(() => sessionStorage.getItem(key) ?? project.instructions);
  const keeps = pref<boolean>('privacy.drafts');
  const changed = text !== project.instructions;
  useEffect(() => { if (changed && keeps) sessionStorage.setItem(key, text); else sessionStorage.removeItem(key); }, [changed, keeps, key, text]);
  const edit = project.may.includes('edit');
  return (
    <Section title="Instructions" icon={InfoRegular} text="What the assistant should keep in mind in every chat of this project. They never give it more rights.">
      <Textarea aria-label="Instructions" rows={6} resize="vertical" maxLength={8000} value={text} disabled={!edit} onChange={(_, d) => setText(d.value)} />
      {edit && <div style={row}><Button appearance="primary" disabled={!changed} onClick={() => void act(() => patch(`projects/${seg(project.id)}`, { instructions: text }), 'Saved.').then(again)}>Save</Button>{changed && <><Button onClick={() => setText(project.instructions)}>Discard</Button><Soft>Not saved yet.</Soft></>}</div>}
    </Section>
  );
}

function Chats({ project }: { project: Project }) {
  const { go } = useStudio();
  const { data } = useData<ChatCard[]>('chats');
  const found = data?.filter((c) => c.project === project.id && !c.archived);
  if (!found) return <Loading />;
  if (!found.length) return <Empty text="No chats in this project yet. Only you see your chats." />;
  return <Card>{found.map((c) => <div key={c.id} style={row}><ChatRegular /><Button appearance="transparent" style={{ ...wide, justifyContent: 'flex-start', textAlign: 'left' }} onClick={() => go(`/chat/${seg(c.id)}`)}>{c.title}</Button><Soft>{ago(c.updated)}</Soft></div>)}</Card>;
}
function AppsOf({ project }: { project: Project }) {
  const s = useCards();
  const { go } = useStudio();
  const { data } = useData<AppCard[]>('apps');
  const found = data?.filter((a) => a.project === project.id && !a.archived);
  if (!found) return <Loading />;
  if (!found.length) return <Empty text="No apps in this project yet. Describe one in a chat of the project, or put one here from My Apps." />;
  return <Columns of="cards">{found.map((a) => <Card key={a.id} className={s.card}><div className={s.head}><Icon name={a.icon} /><Button appearance="transparent" className={s.name} style={{ justifyContent: 'flex-start', padding: 0, minWidth: 0, textAlign: 'left' }} onClick={() => go(`/apps/${seg(a.id)}`)}>{a.name}</Button></div>
    {about(a) && <span className={s.text}>{about(a)}</span>}<div><AppState state={a.state} /></div><Soft>{a.last ? `${a.last.state}, ${ago(a.last.started)}` : a.text}</Soft></Card>)}</Columns>;
}
const ROLES: [string, string][] = [['administrator', 'Administrator'], ['developer', 'Developer'], ['operator', 'Operator'], ['viewer', 'Viewer']];
function People({ project, again }: { project: Project; again: () => void }) {
  const { act } = useStudio();
  const { data: others, again: anew } = useData<{ id: string; name: string }[]>(project.leads ? `projects/${seg(project.id)}/candidates` : null);
  const [who, setWho] = useState('');
  const [role, setRole] = useState('developer');
  const set = (user: string, wanted: string | null) => void act(() => put(`projects/${seg(project.id)}/people/${seg(user)}`, { role: wanted })).then(() => { again(); anew(); });
  return (
    <Section title="People" icon={PeopleRegular} text={project.private ? 'Only these people and the administrators of the workspace see this project.' : 'Everybody in the workspace sees this project. A role here can only narrow what the workspace allows.'}>
      {project.members.map((m) => <div key={m.id} style={row}><Avatar name={m.name} size={28} /><span style={wide}>{m.name}</span>
        {project.leads && m.role !== 'owner' ? <><Select value={m.role} aria-label={`Role of ${m.name}`} onChange={(_, d) => set(m.id, d.value)}>{ROLES.map(([id, name]) => <option key={id} value={id}>{name}</option>)}</Select><Button size="small" aria-label={`Remove ${m.name}`} onClick={() => set(m.id, null)}>Remove</Button></> : <Soft>{m.role}</Soft>}</div>)}
      {project.leads && !!others?.length && <div style={{ ...row, alignItems: 'end' }}><Field label="Person"><Select value={who} onChange={(_, d) => setWho(d.value)}><option value="">Choose</option>{others.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}</Select></Field>
        <Field label="Role"><Select value={role} onChange={(_, d) => setRole(d.value)}>{ROLES.map(([id, name]) => <option key={id} value={id}>{name}</option>)}</Select></Field><Button disabled={!who} onClick={() => { set(who, role); setWho(''); }}>Add</Button></div>}
    </Section>
  );
}
interface Event { at: number; who: string; event: string; detail: string; kind: string; to: string; group: 'good' | 'bad' | 'warning' | 'busy' | 'waiting' | 'neutral' }
function Past({ project }: { project: Project }) {
  const { go } = useStudio();
  const { data } = useData<Event[]>(`projects/${seg(project.id)}/history`);
  if (!data) return <Loading />;
  if (!data.length) return <Empty text="Nothing has happened yet." />;
  return <Card>{data.map((e, n) => <div key={n} style={row}><div style={wide}>{e.kind === 'run' ? <StateMark group={e.group} text={e.event} /> : <Text>{e.event}</Text>}<br /><Soft>{[e.detail, e.who].filter(Boolean).join(', ')}</Soft></div><Soft>{ago(e.at)}</Soft>{e.to && <Button size="small" aria-label={`Open the run of ${e.event}`} onClick={() => go(e.to)}>Open</Button>}</div>)}</Card>;
}
function Options({ project, again }: { project: Project; again: () => void }) {
  const { act, go, may } = useStudio();
  const [name, setName] = useState(project.name);
  const [text, setText] = useState(project.description);
  const [ask, setAsk] = useState<'' | 'copy' | 'archive' | 'delete'>('');
  const [apps, setApps] = useState(false);
  const [typed, setTyped] = useState('');
  const [fate, setFate] = useState('keep');
  const edit = project.may.includes('edit');
  const change = (body: object) => void act(() => patch(`projects/${seg(project.id)}`, body), 'Saved.').then(again);
  return (
    <Columns>
      <Section title="About this project" icon={InfoRegular}>
        <Field label="Name"><Input value={name} maxLength={80} disabled={!edit} onChange={(_, d) => setName(d.value)} /></Field>
        <Field label="What it is for"><Textarea value={text} maxLength={500} disabled={!edit} onChange={(_, d) => setText(d.value)} /></Field>
        {edit && <div><Button disabled={!name.trim() || (name === project.name && text === project.description)} onClick={() => change({ name, description: text })}>Save</Button></div>}
        <Field label="Symbol"><Select value={project.icon} disabled={!edit} onChange={(_, d) => change({ icon: d.value })}>{PICTURES.map(([id, label]) => <option key={id} value={id}>{label}</option>)}</Select></Field>
      </Section>
      <Choices project={project} again={again} />
      <Section title="Privacy" icon={PeopleRegular}>
        <Switch checked={project.private} disabled={!project.leads || !edit} label="Only people of the project see it" onChange={(_, d) => change({ private: d.checked })} />
        <Switch checked={project.personal} disabled={!edit} label="Chats here may use the personal memory of the person who asks" onChange={(_, d) => change({ personal: d.checked })} />
      </Section>
      <Section title="Copy, archive, delete" icon={ArchiveRegular}>
        {may('edit') && <div style={row}><Button icon={<CopyRegular />} onClick={() => setAsk('copy')}>Duplicate</Button><Soft>Instructions and resources are copied. Chats, memory and people are not.</Soft></div>}
        {project.leads && <div style={row}>{project.archived ? <Button icon={<ArchiveRegular />} onClick={() => void act(() => post(`projects/${seg(project.id)}/archive`, { on: false }), 'Restored. Its automations stay off until you switch them on.').then(again)}>Restore</Button> : <Button icon={<ArchiveRegular />} onClick={() => setAsk('archive')}>Archive</Button>}
          <Button icon={<DeleteRegular />} disabled={!project.archived} onClick={() => { setTyped(''); setAsk('delete'); }}>Delete</Button>{!project.archived && <Soft>A project is archived before it can be deleted.</Soft>}</div>}
      </Section>
      <Ask open={ask === 'copy'} title={`Duplicate “${project.name}”?`} yes="Duplicate" onNo={() => setAsk('')} onYes={() => { setAsk(''); void act(async () => { go(`/projects/${seg((await post<{ id: string }>(`projects/${seg(project.id)}/duplicate`, { apps })).id)}`); }); }}>
        <Switch checked={apps} label="Copy its apps too. Each copy needs its own approval." onChange={(_, d) => setApps(d.checked)} /></Ask>
      <Ask open={ask === 'archive'} title={`Archive “${project.name}”?`} text="Its automations are switched off, and nothing in it can be changed until you restore it." yes="Archive" onNo={() => setAsk('')} onYes={() => { setAsk(''); void act(() => post(`projects/${seg(project.id)}/archive`, { on: true }), 'Archived.').then(again); }} />
      <Ask open={ask === 'delete'} danger title={`Delete “${project.name}”?`} text="Its chats, instructions, resources and memory are deleted for good. Folders and repositories on the disk stay." yes="Delete" blocked={typed.trim() !== project.name} onNo={() => setAsk('')} onYes={() => { setAsk(''); void act(() => post(`projects/${seg(project.id)}/delete`, { name: typed, apps: fate }), 'Deleted.').then((ok) => { if (ok) go('/projects'); }); }}>
        <Field label="Its apps"><RadioGroup value={fate} onChange={(_, d) => setFate(d.value)}><Radio value="keep" label="Keep them without a project. Everybody in the workspace can then see them." /><Radio value="delete" label="Delete them too" /></RadioGroup></Field>
        <Field label={`Type “${project.name}” to confirm`}><Input value={typed} onChange={(_, d) => setTyped(d.value)} /></Field></Ask>
    </Columns>
  );
}

/** What starts by itself in this project, and when. */
function Plan({ project }: { project: Project }) {
  const { go } = useStudio();
  const { data, again } = useData<ProjectPlan>(`projects/${seg(project.id)}/plan`);
  if (!data) return <Loading />;
  return (
    <>
      {data.paused && <MessageBar intent="warning"><MessageBarBody>All automations are paused, so nothing starts by itself.</MessageBarBody></MessageBar>}
      <Section title="What starts next" icon={CalendarClockRegular} text={`The next planned start of each automation, within ${data.days} days and in your local time. When a file, a record or another event starts one cannot be known ahead.`}>
        {data.starts.length === 0 && <Soft>Nothing is planned.</Soft>}
        <ul aria-label="What starts next" style={{ listStyle: 'none', margin: 0, padding: 0 }}>{data.starts.map((s) => <li key={s.app} style={row}><Text weight="semibold" style={{ minWidth: 150 }}>{`${dayOf(new Date(s.at * 1000))}, ${timeOf(new Date(s.at * 1000))}`}</Text>
          <Button appearance="transparent" aria-label={`${s.name}, open what starts next`} style={{ ...wide, justifyContent: 'flex-start', textAlign: 'left' }} onClick={() => go(`/apps/${seg(s.app)}`)}>{s.name}</Button></li>)}</ul>
      </Section>
      <AutomationList apps={data.apps} again={again} />
    </>
  );
}
/** What the project decides for its apps, before what each person chose for all of theirs. */
function Choices({ project, again }: { project: Project; again: () => void }) {
  const { act, me } = useStudio();
  const edit = project.may.includes('edit');
  const set = (key: string, value: Json) => void act(() => put(`projects/${seg(project.id)}/preferences/${seg(key)}`, { value }), 'Saved.').then(again);
  return (
    <Section title="Apps of this project" icon={AppsRegular} text="What is chosen here counts for everybody in this project. Otherwise each person has their own setting.">
      {me.schema.filter((p) => p.scopes.includes('project')).map((p) => {
        const now = project.preferences[p.key];
        const options: [string, string][] = p.kind === 'flag' ? [['true', 'Always'], ['false', 'Only for people who chose it']] : p.kind === 'number' ? [...new Set([1, 5, 10, 30, 60, 120, p.high, ...(typeof now === 'number' ? [now] : [])])].sort((a, b) => a - b).map((n) => [String(n), `${n} minutes`]) : p.options;
        const read = (v: string): Json => (v === '' ? null : p.kind === 'flag' ? v === 'true' : p.kind === 'number' ? Number(v) : v);
        return <Field key={p.key} label={p.label} hint={p.help}><Select disabled={!edit} value={now === undefined ? '' : String(now)} onChange={(_, d) => set(p.key, read(d.value))}><option value="">Each person decides</option>{(p.kind === 'flag' ? options.slice(0, 1) : options).map(([v, name]) => <option key={v} value={v}>{name}</option>)}</Select></Field>;
      })}
    </Section>
  );
}

function One({ id }: { id: string }) {
  const { go, query, act } = useStudio();
  const phone = useMedia(PHONE);
  const { data: project, problem, again } = useData<Project>(`projects/${seg(id)}`);
  const asked = query.get('tab') ?? '';
  const tab = PLACES.some(([m]) => m === asked) ? asked : 'overview';
  const open = (m: string) => go(placeOf(id, m));
  if (problem) return <Page title="Project"><MessageBar intent="error"><MessageBarBody>{problem}</MessageBarBody></MessageBar><div><Button onClick={() => go('/projects')}>Back to Projects</Button></div></Page>;
  if (!project) return <Page title="Project"><Loading /></Page>;
  const edit = project.may.includes('edit');
  const side = !phone && <ProjectSide id={id} tab={tab} />;
  const name = PLACES.find(([m]) => m === tab)?.[1] ?? '';
  return (
    <Split side={side}>
      <Page title={tab === 'overview' ? project.name : `${project.name}: ${name}`} text={tab === 'overview' ? project.description || 'No description yet.' : undefined} back={phone ? { label: 'Back to Projects', go: () => go('/projects') } : undefined}
        actions={edit && <Button appearance="primary" icon={<AddRegular />} onClick={() => go(`/chat?project=${encodeURIComponent(id)}`)}>New chat</Button>}
        tools={phone && <div style={{ overflowX: 'auto', maxWidth: '100%' }}><TabList selectedValue={tab} onTabSelect={(_, d) => open(String(d.value))}>{PLACES.map(([m, label]) => <Tab key={m} value={m}>{label}</Tab>)}</TabList></div>}>
        {project.archived && <MessageBar intent="warning" layout="multiline"><MessageBarBody>This project is archived. Nothing in it runs by itself or can be changed.</MessageBarBody>{project.leads && <MessageBarActions><Button size="small" onClick={() => void act(() => post(`projects/${seg(id)}/archive`, { on: false }), 'Restored. Its automations stay off until you switch them on.').then(again)}>Restore</Button></MessageBarActions>}</MessageBar>}
        {tab === 'overview' && <><Instructions key={id} project={project} again={again} /><Heading>Apps</Heading><AppsOf project={project} /><Heading>Chats</Heading><Chats project={project} /></>}
        {tab === 'chats' && <Chats project={project} />}
        {tab === 'apps' && <AppsOf project={project} />}
        {tab === 'automations' && <Plan project={project} />}
        {tab === 'resources' && <Items project={project} kinds={['repository', 'folder', 'file', 'extension']} title="Resources" icon={FolderRegular} text="Repositories, folders, files and connections that chats of this project can name. Say “the project repositories” and they are filled in." again={again} />}
        {tab === 'knowledge' && <><Items project={project} kinds={['note']} title="Knowledge" text="Texts that the assistant uses when they fit the question." again={again} /><Items project={project} kinds={['variable']} title="Variables" text="Names with a value, such as the region or the address of a test system." again={again} /></>}
        {tab === 'memory' && <Remembered scope="project" place={id} title="What the assistant remembers in this project" text="Everybody in the project sees it, and no other project gets it. Say “remember that …” in a chat of the project to add to it." edit={edit} />}
        {tab === 'people' && <People project={project} again={again} />}
        {tab === 'history' && <Past project={project} />}
        {tab === 'settings' && <Options key={id} project={project} again={again} />}
      </Page>
    </Split>
  );
}

export default function Projects({ id }: { id: string }) {
  const s = useCards();
  const { go, act, may } = useStudio();
  const { data, again } = useData<ProjectCard[]>('projects');
  const [find, setFind] = useState('');
  const [archived, setArchived] = useState(false);
  const [making, setMaking] = useState(false);
  const [name, setName] = useState('');
  const [text, setText] = useState('');
  const [hidden, setHidden] = useState(false);
  if (id) return <One key={id} id={id} />;
  if (!data) return <Page title="Projects"><Loading /></Page>;
  const shown = data.filter((p) => p.archived === archived && `${p.name} ${p.description}`.toLowerCase().includes(find.toLowerCase()));
  const create = () => { setMaking(false); void act(async () => { const made = await post<{ id: string }>('projects', { name, description: text, private: hidden }); again(); go(`/projects/${seg(made.id)}`); }); };
  return (
    <Page title="Projects" text="What belongs together: chats, apps, repositories, knowledge and people. Apps and chats work without a project too."
      actions={may('edit') && <Button appearance="primary" icon={<AddRegular />} onClick={() => { setName(''); setText(''); setHidden(false); setMaking(true); }}>New project</Button>}
      tools={<><Find main value={find} onFind={setFind} label="Search projects" /><TabList size="small" selectedValue={archived} onTabSelect={(_, d) => setArchived(d.value === true)}><Tab value={false}>Current</Tab><Tab value={true}>Archived</Tab></TabList></>}>
      {shown.length === 0 && <Empty text={archived ? 'Nothing is archived.' : find ? 'No project fits.' : 'You have no projects yet.'} />}
      <Columns of="cards">{shown.map((p) => <Card key={p.id} className={s.card}><div className={s.head}><Icon name={p.icon} /><Button appearance="transparent" className={s.name} style={{ justifyContent: 'flex-start', padding: 0, minWidth: 0, textAlign: 'left' }} onClick={() => go(`/projects/${seg(p.id)}`)}>{p.name}</Button></div>
        <span className={s.text}>{p.description}</span><Soft>{p.apps} {p.apps === 1 ? 'app' : 'apps'}{p.private ? ', private' : ''}, {ago(p.updated)}</Soft></Card>)}</Columns>
      <Ask open={making} title="New project" yes="Create" blocked={!name.trim()} onNo={() => setMaking(false)} onYes={create}><div style={{ display: 'grid', gap: 12 }}>
        <Field label="Name"><Input value={name} maxLength={80} onChange={(_, d) => setName(d.value)} /></Field><Field label="What it is for"><Textarea value={text} maxLength={500} onChange={(_, d) => setText(d.value)} /></Field>
        <Switch checked={hidden} label="Only people of the project see it" onChange={(_, d) => setHidden(d.checked)} /></div></Ask>
    </Page>
  );
}
