/** Exactly what an approval allows. The same card everywhere, so that no page can ask for less. */
import { Badge, Button, Card, MessageBar, MessageBarBody, Text, tokens } from '@fluentui/react-components';
import { useState } from 'react';
import { post, seg } from '../api';
import { Soft, StateMark } from '../parts';
import { useStudio } from '../studio';
import type { AppDetail } from '../types';

interface Tried { good: boolean; steps: { id: string; title: string; lines: string[] }[] }
export function Preview({ id }: { id: string }) {
  const { act } = useStudio();
  const [tried, setTried] = useState<Tried | null>(null);
  const [busy, setBusy] = useState(false);
  return (
    <>
      <div><Button size="small" disabled={busy} onClick={() => { setBusy(true); void act(async () => setTried(await post<Tried>(`apps/${seg(id)}/preview`))).then(() => setBusy(false)); }}>{busy ? 'Checking…' : 'Preview without changes'}</Button></div>
      {tried && (
        <Card appearance="outline" aria-label="Preview">
          <StateMark group={tried.good ? 'good' : 'warning'} text={tried.good ? 'Every step can run. Nothing was changed.' : 'Some steps would not run as they are. Nothing was changed.'} />
          {tried.steps.map((x) => <div key={x.id}><Text weight="semibold">{x.title}</Text>{x.lines.map((l, n) => <div key={n}><Soft>{l}</Soft></div>)}</div>)}
        </Card>
      )}
    </>
  );
}
export function Review({ app, again }: { app: AppDetail; again: () => void }) {
  const { act, may } = useStudio();
  const review = app.review;
  if (!review) return null;
  return (
    <Card aria-label={`Approval of ${app.name}`}>
      <Text as="h2" size={400} weight="semibold" style={{ margin: 0 }}>{app.name}: approve what it may do</Text>
      <Text>{review.when}</Text>
      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>{review.risks.map((r) => <Badge key={r} appearance="tint" color={r === 'Read only' ? 'success' : r === 'Can delete' || r === 'Runs a script' ? 'danger' : 'warning'}>{r}</Badge>)}</div>
      <div style={{ maxHeight: 320, overflowY: 'auto' }}>{review.lines.map((l, n) => <div key={n} style={l.inside ? { margin: '6px 0 6px 4px', paddingLeft: 14, borderLeft: `2px solid ${tokens.colorNeutralStroke1}` } : { padding: '6px 0' }}><Text weight="semibold">{l.title}</Text><br />{l.settings && <><Soft>{l.settings}</Soft><br /></>}<Soft>{l.access}</Soft></div>)}</div>
      {review.problems.map((p) => <MessageBar key={p.text} intent="error"><MessageBarBody>{p.text}</MessageBarBody></MessageBar>)}
      {may('approve') ? (
        <div style={{ display: 'flex', gap: 8 }}>
          <Button appearance="primary" disabled={review.problems.length > 0} onClick={() => void act(() => post(`apps/${seg(app.id)}/approve`, { version: app.version }), 'Approved.').then(again)}>Approve</Button>
          <Button onClick={() => void act(() => post(`apps/${seg(app.id)}/reject`), 'Not approved. It does not run.').then(again)}>Do not approve</Button>
        </div>
      ) : <Soft>A reviewer or an owner of this workspace approves it.</Soft>}
      {may('run') && <Preview id={app.id} />}
    </Card>
  );
}
