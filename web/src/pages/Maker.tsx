/** For people who make extensions: write a description, see what is wrong with it and what it would be allowed to do. Installs nothing. */
import { Badge, Button, Card, Field, MessageBar, MessageBarBody, Text, Textarea } from '@fluentui/react-components';
import { useState } from 'react';
import { download, get, post } from '../api';
import { Loading, Soft } from '../parts';
import { useData, useStudio } from '../studio';
import { Code } from '../view/Safe';

interface Checked { good: boolean; problems: string[]; name?: string; version?: string; permissions?: string[]; capabilities?: { title: string; summary: string; risk: string }[] }
export default function Maker() {
  const { act } = useStudio();
  const { data } = useData<{ schema: object; example: unknown }>('extensions/schema');
  const [typed, setTyped] = useState<string | null>(null);
  const [readme, setReadme] = useState('');
  const [found, setFound] = useState<Checked | null>(null);
  const [schema, setSchema] = useState(false);
  if (!data) return <Loading />;
  const example = typeof data.example === 'string' ? data.example : JSON.stringify(data.example, null, 2);
  const text = typed ?? example;
  return (
    <Card aria-label="Make an extension"><Text as="h2" size={400} weight="semibold" style={{ margin: 0 }}>Make an extension</Text>
      <Soft>An extension is a description of web requests, their settings and results. It contains no program code. Start from this example, check it, then download the package and install it like any other.</Soft>
      <Field label="Description"><Textarea className="code" resize="vertical" value={text} onChange={(_, d) => { setTyped(d.value); setFound(null); }} textarea={{ style: { minHeight: 340 }, spellCheck: false }} /></Field>
      <Field label="Read me, for the people who install it"><Textarea resize="vertical" value={readme} onChange={(_, d) => setReadme(d.value)} /></Field>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <Button appearance="primary" onClick={() => void act(async () => setFound(await post<Checked>('extensions/check', { text })))}>Check</Button>
        <Button disabled={!found?.good} onClick={() => void act(() => download('extensions/pack', { text, readme }), 'The package is in your downloads.')}>Download package</Button>
        <Button onClick={() => { setTyped(null); setFound(null); }} disabled={typed === null}>Back to the example</Button>
        <Button aria-expanded={schema} onClick={() => setSchema(!schema)}>{schema ? 'Hide the format' : 'Show the format'}</Button>
        <Button onClick={() => void act(async () => { const all = await get<{ schema: object }>('extensions/schema'); await navigator.clipboard.writeText(JSON.stringify(all.schema, null, 2)); }, 'Copied.')}>Copy the format</Button>
      </div>
      <div role="status">{found && !found.good && <MessageBar intent="error" layout="multiline"><MessageBarBody>{found.problems.map((p) => <div key={p}>{p}</div>)}</MessageBarBody></MessageBar>}
        {found?.good && <><MessageBar intent="success"><MessageBarBody>{found.name} {found.version} is correct.</MessageBarBody></MessageBar>
          <Text weight="semibold">People would be asked for</Text><ul style={{ margin: 0, paddingLeft: 18 }}>{found.permissions?.map((p) => <li key={p}>{p}</li>)}</ul>
          {found.capabilities?.map((c) => <div key={c.title}><Text>{c.title}</Text> <Badge size="small" appearance="tint" color={c.risk === 'Read only' ? 'success' : 'warning'}>{c.risk}</Badge><br /><Soft>{c.summary}</Soft></div>)}</>}</div>
      {schema && <Code language="json" text={JSON.stringify(data.schema, null, 2)} />}
    </Card>
  );
}
