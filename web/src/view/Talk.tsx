/** A conversation: what was said, the answer that is being written, what is being done for it, and what a person can decide there.
 * The page Chat and the assistant beside a page show the same. */
import {
  Button, Card, makeStyles, MessageBar, MessageBarActions, MessageBarBody, Popover, PopoverSurface, PopoverTrigger, ProgressBar, Spinner, Text, tokens, Tooltip,
} from '@fluentui/react-components';
import { ArrowClockwiseRegular, AttachRegular, CheckmarkRegular, ChevronDownRegular, ChevronRightRegular, CopyRegular, DismissRegular, EditRegular, FolderRegular, OpenRegular, PinFilled, PinRegular, PlayRegular } from '@fluentui/react-icons';
import { memo, type ReactNode, type RefObject, useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { post, seg } from '../api';
import { useCommand } from '../commands';
import { ago, Ask, Soft, StateMark } from '../parts';
import { useData, useStudio } from '../studio';
import type { AppDetail, Chat, Decision, Message, Run, Values } from '../types';
import { ended, nameOf, send as onTheWay, shown, type Step, useSent, useWriting } from '../writing';
import { asks, Recover } from './Recover';
import { Review } from './Review';
import { Safe, useCopy } from './Safe';
import { Surface } from './Surface';
import { Unanswered } from './Unanswered';

const useStyles = makeStyles({
  mine: { alignSelf: 'flex-end', maxWidth: '85%', boxSizing: 'border-box', padding: '10px 14px', borderRadius: tokens.borderRadiusXLarge, backgroundColor: tokens.colorBrandBackground2, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' },
  right: { display: 'flex', flexDirection: 'column', alignItems: 'flex-end' },
  long: { display: '-webkit-box', WebkitBoxOrient: 'vertical', WebkitLineClamp: '12', overflow: 'hidden' },
  answer: { overflowWrap: 'anywhere', lineHeight: tokens.lineHeightBase400, '& p': { margin: '0 0 8px' }, '& ul, & ol': { margin: '0 0 8px', paddingLeft: '24px' }, '& h1, & h2, & h3, & h4': { fontSize: tokens.fontSizeBase400, lineHeight: tokens.lineHeightBase400, margin: '12px 0 6px' }, '& table': { borderCollapse: 'collapse', display: 'block', overflowX: 'auto', marginBottom: '8px' }, '& td, & th': { padding: '4px 8px', border: `1px solid ${tokens.colorNeutralStroke2}` }, '& blockquote': { margin: '0 0 8px', paddingLeft: '12px', borderLeft: `3px solid ${tokens.colorNeutralStroke1}`, color: tokens.colorNeutralForeground2 } },
  tools: { display: 'flex', gap: '2px', alignItems: 'center', flexWrap: 'wrap', minHeight: '28px' },
  row: { display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' },
  stack: { display: 'flex', flexDirection: 'column', gap: '8px', minWidth: 0 },
  doing: { display: 'flex', flexDirection: 'column', alignItems: 'flex-start', marginBottom: '4px', color: tokens.colorNeutralForeground3 },
  now: { minWidth: 0, padding: '2px 6px 2px 0', fontWeight: tokens.fontWeightRegular, color: tokens.colorNeutralForeground3, justifyContent: 'flex-start', textAlign: 'start' },
  steps: { listStyle: 'none', margin: '2px 0 6px 8px', padding: '2px 0 2px 14px', borderLeft: `1px solid ${tokens.colorNeutralStroke2}`, fontSize: tokens.fontSizeBase200, lineHeight: '22px', '& svg': { verticalAlign: '-3px', marginRight: '6px' } },
  next: { whiteSpace: 'normal', textAlign: 'start', fontWeight: tokens.fontWeightRegular },
  file: { maxWidth: '100%', fontWeight: tokens.fontWeightRegular },
  look: { maxWidth: 'min(560px, 88vw)', maxHeight: '320px', overflow: 'auto', margin: 0, fontSize: tokens.fontSizeBase200 },
});

type File = { name: string; text: string; size?: number };
const kilobytes = (f: File) => { const n = f.size ?? f.text.length; return n < 1024 ? `${n} letters` : `${Math.round(n / 1024)} KB`; };
/** A file or folder that goes with a message. Its name opens the beginning of it. */
export function Attached({ file, onRemove }: { file: File; onRemove?: () => void }) {
  const s = useStyles();
  const folder = file.name.endsWith('\\') || file.name.endsWith('/');
  return (
    <span style={{ display: 'inline-flex', maxWidth: '100%', minWidth: 0 }}>
      <Popover withArrow trapFocus><PopoverTrigger disableButtonEnhancement><Button size="small" className={s.file} icon={folder ? <FolderRegular /> : <AttachRegular />} title="Look at it">{file.name}</Button></PopoverTrigger>
        <PopoverSurface aria-label={file.name}><Text weight="semibold" block>{file.name}</Text><Soft>{folder ? 'The names of what is in this folder' : kilobytes(file)}</Soft>
          <pre className={s.look} tabIndex={0}>{file.text.slice(0, 2000) || 'It is empty.'}{(file.size ?? file.text.length) > 2000 ? '\n…' : ''}</pre></PopoverSurface></Popover>
      {onRemove && <Button size="small" appearance="subtle" icon={<DismissRegular />} aria-label={`Remove ${file.name}`} onClick={onRemove} />}
    </span>
  );
}

const inSeconds = (n: number) => (n < 1 ? 'less than a second' : n < 90 ? `${Math.round(n)} s` : `${Math.round(n / 60)} min`);
/** What really happened for an answer. Each line was sent by the part of the program that began it. */
function Doing({ steps, live, whole }: { steps: { text: string; seconds?: number }[]; live?: { since: number }; whole?: boolean }) {
  const s = useStyles();
  const [open, setOpen] = useState(false);
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => { if (!live) return; const timer = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(timer); }, [live]);
  if (!steps.length) return live ? <div className={s.doing}><Spinner size="extra-tiny" label="Sending" /></div> : null;
  const took = live ? Math.max(0, now / 1000 - live.since) : steps.reduce((n, x) => n + (x.seconds ?? 0), 0);
  return (
    <div className={s.doing}>
      <Button size="small" appearance="transparent" className={s.now} aria-expanded={open} onClick={() => setOpen(!open)} icon={live ? <Spinner size="extra-tiny" /> : open ? <ChevronDownRegular /> : <ChevronRightRegular />}>
        {live ? <>{steps.at(-1)?.text}{took >= 2 ? `, ${inSeconds(took)}` : ''}</> : `Took ${inSeconds(took)}`}</Button>
      {live && <span role="status" style={{ position: 'absolute', width: 1, height: 1, overflow: 'hidden', clipPath: 'inset(50%)' }}>{steps.at(-1)?.text}</span>}
      {open && <ol className={s.steps}>{steps.map((x, n) => <li key={n}>{live && n === steps.length - 1 ? <ChevronRightRegular /> : <CheckmarkRegular />}{x.text}{x.seconds !== undefined && x.seconds >= 1 ? `, ${inSeconds(x.seconds)}` : ''}</li>)}</ol>}
      {whole && <Soft>This assistant sends its answers in one piece.</Soft>}
    </div>
  );
}

/** Messages that are drawn at once. */
const DRAWN = 60;
interface Acts { say: (text: string) => void; answers: (v: Values) => void; edit: (m: Message) => void; pin: (m: Message) => void; again: () => void }
/** On its own, so that a long chat is not drawn again when an answer begins. */
function EditIt({ m, chat, acts }: { m: Message; chat: string; acts: Acts }) {
  const writes = useWriting(chat, (w) => !!w && !w.over && !w.problem);
  if (writes) return null;
  return <Tooltip content="Edit and send again" relationship="label"><Button size="small" appearance="subtle" icon={<EditRegular />} onClick={() => acts.edit(m)} /></Tooltip>;
}
function Mine({ m, chat, may, acts }: { m: Message; chat: string; may: boolean; acts: Acts }) {
  const s = useStyles();
  const copy = useCopy();
  const [all, setAll] = useState(false);
  const long = m.text.length > 1200 || m.text.split('\n').length > 12;
  return (
    <div className={s.right} data-message="user">
      <div className={s.mine}><div className={long && !all ? s.long : undefined}>{m.text}</div>
        {long && <Button size="small" appearance="transparent" aria-expanded={all} onClick={() => setAll(!all)}>{all ? 'Show less' : 'Show all'}</Button>}
        {!!m.extra.files?.length && <div className={s.row} style={{ marginTop: 6 }}>{m.extra.files.map((f) => <Attached key={f.name} file={f} />)}</div>}</div>
      <div className={s.tools}>
        {m.id ? <><Tooltip content="Copy" relationship="label"><Button size="small" appearance="subtle" icon={<CopyRegular />} onClick={() => copy(m.text)} /></Tooltip>
          <Tooltip content="Always keep in mind in this chat" relationship="label"><Button size="small" appearance="subtle" aria-pressed={!!m.extra.pinned} icon={m.extra.pinned ? <PinFilled /> : <PinRegular />} onClick={() => acts.pin(m)} /></Tooltip>
          {may && <EditIt m={m} chat={chat} acts={acts} />}<Soft>{ago(m.at)}{m.extra.pinned ? ', kept in mind' : ''}</Soft></> : <Soft>Sending</Soft>}
      </div>
    </div>
  );
}
const REASONS = { stopped: 'You stopped this answer.', broken: 'This answer broke off.', ended: 'The program ended while this was written.' };
/** An answer, stored or still being written. It is the same part on the page for both, so nothing moves when it is complete. */
function Theirs({ m, live, last, busy, may, missing, acts }: { m: Message; live?: { since: number; steps: Step[]; streams: boolean }; last: boolean; busy: boolean; may: boolean; missing: number; acts: Acts }) {
  const s = useStyles();
  const { go } = useStudio();
  const copy = useCopy();
  const { extra } = m;
  const used = extra.used;
  return (
    <div data-message="assistant" aria-busy={!!live}>
      <Doing steps={live ? live.steps : extra.activity ?? []} live={live} whole={live ? !live.streams : extra.whole} />
      <div className={s.answer}><Safe text={m.text} open={!!live} /></div>
      {!live && <div className={s.stack}>
        {extra.broken && <MessageBar intent={extra.broken === 'stopped' ? 'info' : 'warning'} layout="multiline"><MessageBarBody>{REASONS[extra.broken]}{extra.why ? ` ${extra.why}` : ''}{m.text ? ' What had come is kept.' : ''}</MessageBarBody>{last && may && !busy && <MessageBarActions><Button size="small" onClick={acts.again}>Try again</Button></MessageBarActions>}</MessageBar>}
        {!!extra.changes?.length && <Card size="small"><Text weight="semibold">What changes</Text><ul style={{ margin: 0, paddingLeft: 18 }}>{extra.changes.map((c) => <li key={c}>{c}</li>)}</ul></Card>}
        {last && extra.questions && (missing > 0 ? <Card><Surface message={extra.questions} inputs={extra.app?.inputs} onEvent={(name, values) => { if (name === 'answer') acts.answers(values); }} /></Card> : <StateMark group="good" text="All details are there." />)}
        {last && extra.existing?.map((a) => <MessageBar key={a.id} layout="multiline"><MessageBarBody>There is an app for this already: {a.name}. {a.text}</MessageBarBody><MessageBarActions><Button size="small" onClick={() => go(`/apps/${seg(a.id)}`)}>Open {a.name}</Button></MessageBarActions></MessageBar>)}
        {!!extra.extensions?.length && <Card size="small"><Text>An extension can do this. Look at what it may do and install it, then ask again.</Text><div><Button size="small" onClick={() => go(`/extensions?show=${extra.extensions?.join(',')}`)}>Look at the extension</Button></div></Card>}
        {!!extra.known?.length && <Soft>It knew: {extra.known.map((k) => (k.source === 'The project' ? 'the project' : k.name || k.source)).join(', ')}</Soft>}
        <div className={s.tools}>
          {m.text && <Tooltip content="Copy" relationship="label"><Button size="small" appearance="subtle" icon={<CopyRegular />} onClick={() => copy(m.text)} /></Tooltip>}
          {last && may && !busy && !extra.broken && <Tooltip content="Answer again" relationship="label"><Button size="small" appearance="subtle" icon={<ArrowClockwiseRegular />} onClick={acts.again} /></Tooltip>}
          <Soft>{extra.by ? `${extra.by}, ` : ''}{ago(m.at)}{extra.stopped ? ', stopped' : ''}{used ? `, ${(used.read ?? 0).toLocaleString()} tokens read, ${(used.written ?? 0).toLocaleString()} written` : ''}</Soft>
        </div>
        {last && !busy && may && !!extra.next?.length && <div className={s.row} role="group" aria-label="What you could say next">{extra.next.map((x) => <Button key={x} size="small" shape="circular" className={s.next} onClick={() => acts.say(x)}>{x}</Button>)}</div>}
      </div>}
    </div>
  );
}
/** One place in the conversation. Without m it is the answer that is being written. when is what the person reads as its age. */
const Place = memo(function Place({ m, chat, last, busy, may, missing, acts }: { m?: Message; chat: string; last: boolean; busy: boolean; may: boolean; missing: number; acts: Acts; when: string }) {
  const w = useWriting(chat, (x) => (m ? undefined : x));
  if (m?.role === 'user') return <Mine m={m} chat={chat} may={may} acts={acts} />;
  const live = m ? undefined : { since: w?.steps[0]?.at ?? 0, steps: w?.steps ?? [], streams: w?.streams ?? true };
  return <Theirs m={m ?? { id: 0, role: 'assistant', text: w?.text ?? '', at: 0, extra: {} }} live={live} last={last} busy={busy} may={may} missing={missing} acts={acts} />;
}, (a, b) => a.chat === b.chat && a.last === b.last && (a.busy === b.busy || !a.last) && a.may === b.may && (a.missing === b.missing || !a.last) && a.when === b.when && (a.m === b.m || (!!a.m && !!b.m && nameOf(a.m) === nameOf(b.m) && a.m.extra.pinned === b.m.extra.pinned)));

/** The app that this chat became: what it waits for, what it does now, and how it ended. */
function InChat({ id, beside }: { id: string; beside: boolean }) {
  const s = useStyles();
  const { act, go, may, pref } = useStudio();
  const { data: app, again } = useData<AppDetail>(`apps/${seg(id)}`);
  const { data: run } = useData<Run>(app?.last ? `runs/${seg(app.last.id)}` : null);
  const { data: waiting } = useData<{ questions: Decision[] }>(run && !run.finished ? 'approvals' : null);
  const [recover, setRecover] = useState(false);
  const [asking, setAsking] = useState(false);
  if (!app) return null;
  if (app.review && app.state === 'review') return <Review app={app} again={again} />;
  const total = app.workflow?.steps.length ?? 0;
  const done = run?.steps.filter((x) => x.finished).length ?? 0;
  const now = run?.steps.find((x) => x.started && !x.finished);
  const asked = waiting?.questions.filter((q) => q.run === run?.id) ?? [];
  const begin = () => void act(() => post(`apps/${seg(id)}/run`)).then(again);
  const decide = (d: Decision, on: boolean) => void act(() => post(`decisions/${seg(d.run)}/${seg(d.step)}`, { on }), on ? 'Agreed. The run goes on.' : 'Declined. The step does not run.').then(again);
  return (
    <Card aria-label={`State of ${app.name}`} size="small">
      <div className={s.row}><Text as="h2" size={300} weight="semibold" style={{ margin: 0, flex: 1, minWidth: 120 }}>{app.name}</Text>
        {app.workflow?.approved && may('run') && !!total && !(run && !run.finished) && <Button size="small" icon={<PlayRegular />} onClick={() => { if (asks(run)) setRecover(true); else if (pref<boolean>('apps.confirm') || app.preferences['apps.confirm'] === true) setAsking(true); else begin(); }}>Run now</Button>}
        {!beside && <Button size="small" appearance="subtle" icon={<OpenRegular />} onClick={() => go(`/apps/${seg(id)}`)}>Open app</Button>}</div>
      {asked.map((d) => <div key={d.step} className={s.stack}><StateMark group="waiting" text="Waiting for your approval" /><Text style={{ whiteSpace: 'pre-wrap' }}>{d.text}</Text>
        {may('approve') && <div className={s.row}><Button size="small" appearance="primary" onClick={() => decide(d, true)}>Agree</Button><Button size="small" onClick={() => decide(d, false)}>Decline</Button></div>}</div>)}
      {run && !run.finished && !asked.length && <div role="status" className={s.stack}><StateMark group="busy" text={`Running step ${Math.min(done + 1, total)} of ${total}${now ? `: ${now.title}` : ''}`} /><ProgressBar value={total ? done / total : undefined} aria-label="Progress of the run" /></div>}
      {run?.finished ? <div className={s.stack}><StateMark group={run.group} text={`The last run, ${ago(run.finished)}: ${run.state}`} />{run.explanation && <Text>{run.explanation}</Text>}
        <div><Button size="small" onClick={() => go(`/activity/${seg(run.id)}`)}>Look at the report</Button></div></div> : null}
      {!run && <Soft>{app.text}</Soft>}
      <Ask open={asking} title={`Run “${app.name}” now?`} text={app.text} yes="Run" onNo={() => setAsking(false)} onYes={() => { setAsking(false); begin(); }} />
      {recover && run && <Recover run={run.id} onClose={() => setRecover(false)} onStarted={() => { setRecover(false); void again(); }} />}
    </Card>
  );
}

/** Follows what is written while the person is at the end. Scrolling up ends that at once, and so does marking text. */
export function useFollow(goesOn: boolean) {
  const box = useRef<HTMLDivElement>(null);
  const inner = useRef<HTMLDivElement>(null);
  const following = useRef(true);
  const top = useRef(0);
  const wanted = useRef(goesOn);
  useEffect(() => { wanted.current = goesOn; }, [goesOn]);
  const [end, setEnd] = useState(true);
  const set = (on: boolean) => { following.current = on; setEnd(on); };
  const onScroll = useCallback(() => {
    const x = box.current;
    if (!x) return;
    const left = x.scrollHeight - x.scrollTop - x.clientHeight;
    // Only a way up is a decision of the person. More text also makes the end go further away.
    if (left < 24) set(true); else if (x.scrollTop < top.current - 1 || (!wanted.current && left > 60)) set(false);
    top.current = x.scrollTop;
  }, []);
  const toEnd = useCallback(() => { const x = box.current; if (x) { x.scrollTop = x.scrollHeight; top.current = x.scrollTop; } set(true); }, []);
  useLayoutEffect(() => {
    if (!box.current || !inner.current) return;
    const seen = new ResizeObserver(() => {
      const x = box.current;
      if (!x || !following.current || !wanted.current) return;
      const marked = getSelection();
      if (marked && !marked.isCollapsed && inner.current?.contains(marked.anchorNode)) { set(false); return; }
      x.scrollTop = x.scrollHeight;
      top.current = x.scrollTop;
    });
    seen.observe(inner.current); seen.observe(box.current);
    return () => seen.disconnect();
  }, []);
  return { box, inner, end, onScroll, toEnd };
}

/** Everything a person can do in one chat, for the page and for the panel. where is the chat, or a name for one that does not exist yet. */
export function useTalk(where: string, chat: Chat | null, again: () => void, text: { set: (t: string) => void; box: RefObject<HTMLTextAreaElement | null> }) {
  const { act, may } = useStudio();
  const way = useSent(where);
  const id = chat?.id ?? '';
  const { messages, waiting } = shown(chat?.messages ?? [], way);
  const number = useWriting(id, (w) => w?.number);
  const writes = useWriting(id, (w) => !!w && !w.over && !w.problem);
  const trouble = useWriting(id, (w) => w?.problem) || chat?.problem || '';
  const [replace, setReplace] = useState<Message | null>(null);
  // The newer of what the page heard and what the server said last.
  const busy = waiting || (number !== undefined && (chat?.number ?? 0) <= number ? writes : !!chat?.busy);
  const open = messages.at(-1)?.role === 'user' && (busy || (number !== undefined && !trouble && !chat?.unanswered));
  const names = (chat?.messages ?? []).map(nameOf);
  /** What is being handed to the server, and whether the person said Stop meanwhile. */
  const hand = useRef({ busy: false, stop: false, to: '' });
  const handed = async (work: () => Promise<string | undefined>) => {
    hand.current = { busy: true, stop: false, to: '' };
    try {
      const to = await work();
      if (hand.current.stop && to) await post(`chats/${seg(to)}/stop`);
      hand.current.to = to ?? '';
      return to;
    } finally { hand.current.busy = false; }
  };
  /** Shows the message at once. It comes back into the box when it could not be sent. */
  const say = async (said: string, files: File[], deliver: (replaces: number | null) => Promise<string | undefined>) => {
    const from = replace ? names.indexOf(nameOf(replace)) : names.length;
    onTheWay(where, { text: said.trim(), files, hides: names.slice(Math.max(0, from)), seen: names });
    text.set('');
    const changed = replace;
    setReplace(null);
    let to: string | undefined = '';
    const ok = await act(async () => { to = await handed(() => deliver(changed?.id ?? null)); });
    if (!ok) { onTheWay(where, null); text.set(said); setReplace(changed); }
    again();
    return ok ? to : undefined;
  };
  const repeat = () => {
    const from = messages.findLastIndex((m) => m.role === 'user') + 1;
    if (!id || busy || !from) return;
    onTheWay(id, { text: '', files: [], hides: names.slice(from), seen: names });
    void act(() => handed(async () => { await post(`chats/${seg(id)}/again`); return id; })).then((ok) => { if (!ok || from === names.length) onTheWay(id, null); again(); });
  };
  const stop = () => {
    // The server has no answer yet that could be stopped. It is stopped as soon as there is one.
    if (hand.current.busy) { hand.current.stop = true; return; }
    // A chat that is new has its answer a moment before the page has its address.
    const to = id || hand.current.to;
    if (to) void act(async () => { await post(`chats/${seg(to)}/stop`); ended(to, number); }).then(again);
  };
  const edit = (m: Message) => { setReplace(m); text.set(m.text); text.box.current?.focus(); };
  const pin = (m: Message) => void act(() => post(`chats/${seg(id)}/messages/${seg(m.id)}/pin`, { on: !m.extra.pinned })).then(again);
  const answers = (values: Values) => void act(() => post(`chats/${seg(id)}/answers`, { values })).then(again);
  const copy = useCopy();
  const answered = messages.findLast((m) => m.role !== 'user' && m.text);
  useCommand('chat.stop', busy ? stop : null);
  useCommand('chat.again', !busy && id && messages.length > 0 && may('edit') ? repeat : null);
  useCommand('chat.copy', answered ? () => copy(answered.text) : null);
  useCommand('chat.write', () => text.box.current?.focus());
  return { id, messages, busy, open, trouble, waiting, replace, cancel: () => { setReplace(null); text.set(''); }, say, repeat, stop, edit, pin, answers };
}
export type Conversation = ReturnType<typeof useTalk>;

/** beside: the app itself is shown next to the conversation. */
export function Talk({ talk, chat, again, onSay, beside = false, children }: { talk: Conversation; chat: Chat | null; again: () => void; onSay: (text: string) => void; beside?: boolean; children?: ReactNode }) {
  const { may } = useStudio();
  const now = useRef({ talk, onSay });
  useEffect(() => { now.current = { talk, onSay }; });
  // The same for ever, so that a new word does not draw all messages again.
  const [acts] = useState<Acts>(() => ({ say: (t) => now.current.onSay(t), answers: (v) => now.current.talk.answers(v), edit: (m) => now.current.talk.edit(m), pin: (m) => now.current.talk.pin(m), again: () => now.current.talk.repeat() }));
  const { messages, busy, open, trouble } = talk;
  const common = { chat: talk.id, busy, may: may('edit'), missing: chat?.draft?.missing ?? 0, acts };
  // The newest are drawn. Earlier ones come when the person asks for them.
  const [more, setMore] = useState({ chat: talk.id, count: DRAWN });
  const from = Math.max(0, messages.length - (more.chat === talk.id ? more.count : DRAWN));
  return (
    <>
      {from > 0 && <div style={{ textAlign: 'center' }}><Button size="small" onClick={() => setMore({ chat: talk.id, count: messages.length - from + DRAWN })}>Show earlier messages ({from})</Button></div>}
      {messages.map((m, n) => n >= from && <Place key={n} m={m} last={n === messages.length - 1} when={ago(m.at)} {...common} />)}
      {open && <Place key={messages.length} last when="" {...common} />}
      {chat?.draft?.saved && !busy && <InChat id={chat.draft.saved} beside={beside} />}
      {chat?.unanswered && !busy && !trouble && <Unanswered chat={talk.id} again={again} />}
      {children}
    </>
  );
}
