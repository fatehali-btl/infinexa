import { Button, Card, Field, Input, Menu, MenuDivider, MenuItem, MenuList, MenuPopover, MenuTrigger, Select, Tab, TabList, useArrowNavigationGroup } from '@fluentui/react-components';
import {
  AddRegular, ArchiveRegular, ArrowDownloadRegular, BookmarkRegular, ArrowUploadRegular, BriefcaseRegular, ChevronDownRegular, CopyRegular, DeleteRegular, FlowRegular, FolderRegular, GridRegular, MoreHorizontalRegular, OpenRegular, PinFilled, PinRegular, RenameRegular, ShareRegular, SparkleRegular,
} from '@fluentui/react-icons';
import { useRef, useState } from 'react';
import { get, patch, post, remove, seg } from '../api';
import { useCommand } from '../commands';
import { about, ago, AppState, Ask, Empty, Icon, Loading, Soft } from '../parts';
import { Columns, Find, Page } from '../layout';
import { useData, useStudio } from '../studio';
import type { AppCard, ProjectCard } from '../types';
import { useCards } from './Home';

interface Loose { id: string; name: string; when: string; steps: number }
type Asked = { what: 'rename' | 'group' | 'project' | 'share' | 'delete'; app: AppCard } | null;
export default function Apps() {
  const s = useCards();
  const { me, go, act, may, pref, query } = useStudio();
  const { data, again } = useData<AppCard[]>('apps');
  const { data: projects } = useData<ProjectCard[]>('projects');
  const [inside, setInside] = useState('');
  const [find, setFind] = useState('');
  const [archived, setArchived] = useState(false);
  const [group, setGroup] = useState(query.get('group') ?? '');
  const [asked, setAsked] = useState<Asked>(null);
  const [text, setText] = useState('');
  const [menu, setMenu] = useState('');
  const [marked, setMarked] = useState('');
  const [loose, setLoose] = useState<Loose[] | null>(null);
  const file = useRef<HTMLInputElement>(null);
  const arrows = useArrowNavigationGroup({ axis: 'both' });
  const edit = may('edit');
  const open = (what: NonNullable<Asked>['what'], app: AppCard) => { setText(what === 'rename' ? app.name : what === 'group' ? app.category : what === 'project' ? app.project : ''); setAsked({ what, app }); };
  const duplicate = (a: AppCard) => void act(() => post(`apps/${seg(a.id)}/duplicate`), 'Duplicated. The copy needs its own approval.').then(again);
  const one = data?.find((a) => a.id === marked);
  useCommand('app.rename', one && edit ? () => open('rename', one) : null);
  useCommand('app.duplicate', one && edit ? () => duplicate(one) : null);
  if (!data) return <Page title="My Apps"><Loading /></Page>;
  const groups = [...new Set(data.map((a) => a.category).filter(Boolean))].sort((a, b) => a.localeCompare(b));
  const chosen = groups.includes(group) ? group : '';
  const named = pref<string>('apps.sort') === 'name';
  const shown = data.filter((a) => a.archived === archived && (!chosen || a.category === chosen) && (!inside || a.project === inside) && `${a.name} ${a.description} ${a.category}`.toLowerCase().includes(find.toLowerCase()))
    .sort((a, b) => Number(b.pinned) - Number(a.pinned) || (named ? a.name.localeCompare(b.name) : b.updated - a.updated));
  const mark = (a: AppCard, body: object) => void act(() => patch(`apps/${seg(a.id)}`, body)).then(again);
  const elsewhere = me.workspaces.filter((w) => w.id !== me.workspace);
  const answer = () => {
    const now = asked;
    setAsked(null);
    if (now?.what === 'rename') mark(now.app, { name: text });
    if (now?.what === 'group') mark(now.app, { category: text.trim() });
    if (now?.what === 'project') mark(now.app, { project: text });
    if (now?.what === 'share') void act(() => post(`apps/${seg(now.app.id)}/share`, { workspace: text }), 'A copy is in the other workspace. It has no settings and needs its own approval.');
    if (now?.what === 'delete') void act(() => remove(`apps/${seg(now.app.id)}`)).then(again);
  };
  return (
    <Page title="My Apps" text="Each app has its own interface and steps. Opening one does not ask the assistant again."
      actions={edit && <><Button icon={<ArrowUploadRegular />} onClick={() => file.current?.click()}>Import</Button>
        <Menu><MenuTrigger disableButtonEnhancement><Button appearance="primary" icon={<AddRegular />}>New app <ChevronDownRegular /></Button></MenuTrigger><MenuPopover><MenuList>
          <MenuItem icon={<SparkleRegular />} onClick={() => go('/chat')}>Describe it to the assistant</MenuItem>
          <MenuItem icon={<GridRegular />} onClick={() => go('/templates')}>From a template</MenuItem>
          <MenuItem icon={<FlowRegular />} onClick={() => void act(async () => setLoose(await get<Loose[]>('automations')))}>From an earlier automation</MenuItem>
          <MenuItem icon={<ArrowUploadRegular />} onClick={() => file.current?.click()}>From a file</MenuItem>
        </MenuList></MenuPopover></Menu></>}
      tools={<>
        <Find main value={find} onFind={setFind} label="Search apps" />
        {groups.length > 0 && <Select value={chosen} aria-label="Group" onChange={(_, d) => setGroup(d.value)}><option value="">All groups</option>{groups.map((g) => <option key={g}>{g}</option>)}</Select>}
        {!!projects?.length && <Select value={inside} aria-label="Project" onChange={(_, d) => setInside(d.value)}><option value="">All projects</option>{projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select>}
        <TabList size="small" selectedValue={archived} onTabSelect={(_, d) => setArchived(d.value === true)}><Tab value={false}>Current</Tab><Tab value={true}>Archived</Tab></TabList>
      </>}>
      <input ref={file} type="file" accept=".json,application/json" hidden onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) void act(async () => { const made = await post<AppCard>('import', await f.text()); go(`/apps/${seg(made.id)}`); }, 'Imported. Fill in its settings, then approve it.'); }} />
      {shown.length === 0 && <Empty text={archived ? 'Nothing is archived.' : find || chosen || inside ? 'No app fits.' : 'You have no apps yet. Say what should happen by itself, and the assistant builds one.'}>{!archived && !find && !chosen && !inside && edit && <Button appearance="primary" onClick={() => go('/chat')}>Start a chat</Button>}</Empty>}
      <Columns of="cards" {...arrows}>
        {shown.map((a) => (
          <Card key={a.id} className={s.card} onFocus={() => setMarked(a.id)} onContextMenu={(e) => { if (edit) { e.preventDefault(); setTimeout(() => setMenu(a.id)); } }}>
            <div className={s.head}><Icon name={a.icon} /><Button appearance="transparent" className={s.name} style={{ justifyContent: 'flex-start', padding: 0, minWidth: 0, textAlign: 'left' }} onClick={() => go(`/apps/${seg(a.id)}`)}>{a.name}</Button>{a.pinned && <PinFilled aria-label="Pinned" />}
              {edit && <Menu open={menu === a.id} onOpenChange={(_, d) => setMenu(d.open ? a.id : '')}><MenuTrigger disableButtonEnhancement><Button size="small" appearance="subtle" icon={<MoreHorizontalRegular />} aria-label={`More for ${a.name}`} /></MenuTrigger>
                <MenuPopover><MenuList>
                  <MenuItem icon={<OpenRegular />} onClick={() => go(`/apps/${seg(a.id)}`)}>Open</MenuItem>
                  <MenuItem icon={<SparkleRegular />} onClick={() => void act(async () => { go(`/chat/${seg((await post<{ id: string }>(`chats?app_id=${encodeURIComponent(a.id)}`)).id)}`); })}>Change with the assistant</MenuItem>
                  <MenuItem icon={<RenameRegular />} onClick={() => open('rename', a)}>Rename</MenuItem>
                  <MenuItem icon={<PinRegular />} onClick={() => mark(a, { pinned: !a.pinned })}>{a.pinned ? 'Unpin' : 'Pin'}</MenuItem>
                  <MenuItem icon={<FolderRegular />} onClick={() => open('group', a)}>Put in a group</MenuItem>
                  {!!projects?.length && <MenuItem icon={<BriefcaseRegular />} onClick={() => open('project', a)}>Put in a project</MenuItem>}
                  <MenuItem icon={<CopyRegular />} onClick={() => duplicate(a)}>Duplicate</MenuItem>
                  <MenuItem icon={<BookmarkRegular />} onClick={() => void act(() => post(`apps/${seg(a.id)}/template`, { name: a.name }), 'Saved under Templates. Folders and addresses are asked again.')}>Save as a template</MenuItem><MenuDivider />
                  {elsewhere.length > 0 && <MenuItem icon={<ShareRegular />} onClick={() => open('share', a)}>Share with another workspace</MenuItem>}
                  <MenuItem icon={<ArrowDownloadRegular />} onClick={() => { location.href = `/api/apps/${seg(a.id)}/file`; }}>Export</MenuItem>
                  <MenuItem icon={<ArchiveRegular />} onClick={() => mark(a, { archived: !a.archived })}>{a.archived ? 'Restore' : 'Archive'}</MenuItem>
                  {a.archived && <MenuItem icon={<DeleteRegular />} onClick={() => open('delete', a)}>Delete</MenuItem>}
                </MenuList></MenuPopover></Menu>}
            </div>
            {about(a) && <span className={s.text}>{about(a)}</span>}<div><AppState state={a.state} /></div><Soft>{a.project ? `${projects?.find((p) => p.id === a.project)?.name ?? 'Project'}. ` : ''}{a.category ? `${a.category}. ` : ''}{a.last ? `${a.last.state}, ${ago(a.last.started)}` : a.text}</Soft>
          </Card>
        ))}
      </Columns>
      <Ask open={asked?.what === 'delete'} danger title={`Delete “${asked?.app.name}”?`} text="The app disappears and cannot be restored. Its past runs stay in the records of this computer." yes="Delete" onNo={() => setAsked(null)} onYes={answer} />
      <Ask open={asked?.what === 'rename'} title="Rename app" yes="Rename" blocked={!text.trim()} onNo={() => setAsked(null)} onYes={answer}><Input value={text} onChange={(_, d) => setText(d.value)} aria-label="Name" style={{ width: '100%' }} /></Ask>
      <Ask open={asked?.what === 'group'} title="Put in a group" yes="Save" onNo={() => setAsked(null)} onYes={answer}>
        <Field label="Group" hint="Empty takes the app out of its group."><Input value={text} maxLength={40} list="known-groups" onChange={(_, d) => setText(d.value)} /></Field><datalist id="known-groups">{groups.map((g) => <option key={g} value={g} />)}</datalist></Ask>
      <Ask open={asked?.what === 'project'} title="Put in a project" yes="Save" onNo={() => setAsked(null)} onYes={answer}>
        <Field label="Project" hint="The people of the project can see the app. Without a project everybody in the workspace can."><Select value={text} onChange={(_, d) => setText(d.value)}><option value="">No project</option>{projects?.filter((p) => p.may.includes('edit') || p.id === text).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select></Field></Ask>
      <Ask open={asked?.what === 'share'} title="Share with another workspace" yes="Share a copy" blocked={!text} onNo={() => setAsked(null)} onYes={answer}>
        <Field label="Workspace" hint="It gets a copy of the steps and the interface. Your settings, runs and approval stay here."><Select value={text} onChange={(_, d) => setText(d.value)}><option value="">Choose</option>{elsewhere.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}</Select></Field></Ask>
      <Ask open={!!loose} title="Make an app from an automation" yes="Close" onNo={() => setLoose(null)} onYes={() => setLoose(null)}>
        {loose?.length === 0 && <Soft>There are no automations without an app.</Soft>}
        {loose?.map((x) => <div key={x.id} style={{ display: 'flex', gap: 8, alignItems: 'center', padding: '4px 0' }}><span style={{ flex: 1 }}>{x.name}<br /><Soft>{x.when}, {x.steps} {x.steps === 1 ? 'step' : 'steps'}</Soft></span><Button size="small" aria-label={`Use ${x.name}`} onClick={() => void act(async () => { const made = await post<AppCard>(`automations/${seg(x.id)}/app`); setLoose(null); go(`/apps/${seg(made.id)}`); })}>Use</Button></div>)}</Ask>
    </Page>
  );
}
