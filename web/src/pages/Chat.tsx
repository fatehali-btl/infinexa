/** Conversation on the left, the app that comes out of it on the right. */
import {
  Button, Input, useArrowNavigationGroup, makeStyles, Menu, MenuItem, MenuList, MenuPopover, MenuTrigger, mergeClasses, MessageBar, MessageBarActions, MessageBarBody, Select, Spinner, Text, Textarea, tokens, Tooltip,
} from '@fluentui/react-components';
import {
  AddRegular, ArchiveRegular, ArrowDownRegular, ArrowRepeatAllRegular, AttachRegular, ChatRegular, ClockRegular, DeleteRegular, DismissRegular, EyeRegular, FolderAddRegular, FolderRegular, MoreHorizontalRegular, PanelLeftRegular, PanelRightRegular, PinFilled, PinRegular, RenameRegular, SendRegular, StopRegular, WarningRegular,
} from '@fluentui/react-icons';
import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { get, patch, post, put, remove, seg } from '../api';
import { useCommand } from '../commands';
import { Ask, Icon, Loading, Prompt, Soft, StateMark, Views } from '../parts';
import { useKept } from '../kept';
import { Find, Sidebar, SideItem } from '../layout';
import { useData, useStudio } from '../studio';
import type { AppDetail, Run, RunCard, Chat as ChatData, ChatCard, Definition, DraftSteps, ProjectCard, Values } from '../types';
import { AppView } from '../view/AppView';
import { DataPlan } from '../view/DataPlan';
import { PlaceDialog } from '../view/fields';
import { Shared } from '../view/Shared';
import { Splitter, useWidth } from '../view/Splitter';
import { Attached, Talk, useFollow, useTalk } from '../view/Talk';
import { moved } from '../writing';

