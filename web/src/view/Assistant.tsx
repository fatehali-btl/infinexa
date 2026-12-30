/** The assistant beside any page. It is the same chat as on the page Chat, and it knows which page, app or run is open. */
import { Button, makeStyles, MessageBar, MessageBarActions, MessageBarBody, Text, Textarea, tokens, Tooltip } from '@fluentui/react-components';
import { AddRegular, ArrowDownRegular, DismissRegular, EyeRegular, OpenRegular, SendRegular, StopRegular } from '@fluentui/react-icons';
import { useCallback, useEffect, useRef, useState } from 'react';
import { post, seg } from '../api';
import { useAsked } from '../asked';
import { ASSISTANT } from '../brand';
import { useKept } from '../kept';
import { Prompt, Soft } from '../parts';
import { PLACES } from '../places';
import { useData, useStudio } from '../studio';
import type { Chat } from '../types';
import { moved } from '../writing';
import { Shared } from './Shared';
import { Talk, useFollow, useTalk } from './Talk';

const useStyles = makeStyles({
  panel: { display: 'flex', flexDirection: 'column', width: '380px', minHeight: 0, boxSizing: 'border-box', backgroundColor: tokens.colorNeutralBackground1, borderLeft: `1px solid ${tokens.colorNeutralStroke2}`, borderTop: `1px solid ${tokens.colorNeutralStroke2}`, '@media (max-width: 1100px)': { position: 'fixed', zIndex: 20, top: '48px', right: 0, bottom: 0, width: 'min(420px, 100vw)', boxShadow: tokens.shadow28 }, '@media (max-width: 760px)': { bottom: '64px' } },
  head: { display: 'flex', alignItems: 'center', gap: '4px', padding: '8px 8px 8px 14px', borderBottom: `1px solid ${tokens.colorNeutralStroke2}` },
  title: { flex: 1, minWidth: 0, margin: 0, fontSize: tokens.fontSizeBase400, fontWeight: tokens.fontWeightSemibold },
  talk: { flex: 1, minHeight: 0, overflowY: 'auto', overflowWrap: 'anywhere' },
  inner: { display: 'flex', flexDirection: 'column', gap: '14px', padding: '14px' },
  down: { position: 'relative', height: 0, display: 'flex', justifyContent: 'center', '& > button': { position: 'absolute', bottom: '8px' } },
  foot: { display: 'flex', flexDirection: 'column', gap: '6px', padding: '8px 12px 12px' },
  tray: { display: 'flex', gap: '6px', alignItems: 'center', justifyContent: 'space-between' },
});
/** What is open, by the address of the page. */
function useScreen() {
  const { path } = useStudio();
  const { record: asked } = useAsked();
  const [, first = '', id = ''] = path.split('/');
  const page = PLACES.find((p) => p.to === `/${first}`)?.name ?? (first === 'settings' ? 'Settings' : first === 'help' ? 'Help' : 'Home');
  const run = first === 'activity' ? id : '';
  const { data: found } = useData<{ app: string }>(run ? `runs/${seg(run)}` : null);
  const app = first === 'apps' ? id : found?.app ?? '';
  const { data: card } = useData<{ project: string; name: string }>(app ? `apps/${seg(app)}` : null);
  return { page, run, app, project: first === 'projects' ? id : card?.project ?? '', name: card?.name ?? '', record: first === 'apps' && asked?.app === id ? asked : null, known: (!run || !!found) && (!app || !!card) };
}

