import { Button, Card, Field, Input, Text } from '@fluentui/react-components';
import { useState } from 'react';
import { put, remove } from '../api';
import { Ask, Loading, Page, StateMark } from '../parts';
import { useData, useStudio } from '../studio';

export default function Connections() {
  const { act, may, tell, go } = useStudio();
  const { data, again } = useData<{ n8n: { known: boolean; address: string; ready?: boolean; text?: string } }>('connections');
  const [address, setAddress] = useState<string | null>(null);
  const [key, setKey] = useState('');
  const [off, setOff] = useState(false);
  if (!data) return <Loading />;
  const n = data.n8n;
  return (
    <Page title="Connections" text="Services that steps can use. Keys stay in the vault of this computer and are never sent to the browser.">
      <Card><Text as="h2" size={400} weight="semibold" style={{ margin: 0 }}>n8n</Text>
        <Text>Runs steps that need online services such as email or Slack. AutoPilot Studio does not contain n8n. Connect one that you run yourself.</Text>
        <StateMark group={n.known ? (n.ready ? 'good' : 'bad') : 'neutral'} text={n.known ? (n.text ?? '') : 'Not connected'} />
        {may('manage') && <form style={{ display: 'grid', gap: 12, maxWidth: 460 }} onSubmit={(e) => { e.preventDefault(); void act(async () => { const r = await put<{ ready: boolean; text: string }>('connections/n8n', { address: address ?? n.address, key }); setKey(''); tell(r.text, r.ready ? 'success' : 'error'); }).then(again); }}>
          <Field label="Address"><Input type="url" value={address ?? n.address} placeholder="http://127.0.0.1:5678" onChange={(_, d) => setAddress(d.value)} /></Field>
          <Field label="API key" hint="Make one in n8n under Settings, n8n API."><Input type="password" autoComplete="off" value={key} placeholder={n.known ? 'Saved. Type to replace it.' : ''} onChange={(_, d) => setKey(d.value)} /></Field>
          <div style={{ display: 'flex', gap: 8 }}><Button type="submit" appearance="primary" disabled={!(address ?? n.address) || (!key && !n.known)}>{n.known ? 'Check and save' : 'Connect'}</Button>{n.known && <Button onClick={() => setOff(true)}>Disconnect</Button>}</div>
        </form>}
      </Card>
      <Card><Text as="h2" size={400} weight="semibold" style={{ margin: 0 }}>Other services</Text><Text>Extensions connect further services, for example Jira or any REST service with an OpenAPI description.</Text><div><Button onClick={() => go('/extensions')}>Open Extensions</Button></div></Card>
      <Card><Text as="h2" size={400} weight="semibold" style={{ margin: 0 }}>Assistant</Text><Text>Choose who answers in the chat.</Text><div><Button onClick={() => go('/settings?group=Assistant')}>Open settings of the assistant</Button></div></Card>
      <Ask open={off} title="Disconnect n8n?" text="Apps that use it stop running. Workflows in n8n itself stay as they are." yes="Disconnect" onNo={() => setOff(false)} onYes={() => { setOff(false); void act(() => remove('connections/n8n')).then(again); }} />
    </Page>
  );
}
