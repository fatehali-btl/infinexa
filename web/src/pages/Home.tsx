import { Button, Card, makeStyles, Text, Textarea, tokens } from '@fluentui/react-components';
import { AlertUrgentRegular, HistoryRegular, SendRegular } from '@fluentui/react-icons';
import { useState } from 'react';
import { AppState, ago, Icon, Prompt, Soft, StateMark } from '../parts';
import { Columns, Heading, Page, Section } from '../layout';
import { useData, useStudio } from '../studio';
import { post, seg } from '../api';
import type { AppCard, Idea, RunCard } from '../types';

export const useCards = makeStyles({
  card: { alignItems: 'stretch', minWidth: 0 },
  head: { display: 'flex', gap: '10px', alignItems: 'center', minWidth: 0 },
  name: { minWidth: 0, flex: 1, overflowWrap: 'anywhere' },
  row: { justifyContent: 'flex-start', fontWeight: tokens.fontWeightRegular },
  run: { display: 'flex', gap: '4px 12px', alignItems: 'center', flexWrap: 'wrap', minHeight: '44px', ':not(:first-child)': { borderTop: `1px solid ${tokens.colorNeutralStroke2}` } },
  text: { display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden', color: tokens.colorNeutralForeground2, fontSize: tokens.fontSizeBase200 },
});
export default function Home() {
  const s = useCards();
  const { me, go, state, may, act, pref } = useStudio();
  const { data: ideas, again } = useData<Idea[]>(pref<boolean>('automation.suggestions') && may('edit') ? 'suggestions' : null);
  const reply = (i: Idea, answer: string) => act(() => post(`suggestions/${seg(i.key)}`, { state: answer })).then((ok) => { again(); return ok; });
  const [text, setText] = useState('');
  const apps = useData<AppCard[]>('apps').data ?? [];
  const runs = useData<RunCard[]>('runs').data ?? [];
  const shown = apps.filter((a) => !a.archived).sort((a, b) => Number(b.pinned) - Number(a.pinned) || b.updated - a.updated).slice(0, 9);
  const ask = () => { if (text.trim()) go(`/chat?ask=${encodeURIComponent(text)}`); };
  const waiting = (state?.approvals ?? 0) + (state?.problems ?? 0);
  const aside = <>
    <Section title="Needs your attention" icon={AlertUrgentRegular}>
      {waiting === 0 && <Soft>Nothing waits for you.</Soft>}
      {!!state?.approvals && <Button className={s.row} appearance="subtle" onClick={() => go('/approvals')}><StateMark group="waiting" text={`${state.approvals} ${state.approvals === 1 ? 'decision waits' : 'decisions wait'} for you`} /></Button>}
      {!!state?.problems && <Button className={s.row} appearance="subtle" onClick={() => go('/activity?only=problems')}><StateMark group="bad" text={`${state.problems} ${state.problems === 1 ? 'run needs' : 'runs need'} your attention`} /></Button>}
    </Section>
    <Section title="Latest runs" icon={HistoryRegular} actions={runs.length > 0 && <Button size="small" appearance="transparent" onClick={() => go('/activity')}>Show all</Button>}>
      {runs.length === 0 && <Soft>Nothing has run yet.</Soft>}
      {runs.length > 0 && <div>{runs.slice(0, 8).map((r) => (
        <div key={r.id} className={s.run}>
          <Button className={s.name} style={{ justifyContent: 'flex-start', textAlign: 'left', padding: 0, minWidth: 0 }} appearance="transparent" onClick={() => go(`/activity/${seg(r.id)}`)}>{r.name}</Button><StateMark group={r.group} text={r.state} /><Soft>{ago(r.started)}</Soft>
        </div>
      ))}</div>}
    </Section>
  </>;
  return (
    <Page layout="dashboard" aside={aside} title={`Welcome${me.name === 'You' ? '' : `, ${me.name}`}`} text="Say what should happen by itself. The assistant builds an app for it, and nothing runs before you approve it.">
      {may('edit') && (
        <Prompt>
          <Textarea size="large" rows={3} resize="vertical" value={text} onChange={(_, d) => setText(d.value)} placeholder="For example: Every morning at 9, check my websites and tell me when one is slow" aria-label="What should happen by itself?"
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); ask(); } }} />
          <div style={{ display: 'flex', justifyContent: 'flex-end' }}><Button appearance="primary" icon={<SendRegular />} disabled={!text.trim()} onClick={ask}>Ask the assistant</Button></div>
        </Prompt>
      )}
      {!!ideas?.length && <Heading>Suggestions</Heading>}
      {ideas?.map((i) => (
        <Card key={i.key} aria-label={`Suggestion for ${i.name}`}><Text weight="semibold">{i.name}: {i.title}</Text><Soft>{i.why} Nothing changes before you review and approve it.</Soft>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <Button size="small" appearance="primary" onClick={() => void act(async () => { const chat = (await post<{ id: string }>(`chats?app_id=${encodeURIComponent(i.app)}`)).id; await post(`chats/${seg(chat)}/messages`, { text: i.ask }); await post(`suggestions/${seg(i.key)}`, { state: 'accepted' }); go(`/chat/${seg(chat)}`); })}>Look at the change</Button>
            <Button size="small" onClick={() => void reply(i, 'snoozed')}>In a week</Button><Button size="small" appearance="subtle" onClick={() => void reply(i, 'dismissed')}>No, thank you</Button>
          </div></Card>
      ))}
      {shown.length > 0 && <Heading>Your apps</Heading>}
      <Columns of="cards">
        {shown.map((a) => (
          <Card key={a.id} className={s.card} onClick={() => go(`/apps/${seg(a.id)}`)}>
            <div className={s.head}><Icon name={a.icon} /><Text className={s.name} weight="semibold">{a.name}</Text></div>
            <div><AppState state={a.state} /></div><Soft>{a.last ? `${a.last.state}, ${ago(a.last.started)}` : a.text}</Soft>
          </Card>
        ))}
      </Columns>
    </Page>
  );
}
