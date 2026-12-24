import { Button, Card, makeStyles, Text, Textarea, tokens } from '@fluentui/react-components';
import { SendRegular } from '@fluentui/react-icons';
import { useState } from 'react';
import { AppState, ago, Icon, Page, Soft, StateMark } from '../parts';
import { useData, useStudio } from '../studio';
import { post } from '../api';
import type { AppCard, Idea, RunCard } from '../types';

export const useCards = makeStyles({
  grid: { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(250px, 1fr))', gap: '12px' },
  card: { alignItems: 'stretch', minWidth: 0 },
  head: { display: 'flex', gap: '10px', alignItems: 'center', minWidth: 0 },
  name: { minWidth: 0, flex: 1, overflowWrap: 'anywhere' },
  text: { display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden', color: tokens.colorNeutralForeground2, fontSize: tokens.fontSizeBase200 },
});
export default function Home() {
  const s = useCards();
  const { me, go, state, may, act, pref } = useStudio();
  const { data: ideas, again } = useData<Idea[]>(pref<boolean>('automation.suggestions') && may('edit') ? 'suggestions' : null);
  const reply = (i: Idea, answer: string) => act(() => post(`suggestions/${encodeURIComponent(i.key)}`, { state: answer })).then((ok) => { again(); return ok; });
  const [text, setText] = useState('');
  const apps = useData<AppCard[]>('apps').data ?? [];
  const runs = useData<RunCard[]>('runs').data ?? [];
  const shown = apps.filter((a) => !a.archived).sort((a, b) => Number(b.pinned) - Number(a.pinned) || b.updated - a.updated).slice(0, 6);
  const ask = () => { if (text.trim()) go(`/chat?ask=${encodeURIComponent(text)}`); };
  return (
    <Page title={`Welcome${me.name === 'You' ? '' : `, ${me.name}`}`} text="Say what should happen by itself. The assistant builds an app for it, and nothing runs before you approve it.">
      {may('edit') && (
        <Card>
          <Textarea size="large" rows={3} resize="vertical" value={text} onChange={(_, d) => setText(d.value)} placeholder="For example: Every morning at 9, check my websites and tell me when one is slow" aria-label="What should happen by itself?"
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); ask(); } }} />
          <div><Button appearance="primary" icon={<SendRegular />} disabled={!text.trim()} onClick={ask}>Ask the assistant</Button></div>
        </Card>
      )}
      {!!state?.approvals && <Card onClick={() => go('/approvals')}><StateMark group="waiting" text={`${state.approvals} ${state.approvals === 1 ? 'decision waits' : 'decisions wait'} for you`} /></Card>}
      {!!state?.problems && <Card onClick={() => go('/activity?only=problems')}><StateMark group="bad" text={`${state.problems} ${state.problems === 1 ? 'run needs' : 'runs need'} your attention`} /></Card>}
      {!!ideas?.length && <Text as="h2" size={400} weight="semibold" style={{ margin: 0 }}>Suggestions</Text>}
      {ideas?.map((i) => (
        <Card key={i.key} aria-label={`Suggestion for ${i.name}`}><Text weight="semibold">{i.name}: {i.title}</Text><Soft>{i.why} Nothing changes before you review and approve it.</Soft>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <Button size="small" appearance="primary" onClick={() => void act(async () => { const chat = (await post<{ id: string }>(`chats?app_id=${i.app}`)).id; await post(`chats/${chat}/messages`, { text: i.ask }); await post(`suggestions/${encodeURIComponent(i.key)}`, { state: 'accepted' }); go(`/chat/${chat}`); })}>Look at the change</Button>
            <Button size="small" onClick={() => void reply(i, 'snoozed')}>In a week</Button><Button size="small" appearance="subtle" onClick={() => void reply(i, 'dismissed')}>No, thank you</Button>
          </div></Card>
      ))}
      {shown.length > 0 && <Text as="h2" size={400} weight="semibold" style={{ margin: 0 }}>Your apps</Text>}
      <div className={s.grid}>
        {shown.map((a) => (
          <Card key={a.id} className={s.card} onClick={() => go(`/apps/${a.id}`)}>
            <div className={s.head}><Icon name={a.icon} /><Text className={s.name} weight="semibold">{a.name}</Text></div>
            <div><AppState state={a.state} /></div><Soft>{a.last ? `${a.last.state}, ${ago(a.last.started)}` : a.text}</Soft>
          </Card>
        ))}
      </div>
      {runs.length > 0 && <Text as="h2" size={400} weight="semibold" style={{ margin: 0 }}>Latest runs</Text>}
      {runs.slice(0, 6).map((r) => (
        <div key={r.id} style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
          <Button appearance="transparent" onClick={() => go(`/activity/${r.id}`)}>{r.name}</Button><StateMark group={r.group} text={r.state} /><Soft>{ago(r.started)}</Soft>
        </div>
      ))}
    </Page>
  );
}
