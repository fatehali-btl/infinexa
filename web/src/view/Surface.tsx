/** The part of A2UI that questions use: columns, texts, text fields, choices and one button. Anything else is refused as a whole. */
import { Button, Field, Input, MessageBar, MessageBarBody, Select, Text } from '@fluentui/react-components';
import { useState } from 'react';
import type { Json, Surface as Message } from '../types';

const KNOWN = new Set(['Column', 'Text', 'TextField', 'ChoicePicker', 'Button']);
type Part = Message['createSurface']['components'][number];
const pathOf = (v: Json | undefined) => (v && typeof v === 'object' && !Array.isArray(v) && typeof v['@path'] === 'string' ? v['@path'].slice(1) : '');

export function Surface({ message, onEvent }: { message: Message; onEvent: (name: string, values: Record<string, Json>) => void }) {
  const [data, setData] = useState<Record<string, Json>>(message.createSurface.dataModel);
  const parts = new Map(message.createSurface.components.map((c) => [c.id, c]));
  if (message.version !== '1.0' || message.createSurface.components.some((c) => !KNOWN.has(c.component))) return <MessageBar intent="warning"><MessageBarBody>These questions cannot be shown. Fill in the form of the app instead.</MessageBarBody></MessageBar>;
  const words = (c: Part | undefined) => { const at = pathOf(c?.text); return String(at ? data[at] ?? '' : c?.text ?? ''); };
  const draw = (id: string, seen: string[]): React.ReactNode => {
    const c = parts.get(id);
    if (!c || seen.includes(id)) return null;
    const at = pathOf(c.value);
    const set = (v: Json) => setData((old) => ({ ...old, [at]: v }));
    switch (c.component) {
      case 'Column': return <div key={id} style={{ display: 'grid', gap: 12 }}>{Array.isArray(c.children) && c.children.map((x) => draw(String(x), [...seen, id]))}</div>;
      case 'Text': return <Text key={id}>{words(c)}</Text>;
      case 'TextField': return <Field key={id} label={String(c.label ?? '')}><Input value={String(data[at] ?? '')} onChange={(_, d) => set(d.value)} /></Field>;
      case 'ChoicePicker': {
        const now = data[at];
        return <Field key={id} label={String(c.label ?? '')}><Select value={String(Array.isArray(now) ? now[0] ?? '' : now ?? '')} onChange={(_, d) => set([d.value])}>{Array.isArray(c.options) && c.options.map((o) => { const x = o as Record<string, Json>; return <option key={String(x.value)} value={String(x.value)}>{String(x.label)}</option>; })}</Select></Field>;
      }
      default: {
        const event = ((c.action as Record<string, Json>)?.event ?? {}) as Record<string, Json>;
        const context = (event.context ?? {}) as Record<string, Json>;
        return <div key={id}><Button appearance={c.variant === 'primary' ? 'primary' : 'secondary'} onClick={() => onEvent(String(event.name ?? ''), Object.fromEntries(Object.entries(context).map(([k, v]) => { const x = pathOf(v) ? data[pathOf(v)] ?? '' : v; return [k, Array.isArray(x) ? x[0] ?? '' : x]; })))}>{words(parts.get(String(c.child)))}</Button></div>;
      }
    }
  };
  return <>{draw('root', [])}</>;
}