export default function Assistant({ onClose }: { onClose: () => void }) {
  const s = useStyles();
  const { me, go, may, pref } = useStudio();
  const screen = useScreen();
  const { ask } = useAsked();
  const open = { page: screen.page, app: screen.app, run: screen.run, record: screen.record?.id ?? '' };
  // Each project has its own chat here, so that nothing said in one is sent along in another.
  const place = `panel:${me.workspace}:${screen.project}`;
  const [chats, setChats] = useState<Record<string, string>>(() => ({ [place]: sessionStorage.getItem(place) ?? '' }));
  // Until it is known what is open, no chat is shown: it could be the one of another project.
  const id = screen.known ? chats[place] ?? sessionStorage.getItem(place) ?? '' : '';
  const keep = useCallback((chat: string) => { if (chat) sessionStorage.setItem(place, chat); else sessionStorage.removeItem(place); setChats((all) => ({ ...all, [place]: chat })); }, [place]);
  const { data, problem, again } = useData<Chat>(id ? `chats/${seg(id)}` : null);
  const [text, setText] = useKept(place);
  const [looking, setLooking] = useState(false);
  const box = useRef<HTMLTextAreaElement>(null);
  useEffect(() => box.current?.focus(), []);
  // A chat that was deleted or belongs to a project that is gone starts anew.
  const gone = !!problem;
  const chat = gone ? null : data;
  const where = (!gone && id) || place;
  const talk = useTalk(where, chat, again, { set: setText, box });
  const { busy, trouble } = talk;
  const { box: scroll, inner, end, onScroll, toEnd } = useFollow(pref<boolean>('chat.follow') || !busy);
  useEffect(() => { if (chat?.id) toEnd(); }, [chat?.id, toEnd]);
  const send = async (said: string) => {
    if (!said.trim() || busy) return;
    toEnd();
    const to = await talk.say(said, [], async (replace) => {
      const made = (!gone && id) || (await post<{ id: string }>(`chats${screen.project ? `?project=${encodeURIComponent(screen.project)}` : ''}`)).id;
      await post(`chats/${seg(made)}/messages`, { text: said, replace, screen: open });
      return made;
    });
    if (to && to !== id) { moved(where, to); keep(to); }
  };
  const withEnter = pref<string>('chat.send') === 'enter';
  const about = screen.record ? screen.record.title : screen.run ? `this run${screen.name ? ` of ${screen.name}` : ''}` : screen.name || screen.page;
  const examples = screen.record ? ['What is the status of this?'] : screen.run || screen.app ? ['What happened in the last run?', 'Why did it fail?', 'Show me what changed'] : ['What can you do?'];
  return (
    <aside className={s.panel} aria-label={ASSISTANT}>
      <div className={s.head}><h2 className={s.title}>{ASSISTANT}</h2>
        {id && !gone && <><Tooltip content="What it knows here" relationship="label"><Button size="small" appearance="subtle" icon={<EyeRegular />} onClick={() => setLooking(true)} /></Tooltip>
          <Tooltip content="Open in Chat" relationship="label"><Button size="small" appearance="subtle" icon={<OpenRegular />} onClick={() => go(`/chat/${seg(id)}`)} /></Tooltip>
          <Tooltip content="Start anew" relationship="label"><Button size="small" appearance="subtle" icon={<AddRegular />} disabled={busy} onClick={() => { keep(''); talk.cancel(); }} /></Tooltip></>}
        <Tooltip content="Close" relationship="label"><Button size="small" appearance="subtle" icon={<DismissRegular />} onClick={onClose} /></Tooltip></div>
      <div className={s.talk} ref={scroll} onScroll={onScroll}><div className={s.inner} ref={inner}>
        {(!id || gone) && !talk.waiting && <><Text>Ask about {about}, or say what should happen by itself.</Text>{examples.map((e) => <div key={e}><Button size="small" disabled={!may('edit') || !screen.known} onClick={() => void send(e)}>{e}</Button></div>)}</>}
        <Talk talk={talk} chat={chat} again={again} onSay={(t) => void send(t)}>
        {trouble && !busy && <MessageBar intent="error" layout="multiline"><MessageBarBody>{trouble.replace(/^consent:/, '')}</MessageBarBody></MessageBar>}
        {data?.draft && !busy && <MessageBar layout="multiline"><MessageBarBody>{data.draft.saved ? 'The change is ready to look at.' : 'A draft of the app is ready to look at.'} Nothing is saved or runs yet.</MessageBarBody><MessageBarActions><Button size="small" onClick={() => go(`/chat/${seg(id)}`)}>Look at it</Button></MessageBarActions></MessageBar>}
        </Talk>
      </div></div>
      {!end && <div className={s.down}><Button size="small" shape="circular" icon={<ArrowDownRegular />} aria-label="Go to the newest message" onClick={toEnd} /></div>}
      <div className={s.foot}>
        {talk.replace && <Soft>You are changing an earlier message. What came after it is replaced. <Button size="small" onClick={talk.cancel}>Cancel</Button></Soft>}
        <Prompt><Textarea ref={box} value={text} disabled={!may('edit')} rows={2} resize="vertical" aria-label={`Message to ${ASSISTANT}`} placeholder="Ask or describe" onChange={(_, d) => setText(d.value)}
          onKeyDown={(e) => { if (e.key === 'Enter' && !e.nativeEvent.isComposing && (withEnter ? !e.shiftKey && !e.ctrlKey : e.ctrlKey)) { e.preventDefault(); e.stopPropagation(); if (!busy && screen.known) void send(text); } }} />
          <div className={s.tray}><Soft>It sees: {about}{screen.record && <Tooltip content="Stop asking about this record" relationship="label"><Button size="small" appearance="transparent" icon={<DismissRegular />} onClick={() => { ask(null); box.current?.focus(); }} /></Tooltip>}</Soft>
            {busy ? <Button size="small" icon={<StopRegular />} onClick={talk.stop}>Stop</Button> : <Button size="small" appearance="primary" icon={<SendRegular />} aria-label="Send" disabled={!text.trim() || !may('edit') || !screen.known} onClick={() => void send(text)} />}</div></Prompt>
      </div>
      {looking && id && <Shared chat={id} text={text} screen={open} onClose={() => setLooking(false)} />}
    </aside>
  );
}
