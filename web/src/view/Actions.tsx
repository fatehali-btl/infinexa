/** What the program can do, and what is there already for a wish. */
import { Badge, Button, Card, Text } from '@fluentui/react-components';
import { useState } from 'react';
import { Columns } from '../layout';
import { Empty, Loading, Soft } from '../parts';
import { useData, useStudio } from '../studio';

interface Shape { title: string }
interface Action {
  id: string; version: number; title: string; purpose: string; category: string; source: string; input: { properties: Record<string, Shape>; required: string[] }; output: { properties: Record<string, Shape> };
  systems: string[]; runs_in: string; needs: string[]; risk: string; preview: boolean; cancel: boolean; retry: string; available: boolean; why_not: string;
}
interface Hit { kind: string; id: string; title: string; text: string; to: string; ready: boolean }
const KIND: Record<string, string> = { app: 'App', action: 'Action', template: 'Template', extension: 'Extension, not installed' };
const names = (all: Record<string, Shape>, required: string[] = []) => Object.entries(all).map(([k, v]) => v.title + (required.includes(k) ? ' (needed)' : '')).join(', ');

export default function Actions({ find }: { find: string }) {
  const { go } = useStudio();
  const wish = find.trim();
  const { data } = useData<Action[]>('registry');
  const { data: hits } = useData<Hit[]>(wish.length > 2 ? `discover?q=${encodeURIComponent(wish)}` : null);
  const [open, setOpen] = useState('');
  if (!data) return <Loading />;
  if (wish.length > 2) return !hits ? <Loading /> : hits.length === 0 ? <Empty text="Nothing here fits yet. Describe it in a chat."><Button appearance="primary" onClick={() => go(`/chat?ask=${encodeURIComponent(wish)}`)}>Ask in a chat</Button></Empty> : (
    <Card>{hits.map((h) => <div key={h.kind + h.id} style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}><div style={{ flex: '1 1 240px', minWidth: 0 }}><Text weight="semibold">{h.title}</Text> <Badge size="small" appearance="outline">{KIND[h.kind] ?? h.kind}</Badge><br /><Soft>{h.text}</Soft></div>
      {h.kind !== 'action' && <Button size="small" aria-label={`Open ${h.title}`} onClick={() => go(h.to)}>Open</Button>}</div>)}</Card>
  );
  return <Columns of="cards">{data.map((a) => (
    <Card key={a.id} aria-label={a.title}>
      <div><Text weight="semibold">{a.title}</Text> <Badge size="small" appearance="tint" color={a.risk === 'Read only' ? 'success' : 'warning'}>{a.risk}</Badge>{!a.available && <Badge size="small" appearance="outline">Not here</Badge>}<br /><Soft>{a.available ? a.purpose : a.why_not}</Soft></div>
      {open === a.id && <Soft>
        Settings: {names(a.input.properties, a.input.required) || 'none'}<br />Gives: {names(a.output.properties)}<br />Runs in the {a.runs_in}{a.needs.length > 0 && `, needs ${a.needs.join(', ')}`}<br />
        {a.preview ? 'Can be tried first without changing anything' : 'Cannot be tried first'}. {a.cancel ? 'Can be stopped' : 'Cannot be stopped once sent'}. Repeated {a.retry}.<br />{a.id}, version {a.version}, {a.source}</Soft>}
      <div><Button size="small" aria-expanded={open === a.id} aria-label={`Details of ${a.title}`} onClick={() => setOpen(open === a.id ? '' : a.id)}>{open === a.id ? 'Less' : 'Details'}</Button></div>
    </Card>))}</Columns>;
}