const FlowPicture = lazy(() => import('../view/Flow'));
/** Example requests, each with the icon of what it is about. */
const EXAMPLES: [string, typeof ArrowRepeatAllRegular][] = [
  ['I have five repositories. Every morning at 9 AM, reverse merge them, skip dirty repositories and show me a consolidated report.', ArrowRepeatAllRegular],
  ['Check my websites every 5 minutes and tell me when one is slow.', WarningRegular],
  ['Open my work apps on weekdays at 9 AM.', ClockRegular],
  ['Every evening copy my documents to a backup folder and show me a report.', FolderRegular],
];
const useStyles = makeStyles({
  // The widths come from the person. A narrow window gives the middle its room first.
  frame: { position: 'relative', display: 'flex', height: '100%', minHeight: 0 },
  // In a narrow window the app lies over the whole chat when it is asked for, so that both can be read.
  narrow: { display: 'none', '@media (max-width: 900px)': { display: 'inline-flex' } },
  over: { '@media (max-width: 900px)': { position: 'absolute', inset: 0, zIndex: 6, display: 'flex', width: 'auto !important', maxWidth: 'none !important' } },
  panel: { position: 'relative', display: 'flex', flexDirection: 'column', flexShrink: 0, minHeight: 0, '@media (max-width: 900px)': { display: 'none' } },
  sideApp: { '@media (max-width: 1200px)': { display: 'none' } },
  open: { '@media (max-width: 1200px)': { display: 'flex', position: 'absolute', zIndex: 5, top: '48px', bottom: 0, left: 0, maxWidth: '80vw', backgroundColor: tokens.colorNeutralBackground1, boxShadow: tokens.shadow28 } },
  // The menu of a chat appears where the pointer or the keyboard is.
  item: { position: 'relative', '& > .fui-Button': { position: 'absolute', right: '6px', top: '8px', opacity: 0 }, ':hover > .fui-Button, :focus-within > .fui-Button, & > .fui-Button[aria-expanded=true]': { opacity: 1 }, '@media (hover: none)': { '& > .fui-Button': { opacity: 1 } }, '& > button:first-child': { paddingRight: '36px' } },
  group: { padding: '8px 12px 4px' },
  // Chats about the same words, found without AI. Only those the person may see are offered.
  // The titles wrap inside their buttons, so that nothing is cut off: a sideways scroll would clip them, and the sizes test counts that as cut off.
  related: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '6px', padding: '6px 16px', borderBottom: `1px solid ${tokens.colorNeutralStroke2}`, '& > button': { maxWidth: '100%', height: 'auto', minHeight: '32px', whiteSpace: 'normal', textAlign: 'start' }, '& > span': { flexShrink: 0 } },
  bar: { display: 'flex', alignItems: 'center', gap: '8px', minHeight: '48px', padding: '0 16px', borderBottom: `1px solid ${tokens.colorNeutralStroke2}`, flexShrink: 0, '& > button': { flexShrink: 0 }, '@media (max-width: 760px)': { flexWrap: 'wrap', gap: '4px 8px', padding: '4px 12px' } },
  title: { flex: '1 1 60px', minWidth: 0, margin: 0, fontSize: tokens.fontSizeBase400, lineHeight: tokens.lineHeightBase400, fontWeight: tokens.fontWeightSemibold, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' },
  // A new chat has question, box and examples together in the middle, as people know it from other assistants.
  fresh: { justifyContent: 'safe center', overflowY: 'auto', paddingBottom: '6vh' },
  still: { flex: '0 0 auto', overflowY: 'visible' },
  middle: { display: 'flex', flexDirection: 'column', minHeight: 0, minWidth: 0, flex: '1 1 320px', position: 'relative' },
  room: { display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0, position: 'relative' },
  ask: { margin: '10px 0 4px', fontSize: tokens.fontSizeHero700, lineHeight: tokens.lineHeightHero700, fontWeight: tokens.fontWeightSemibold },
  scroll: { flex: 1, overflowY: 'auto', padding: '16px', minHeight: 0 },
  column: { margin: '0 auto', width: '100%', display: 'flex', flexDirection: 'column', gap: '16px' },
  composer: { padding: '8px 16px 14px' },
  // One line at every width: the status gives way first, and Send keeps its place at the end.
  // What does not fit beside the draft becomes a symbol. The title and the name for screen readers stay.
  tray: { containerType: 'inline-size', display: 'flex', gap: '6px', alignItems: 'center', minWidth: 0, '& > button': { flexShrink: 0 } },
  send: { flexShrink: 0, '@container (max-width: 400px)': { minWidth: '32px', padding: '5px', '& > span:last-child:not(:first-child)': { display: 'none' }, '& .fui-Button__icon': { marginRight: 0 } } },
  who: { flex: '0 1 auto', minWidth: '96px' },
  model: { flex: '0 1 auto', minWidth: '84px', '@media (max-width: 760px)': { display: 'none' } },
  status: { flex: '0 1 auto', minWidth: '16px', overflow: 'hidden', color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase200, whiteSpace: 'nowrap', '@container (max-width: 560px)': { flex: '0 0 16px' }, '& > span': { maxWidth: '100%' }, '& > span > span:last-child': { overflow: 'hidden', textOverflow: 'ellipsis' } },
  examples: { display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: '8px', width: '100%', maxWidth: '760px', margin: '4px auto 0', padding: '0 16px', boxSizing: 'border-box', flexShrink: 0, '@media (max-width: 760px)': { gridTemplateColumns: 'minmax(0, 1fr)' } },
  example: { display: 'flex', alignItems: 'flex-start', gap: '10px', padding: '12px 14px', textAlign: 'start', fontFamily: 'inherit', fontSize: tokens.fontSizeBase300, lineHeight: tokens.lineHeightBase300, color: tokens.colorNeutralForeground1, backgroundColor: tokens.colorNeutralBackground1, border: `1px solid ${tokens.colorNeutralStroke2}`, borderRadius: tokens.borderRadiusLarge, cursor: 'pointer', ':hover': { backgroundColor: tokens.colorNeutralBackground1Hover, border: `1px solid ${tokens.colorNeutralStroke1}` }, ':active': { backgroundColor: tokens.colorNeutralBackground1Pressed }, ':focus-visible': { outline: `2px solid ${tokens.colorStrokeFocus2}`, outlineOffset: '2px' } },
  exampleIcon: { flexShrink: 0, marginTop: '2px', fontSize: tokens.fontSizeBase500, color: tokens.colorBrandForeground1 },
  // On a phone it stands in a line of its own, so that the name of the chat keeps its room.
  project: { flex: '0 1 180px', minWidth: '90px', '@media (max-width: 760px)': { order: 1, flex: '1 0 100%' } },
  down: { position: 'absolute', bottom: '130px', left: '50%', transform: 'translateX(-50%)' },
  // Hidden, not removed: what was just typed is still on its way to the server.
  gone: { display: 'none' },
  app: { flex: 1, borderLeft: `1px solid ${tokens.colorNeutralStroke2}`, overflowY: 'auto', minHeight: 0, padding: '16px', backgroundColor: tokens.colorNeutralBackground1, display: 'flex', flexDirection: 'column', gap: '12px' },
  row: { display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' },
});

/** Wide windows show the list beside the chat, as long as the person wants it. Narrow ones lay it over the chat when asked. */
function List({ id, title, open, app }: { id: string; title: string; open: boolean; app: boolean }) {
  const s = useStyles();
  const { go, act, pref, setPref } = useStudio();
  const arrows = useArrowNavigationGroup({ axis: 'both', circular: true });
  const size = useWidth(pref<number>('chat.list_width'), (n) => void act(() => setPref('chat.list_width', n)), 180, 480);
  const [find, setFind] = useState('');
  const [archived, setArchived] = useState(false);
  const [rename, setRename] = useState<ChatCard | null>(null);
  const [gone, setGone] = useState<ChatCard | null>(null);
  const [name, setName] = useState('');
  const { data: stored, again } = useData<ChatCard[]>(`chats?search=${encodeURIComponent(find)}`);
  // The open chat gets its name with the first message, a moment before the list is read again.
  const data = stored?.map((c) => (c.id === id && title && c.title === 'New chat' ? { ...c, title } : c));
  const { data: projects } = useData<ProjectCard[]>('projects');
  const [marked, setMarked] = useState('');
  const named = data?.find((c) => c.id === (marked || id));
  useCommand('app.rename', named ? () => { setName(named.title); setRename(named); } : null);
  const mark = (c: ChatCard, body: object) => void act(() => patch(`chats/${seg(c.id)}`, body)).then(again);
  if (!open && !pref<boolean>('chat.list')) return null;
  const row = (c: ChatCard) => (
    <div key={c.id} className={s.item}>
      <SideItem icon={c.pinned ? PinFilled : ChatRegular} text={c.title} more={c.project ? <Soft>{projects?.find((p) => p.id === c.project)?.name}</Soft> : undefined} title={c.title} on={c.id === id} onClick={() => go(`/chat/${seg(c.id)}`)} onFocus={() => setMarked(c.id)} />
      <Menu><MenuTrigger disableButtonEnhancement><Button size="small" appearance="subtle" icon={<MoreHorizontalRegular />} aria-label={`More for ${c.title}`} /></MenuTrigger>
        <MenuPopover><MenuList>
          <MenuItem icon={<PinRegular />} onClick={() => mark(c, { pinned: !c.pinned })}>{c.pinned ? 'Unpin' : 'Pin'}</MenuItem>
          <MenuItem icon={<RenameRegular />} onClick={() => { setName(c.title); setRename(c); }}>Rename</MenuItem>
          <MenuItem icon={<ArchiveRegular />} onClick={() => mark(c, { archived: !c.archived })}>{c.archived ? 'Restore' : 'Archive'}</MenuItem>
          <MenuItem icon={<DeleteRegular />} onClick={() => setGone(c)}>Delete</MenuItem>
        </MenuList></MenuPopover></Menu>
    </div>
  );
  const chats = (data ?? []).filter((c) => c.archived === archived);
  const [pinned, others] = [chats.filter((c) => c.pinned), chats.filter((c) => !c.pinned)];
  return (
    <div className={mergeClasses(s.panel, app && s.sideApp, open && s.open)} style={{ width: size.width }}>
    <Splitter label="Width of the list of chats" side="right" size={size} />
    <Sidebar title={archived ? 'Archived chats' : 'Chats'} label="Chats" width="100%" listProps={arrows}
      tools={<><Button appearance="primary" icon={<AddRegular />} style={{ width: '100%' }} onClick={() => go('/chat')}>New chat</Button><Find main value={find} onFind={setFind} label="Search chats" style={{ width: '100%' }} /></>}
      foot={<SideItem icon={archived ? ChatRegular : ArchiveRegular} text={archived ? 'Show current chats' : 'Show archived chats'} onClick={() => setArchived(!archived)} />}>
      {pinned.length > 0 && <div className={s.group}><Soft>Pinned</Soft></div>}{pinned.map(row)}
      {others.length > 0 && <div className={s.group}><Soft>Recent</Soft></div>}{others.map(row)}
      {!!data && chats.length === 0 && <div className={s.group}><Soft>{find ? 'No chat fits.' : archived ? 'Nothing is archived.' : 'No chats yet.'}</Soft></div>}
    </Sidebar>
      <Ask open={!!rename} title="Rename chat" yes="Rename" blocked={!name.trim()} onNo={() => setRename(null)} onYes={() => { if (rename) mark(rename, { name }); setRename(null); }}><Input value={name} onChange={(_, d) => setName(d.value)} aria-label="Name" style={{ width: '100%' }} /></Ask>
      <Ask open={!!gone} danger title="Delete this chat?" text="Its messages are deleted for good. Apps that you saved stay." yes="Delete" onNo={() => setGone(null)} onYes={() => { const c = gone; setGone(null); if (c) void act(() => remove(`chats/${seg(c.id)}`)).then((ok) => { again(); if (ok && c.id === id) go('/chat'); }); }} />
    </div>
  );
}

function DraftPanel({ id, chat, again, shown, over, onHide }: { id: string; chat: ChatData; again: () => void; shown: boolean; over: boolean; onHide: () => void }) {
  const s = useStyles();
  const { act, go, setDirty, pref, setPref, tell } = useStudio();
  const size = useWidth(pref<number>('chat.details_width'), (n) => void act(() => setPref('chat.details_width', n)), 300, 900);
  const draft = chat.draft;
  const [values, setValues] = useState<Values>(draft?.values ?? {});
  const [known, setKnown] = useState(draft);
  const [tab, setTab] = useState('');
  const [technical, setTechnical] = useState(pref<string>('apps.view') === 'technical');
  const [steps, setSteps] = useState<DraftSteps | null>(null);
  // A new answer of the assistant brings new values. What the person typed goes to the server first, so nothing is lost.
  if (draft && JSON.stringify(draft) !== JSON.stringify(known)) { setKnown(draft); setValues(draft.values); }
  const { data: runs } = useData<RunCard[]>(draft?.saved ? `apps/${seg(draft.saved)}/runs` : null);
  const { data: run } = useData<Run>(runs?.[0] ? `runs/${seg(runs[0].id)}` : null);
  const definition = draft?.definition as Definition;
  const changed = JSON.stringify(values) !== JSON.stringify(known?.values);
  useEffect(() => {
    let current = true;
    const timer = setTimeout(() => {
      post<DraftSteps>('draft', { definition, values }).then((d) => { if (current) setSteps(d); }, (e: Error) => { if (current) setSteps({ workflow: null, gaps: [], problems: [e.message], lines: [] }); });
      if (changed) void post(`chats/${seg(id)}/answers`, { values }).catch(() => undefined);
    }, 350);
    return () => { current = false; clearTimeout(timer); };
  }, [definition, values, changed, id]);
  useEffect(() => { setDirty('draft', changed); return () => setDirty('draft', false); }, [changed, setDirty]);
  if (!draft) return null;
  const save = () => void act(async () => {
    const body = { definition, values, conversation: id };
    const saved = draft.saved ? await put<AppDetail>(`apps/${seg(draft.saved)}`, body) : await post<AppDetail>('apps', body);
    setDirty('draft', false);
    tell(draft.saved ? `Version ${saved.version} is saved.` : 'Saved as an app.', 'success');
    if (draft.saved) again(); else go(`/apps/${seg(saved.id)}`);
  });
  const missing = steps?.gaps ?? [];
  return (
    <div className={mergeClasses(s.panel, !shown && s.gone, over && s.over)} style={{ width: size.width, maxWidth: '62%' }}>
    <Splitter label="Width of the draft" side="left" size={size} />
    <section className={s.app} aria-label="App from this chat">
      <div className={s.row} style={{ flexWrap: 'nowrap', alignItems: 'flex-start' }}>
        <Icon name={definition.icon} /><div style={{ flex: 1, minWidth: 0 }}><Text as="h2" size={400} weight="semibold" block style={{ margin: 0 }}>{definition.name}</Text><Soft>{draft.saved ? (draft.pending || changed ? 'Changes are not applied yet' : 'Saved') : 'Draft, not saved yet'}{steps?.when ? `. ${steps.when}` : ''}</Soft></div>
        <Tooltip content="Hide the draft" relationship="label"><Button size="small" appearance="subtle" icon={<DismissRegular />} onClick={onHide} /></Tooltip>
      </div>
      <div className={s.row}>
        <Button size="small" appearance="primary" disabled={!!draft.saved && !draft.pending && !changed} onClick={save}>{draft.saved ? 'Apply changes' : 'Save as App'}</Button>
        <Views technical={technical} onChange={setTechnical} />
        {draft.saved && <Button size="small" onClick={() => go(`/apps/${seg(draft.saved)}`)}>Open app</Button>}
      </div>
      {missing.length > 0 && <MessageBar intent="info"><MessageBarBody>Still missing: {[...new Set(missing.map((g) => (g.column ? `${g.label}` : g.label)))].slice(0, 4).join(', ')}. You can save it and fill this in later.</MessageBarBody></MessageBar>}
      {steps?.problems.map((p) => <MessageBar key={p} intent="warning"><MessageBarBody>{p}</MessageBarBody></MessageBar>)}
      {technical
        ? steps?.workflow ? <><Suspense fallback={<Spinner />}><FlowPicture steps={steps.workflow.steps} run={null} when={steps.when ?? ''} /></Suspense>{steps.lines.map((l) => <div key={l.id}><Text weight="semibold">{l.title}</Text><br /><Soft>{l.settings}</Soft></div>)}</> : <Soft>The steps appear here as soon as nothing is missing.</Soft>
        : <>
          {definition.data && <DataPlan model={definition.data} />}
          {definition.steps.length > 0 && <AppView definition={definition} values={values} onValues={setValues} app={draft.saved} run={run} runs={runs ?? []} gaps={missing} onOpenRun={(r) => go(`/activity/${seg(r)}`)} tab={tab} onTab={setTab} />}
        </>}
    </section></div>
  );
}

/** Who answers, with which model, and whether it can answer now. A paid one can be chosen only after its costs were agreed to, in Settings. */
function Models() {
  const s = useStyles();
  const { act, may, go } = useStudio();
  const { data, again } = useData<{ providers: { name: string; title: string; ready: boolean; text: string; paid: boolean; agreed: boolean; streams: boolean }[]; provider: string; model: string }>('models');
  const { data: models } = useData<string[]>(data ? `models/${seg(data.provider)}` : null);
  if (!data) return <Spinner size="extra-tiny" aria-label="Checking the assistant" title="Checking the assistant" />;
  const choose = (body: object) => void act(() => put('models', body)).then(again);
  const chosen = data.providers.find((p) => p.name === data.provider);
  const about = chosen ? `${chosen.text}${chosen.ready && !chosen.streams ? '. Answers come in one piece' : ''}` : '';
  return (
    <>
      <Select size="small" className={s.who} aria-label="Who answers" value={data.provider} disabled={!may('manage')} onChange={(_, d) => { const p = data.providers.find((x) => x.name === d.value); if (p?.paid && !p.agreed) go('/settings?group=Assistant'); else choose({ provider: d.value }); }}>
        {data.providers.map((p) => <option key={p.name} value={p.name} disabled={!p.ready && p.name !== data.provider}>{p.title}{p.ready ? '' : ' (not set up)'}</option>)}
      </Select>
      {!!models?.length && <Select size="small" className={s.model} aria-label="Model" value={data.model} disabled={!may('manage')} onChange={(_, d) => choose({ provider: data.provider, model: d.value })}><option value="">Standard model</option>{models.map((m) => <option key={m}>{m}</option>)}</Select>}
      {chosen && <span className={s.status} title={about}><StateMark group={chosen.ready ? 'good' : 'bad'} text={about} /></span>}
    </>
  );
}

const WIDTHS: Record<string, string> = { normal: '760px', wide: '1080px', full: 'none' };
export default function Chat({ id }: { id: string }) {
  const s = useStyles();
  const { go, act, query, pref, setPref, may } = useStudio();
  const { data, problem, again } = useData<ChatData>(id ? `chats/${seg(id)}` : null);
  const wanted = id ? '' : query.get('project') ?? '';
  const { data: projects } = useData<ProjectCard[]>('projects');
  const { data: related } = useData<ChatCard[]>(id && data ? `chats/${seg(id)}/related` : null);
  const project = id ? data?.project ?? '' : wanted;
  const [looking, setLooking] = useState(false);
  const [move, setMove] = useState<string | null>(null);
  const place = id || (wanted ? `new:${wanted}` : 'new');
  const [text, setText] = useKept(place);
  const [at, setAt] = useState(place);
  const [files, setFiles] = useState<{ name: string; text: string }[]>([]);
  const [open, setOpen] = useState(false);
  const [picking, setPicking] = useState(false);
  const [over, setOver] = useState(false);
  const box = useRef<HTMLTextAreaElement>(null);
  const picker = useRef<HTMLInputElement>(null);
  if (at !== place) { setAt(place); setFiles([]); setOver(false); }
  const talk = useTalk(place, data, again, { set: setText, box });
  const { busy, trouble } = talk;
  // Follows the answer only while the person is at the end, and while it is written only if they want that.
  const { box: scroll, inner, end, onScroll, toEnd } = useFollow(pref<boolean>('chat.follow') || !busy);
  const send = async (said: string) => {
    if (!said.trim() || busy) return;
    const with_ = files;
    setFiles([]);
    toEnd();
    const chat = await talk.say(said, with_, async (replace) => {
      const to = id || (await post<{ id: string }>(`chats${wanted ? `?project=${encodeURIComponent(wanted)}` : ''}`)).id;
      await post(`chats/${seg(to)}/messages`, { text: said, files: with_, replace });
      return to;
    });
    if (chat === undefined) setFiles(with_);
    else if (!id) { moved(place, chat); go(`/chat/${seg(chat)}`); }
  };
  const latest = useRef(send);
  useEffect(() => { latest.current = send; });
  const asked = query.get('ask');
  const started = useRef('');
  useEffect(() => {
    if (!id && asked && started.current !== asked && may('edit')) { started.current = asked; void Promise.resolve().then(() => latest.current(asked)); }
  }, [id, asked, may]);
  useCommand('chat.new', () => { go('/chat'); box.current?.focus(); });
  // Another chat opens at its newest message.
  useEffect(() => { if (data?.id) toEnd(); }, [data?.id, toEnd]);
  const [list, details] = [pref<boolean>('chat.list'), pref<boolean>('chat.details')];
  // In a narrow window the list lies over the chat and is asked for each time.
  const wide = () => window.matchMedia(data?.draft ? '(min-width: 1201px)' : '(min-width: 901px)').matches;
  const showList = () => { if (wide()) void act(() => setPref('chat.list', !list)); else setOpen(!open); };
  const showDetails = () => { if (window.matchMedia('(max-width: 900px)').matches) setOver(!over); else void act(() => setPref('chat.details', !details)); };
  useCommand('view.list', showList);
  useCommand('view.details', data?.draft ? showDetails : null);
  const addFolder = (path: string) => { setPicking(false); void act(async () => { const found = await get<{ text: string }>(`listing?path=${encodeURIComponent(path)}`); setFiles((old) => [...old.filter((f) => f.name !== `${path}\\`), { name: `${path}\\`, text: found.text }].slice(0, 5)); }); };
  const column = { maxWidth: WIDTHS[pref<string>('chat.width')] ?? '760px' };
  const attach = async (list: FileList | null) => {
    await act(async () => {
      const found = await Promise.all([...(list ?? [])].slice(0, 5).map(async (f) => { if (f.size > 200_000) throw new Error(`${f.name} is larger than 200 KB.`); return { name: f.name, text: await f.text() }; }));
      setFiles((old) => [...old, ...found].slice(0, 5));
    });
  };
  const withEnter = pref<string>('chat.send') === 'enter';
  const consent = trouble.startsWith('consent:');
  const fresh = !id && !asked && !talk.waiting;
  return (
    <div className={s.frame}>
      <List id={id} title={data?.title ?? ''} open={open} app={!!data?.draft} />
      <div className={s.middle}>
        <div className={s.bar}><Button size="small" appearance="subtle" icon={<PanelLeftRegular />} aria-expanded={open || list} onClick={showList}>Chats</Button>{data ? <h1 className={s.title}>{data.title}</h1> : <span className={s.title} />}
          {!!projects?.length && <Select size="small" className={s.project} aria-label="Project" title={projects.find((p) => p.id === project)?.name ?? 'No project'} value={project} disabled={!may('edit')} onChange={(_, d) => { if (id) setMove(d.value); else go(d.value ? `/chat?project=${encodeURIComponent(d.value)}` : '/chat'); }}><option value="">No project</option>{projects.filter((p) => !p.archived || p.id === project).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select>}
          {id && data && <Tooltip content="What the assistant knows here" relationship="label"><Button size="small" appearance="subtle" icon={<EyeRegular />} onClick={() => setLooking(true)} /></Tooltip>}{data?.draft && <Button size="small" appearance="subtle" icon={<PanelRightRegular />} aria-pressed={details} onClick={showDetails}>Draft</Button>}</div>
        {!!related?.length && <div className={s.related} role="region" aria-label="Related chats"><Soft>Related chats</Soft>{related.map((c) => <Button key={c.id} size="small" appearance="subtle" onClick={() => go(`/chat/${seg(c.id)}`)}>{c.title}</Button>)}</div>}
        <div className={mergeClasses(s.room, fresh && s.fresh)}>
        <div className={mergeClasses(s.scroll, fresh && s.still)} ref={scroll} onScroll={onScroll}>
          <div className={s.column} style={column} ref={inner}>
            {fresh && <div style={{ textAlign: 'center' }}><img src="/mark.png" alt="" width={104} height={52} /><h1 className={s.ask}>What should happen by itself?</h1></div>}
            {id && !data && !problem && <Loading />}
            {problem && <MessageBar intent="error"><MessageBarBody>{problem}</MessageBarBody></MessageBar>}
            <Talk talk={talk} chat={data} again={again} beside={details} onSay={(t) => void send(t)}>
            {data?.draft && !busy && <div className={s.narrow}><Button icon={<PanelRightRegular />} onClick={() => setOver(true)}>Look at {data.draft.definition.name}</Button></div>}
            {trouble && !busy && (
              <MessageBar intent={consent ? 'warning' : 'error'} layout="multiline"><MessageBarBody>{consent ? trouble.slice(8) : trouble}</MessageBarBody>
                <MessageBarActions>
                  {consent ? may('manage') && <Button size="small" onClick={() => go('/settings?group=Assistant')}>Look at the costs</Button> : <Button size="small" onClick={talk.repeat}>Try again</Button>}
                </MessageBarActions>
              </MessageBar>
            )}
            </Talk>
          </div>
        </div>
        {!end && <Button className={s.down} size="small" shape="circular" icon={<ArrowDownRegular />} aria-label="Go to the newest message" onClick={toEnd} />}
        <div className={s.composer}><div className={s.column} style={{ gap: 6, ...column }}>
          {talk.replace && <MessageBar><MessageBarBody>You are changing an earlier message. What came after it is replaced.</MessageBarBody><MessageBarActions><Button size="small" onClick={talk.cancel}>Cancel</Button></MessageBarActions></MessageBar>}
          {files.length > 0 && <div className={s.row}>{files.map((f, n) => <Attached key={n} file={f} onRemove={() => setFiles(files.filter((_, i) => i !== n))} />)}</div>}
          <Prompt>
          <Textarea ref={box} value={text} disabled={!may('edit')} onChange={(_, d) => setText(d.value)} rows={3} resize="vertical" aria-label="Message" placeholder={data?.draft ? 'Say what to change, for example: Add a chart of execution duration' : 'Ask a question, or say what should happen by itself'}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.nativeEvent.isComposing && (withEnter ? !e.shiftKey && !e.ctrlKey : e.ctrlKey)) { e.preventDefault(); e.stopPropagation(); if (!busy) void send(text); } }} />
          <div className={s.tray}>
            <input ref={picker} type="file" multiple hidden accept=".txt,.md,.csv,.json,.yaml,.yml,.xml,.log,.ini,.toml,text/*" onChange={(e) => { void attach(e.target.files); e.target.value = ''; }} />
            <Tooltip content="Attach text files" relationship="label"><Button appearance="subtle" icon={<AttachRegular />} disabled={!may('edit')} onClick={() => picker.current?.click()} /></Tooltip>
            {may('computer') && <Tooltip content="Add a folder of this computer" relationship="label"><Button appearance="subtle" icon={<FolderAddRegular />} disabled={!may('edit')} onClick={() => setPicking(true)} /></Tooltip>}
            {picking && <PlaceDialog kind="folder" start="" onClose={() => setPicking(false)} onPick={addFolder} />}
            <Models /><span style={{ flex: 1 }} />
            {busy ? <Button icon={<StopRegular />} title="Ctrl+." onClick={talk.stop}>Stop</Button> : <Button appearance="primary" className={s.send} aria-label="Send" icon={<SendRegular />} title={withEnter ? 'Enter sends, Shift+Enter makes a new line' : 'Ctrl+Enter sends'} disabled={!text.trim() || !may('edit')} onClick={() => void send(text)}><span>Send</span></Button>}
          </div>
          </Prompt>
        </div></div>
        {fresh && pref<boolean>('chat.suggestions') && <div className={s.examples}>{EXAMPLES.map(([e, Icon]) => <button key={e} type="button" className={s.example} onClick={() => { setText(e); box.current?.focus(); }}><Icon className={s.exampleIcon} /><span>{e}</span></button>)}</div>}
        </div>
      </div>
      {looking && <Shared chat={id} text={text} onClose={() => setLooking(false)} />}
      <Ask open={move !== null} title={move ? `Put this chat into “${projects?.find((p) => p.id === move)?.name}”?` : 'Take this chat out of its project?'} text="What was said so far goes with it, and the assistant uses it there. An app that you saved stays where it is." yes={move ? 'Put it there' : 'Take it out'} onNo={() => setMove(null)} onYes={() => { const to = move; setMove(null); void act(() => patch(`chats/${seg(id)}`, { project: to })).then(again); }} />
      {data?.draft && <DraftPanel key={id} id={id} chat={data} again={again} shown={details} over={over} onHide={showDetails} />}
    </div>
  );
}
