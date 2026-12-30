import { Badge, Button, Card, Dialog, DialogActions, DialogBody, DialogContent, DialogSurface, DialogTitle, Field, Input, MessageBar, MessageBarBody, Switch, Tab, TabList, Text } from '@fluentui/react-components';
import { PRODUCT } from '../brand';
import { ArrowUploadRegular, PlugConnectedRegular } from '@fluentui/react-icons';
import { lazy, Suspense, useRef, useState } from 'react';
import { post, put, Refused, remove, seg } from '../api';
import { Ask, Empty, Icon, Loading, Soft } from '../parts';
import { Columns, Find, Page } from '../layout';
import { useData, useStudio } from '../studio';

const Maker = lazy(() => import('./Maker'));
const Actions = lazy(() => import('../view/Actions'));
interface Known { id: string; name: string; description: string; publisher: string; version: string; permissions: string[]; capabilities: { title: string; summary: string; risk: string }[] }
interface Setting { name: string; label: string; kind: string; help: string; required: boolean; value: string; set: boolean }
interface Installed extends Known { enabled: boolean; problem: string; ready: boolean; previous: string | null; used: boolean; included: boolean; settings: Setting[] }
interface Agreement { name: string; publisher: string; version: string; permissions: string[]; ours: boolean; go: (agreed: string[]) => Promise<unknown> }

function Options({ x, again }: { x: Installed; again: () => void }) {
  const { act } = useStudio();
  const [values, setValues] = useState<Record<string, string>>({});
  return (
    <form style={{ display: 'grid', gap: 10 }} onSubmit={(e) => { e.preventDefault(); void act(() => put(`extensions/${seg(x.id)}/settings`, { values }), 'Saved.').then((ok) => { if (ok) setValues({}); again(); }); }}>
      {x.settings.map((f) => (
        <Field key={f.name} label={f.label} required={f.required} hint={f.help || undefined}>
          <Input type={f.kind === 'secret' ? 'password' : 'text'} autoComplete="off" value={values[f.name] ?? f.value} placeholder={f.kind === 'secret' && f.set ? 'Saved. Type to replace it.' : ''} onChange={(_, d) => setValues({ ...values, [f.name]: d.value })} />
        </Field>
      ))}
      <div><Button type="submit" size="small" disabled={!Object.keys(values).length}>Save settings</Button></div>
    </form>
  );
}
/** The tools of an MCP server. They are listed for agreement before anything is added. */
function Connect({ open, onClose, onConnect }: { open: boolean; onClose: () => void; onConnect: (values: { name: string; address: string; key: string }) => void }) {
  const [values, setValues] = useState({ name: '', address: '', key: '' });
  const set = (name: string) => (_: unknown, d: { value: string }) => setValues({ ...values, [name]: d.value });
  return (
    <Dialog open={open} onOpenChange={(_, d) => { if (!d.open) onClose(); }}>
      <DialogSurface>
        <form onSubmit={(e) => { e.preventDefault(); onConnect(values); }}>
          <DialogBody>
            <DialogTitle>Connect an MCP server</DialogTitle>
            <DialogContent style={{ display: 'grid', gap: 10 }}>
              <Field label="Name" required><Input value={values.name} onChange={set('name')} /></Field>
              <Field label="Address" required hint="Starts with https://, or http://127.0.0.1 for a server on this computer."><Input type="url" value={values.address} onChange={set('address')} /></Field>
              <Field label="Access key" hint="Only if the server asks for one. It is kept in the vault."><Input type="password" autoComplete="off" value={values.key} onChange={set('key')} /></Field>
            </DialogContent>
            <DialogActions>
              <Button onClick={onClose}>Cancel</Button>
              <Button appearance="primary" type="submit" disabled={!values.name.trim() || !values.address.trim()}>Show its tools</Button>
            </DialogActions>
          </DialogBody>
        </form>
      </DialogSurface>
    </Dialog>
  );
}
function What({ x }: { x: Known }) {
  return <>{x.capabilities.map((c) => <div key={c.title}><Text>{c.title}</Text> <Badge size="small" appearance="tint" color={c.risk === 'Read only' ? 'success' : 'warning'}>{c.risk}</Badge><br /><Soft>{c.summary}</Soft></div>)}</>;
}
export default function Extensions() {
  const { act, may, tell, query, pref } = useStudio();
  const { data, again } = useData<{ installed: Installed[]; available: Known[]; damaged: { id: string; why: string }[] }>('extensions');
  const show = (query.get('show') ?? '').split(',').filter(Boolean);
  const [tab, setTab] = useState(show.length ? 'available' : query.get('tab') === 'actions' ? 'actions' : 'installed');
  const [find, setFind] = useState('');
  const [ask, setAsk] = useState<Agreement | null>(null);
  const [gone, setGone] = useState<Installed | null>(null);
  const [connecting, setConnecting] = useState(false);
  const file = useRef<HTMLInputElement>(null);
  if (!data) return <Page title="Extensions"><Loading /></Page>;
  const manage = may('manage');
  /** Tries it. When it asks for permissions, the person sees them first. */
  const install = async (work: (agreed: string[] | null) => Promise<unknown>, ours = false) => {
    try {
      await work(null); tell('Installed.', 'success'); again();
    } catch (e) {
      const review = e instanceof Refused && e.status === 409 ? (e.body.review as Omit<Agreement, 'go' | 'ours'>) : null;
      if (review) setAsk({ ...review, ours, go: work }); else tell(e instanceof Error ? e.message : 'This did not work.', 'error');
    }
  };
  const fits = (x: Known) => `${x.name} ${x.description} ${x.capabilities.map((c) => c.title).join(' ')}`.toLowerCase().includes(find.toLowerCase());
  const included = (id: string) => (agreed: string[] | null) => post(`extensions/${seg(id)}/install`, { agreed });
  const available = data.available.filter(fits).sort((a, b) => Number(show.includes(b.id)) - Number(show.includes(a.id)));
  return (
    <Page title="Extensions" text="New abilities for the assistant and your apps. An extension only describes what it does. It contains no program code."
      actions={manage && <><Button icon={<PlugConnectedRegular />} onClick={() => setConnecting(true)}>Connect MCP server</Button><Button icon={<ArrowUploadRegular />} onClick={() => file.current?.click()}>Install from file</Button></>}
      tools={<><Find main value={find} onFind={setFind} label={tab === 'actions' ? 'Say what you need' : 'Search extensions'} />
        <TabList selectedValue={tab} onTabSelect={(_, d) => setTab(String(d.value))}><Tab value="installed">Installed ({data.installed.length})</Tab><Tab value="available">Available ({data.available.length})</Tab><Tab value="actions">All actions</Tab>{manage && pref<boolean>('developer.on') && <Tab value="make">Make one</Tab>}</TabList></>}>
      <Connect open={connecting} onClose={() => setConnecting(false)} onConnect={(values) => { setConnecting(false); void install((agreed) => post('extensions/mcp', { ...values, agreed })); }} />
      <input ref={file} type="file" hidden accept=".apx" onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) void install((agreed) => post(`extensions/package${agreed ? `?agreed=${encodeURIComponent(JSON.stringify(agreed))}` : ''}`, f)); }} />
      {data.damaged.map((d) => <MessageBar key={d.id} intent="error"><MessageBarBody>{d.id} is damaged and switched off: {d.why}</MessageBarBody></MessageBar>)}
      {tab === 'installed' && (data.installed.filter(fits).length === 0 ? <Empty text={find ? 'No installed extension fits.' : 'No extension is installed.'}><Button onClick={() => setTab('available')}>Look at what is available</Button></Empty> : <Columns>{data.installed.filter(fits).map((x) => (
        <Card key={x.id} aria-label={x.name}>
          <div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}><Icon name="files" /><div style={{ flex: '1 1 220px' }}><Text weight="semibold">{x.name}</Text><br /><Soft>{x.publisher}, version {x.version}{x.used ? ', used by an app' : ''}</Soft></div>
            <Switch checked={x.enabled} disabled={!manage} aria-label={`${x.name} is on`} label={x.enabled ? 'On' : 'Off'} onChange={(_, d) => void act(() => post(`extensions/${seg(x.id)}/switch`, { on: d.checked })).then(again)} />
            {manage && <>{x.previous && <Button size="small" onClick={() => void act(() => post(`extensions/${seg(x.id)}/rollback`), 'The earlier version is back.').then(again)}>Back to {x.previous}</Button>}
              {x.included && <Button size="small" onClick={() => void install(included(x.id))}>Update</Button>}<Button size="small" onClick={() => setGone(x)}>Remove</Button></>}
          </div>
          <Text size={200}>{x.description}</Text>{x.problem && <MessageBar intent="warning"><MessageBarBody>{x.problem}</MessageBarBody></MessageBar>}
          <What x={x} /><Text weight="semibold">Permissions</Text><ul style={{ margin: 0, paddingLeft: 18 }}>{x.permissions.map((p) => <li key={p}>{p}</li>)}</ul>
          {x.settings.length > 0 && manage && <Options x={x} again={again} />}
        </Card>
      ))}</Columns>)}
      {tab === 'available' && (available.length === 0 ? <Empty text="Nothing else is available here." /> : <Columns>{available.map((x) => (
        <Card key={x.id} aria-label={x.name}><div style={{ display: 'flex', gap: 12, alignItems: 'center' }}><Icon name="files" /><div style={{ flex: 1 }}><Text weight="semibold">{x.name}</Text><br /><Soft>{x.publisher}, version {x.version}</Soft></div>{manage && <Button onClick={() => void install(included(x.id), true)}>Install</Button>}</div><Text size={200}>{x.description}</Text><What x={x} /></Card>
      ))}</Columns>)}
      {tab === 'actions' && <Suspense fallback={<Loading />}><Actions find={find} /></Suspense>}
      {tab === 'make' && <Suspense fallback={<Loading />}><Maker /></Suspense>}
      <Ask open={!!ask} title={`Allow ${ask?.name} ${ask?.version}?`} yes="Allow and install" onNo={() => setAsk(null)} onYes={() => { const a = ask; setAsk(null); if (a) void act(() => a.go(a.permissions), 'Installed.').then((ok) => { again(); if (ok) setTab('installed'); }); }}>
        <Text>{ask?.ours ? `It comes with ${PRODUCT}.` : `It says it is from ${ask?.publisher}. Nobody has verified this name, so install only what you got from somebody you trust.`} It asks for:</Text><ul>{ask?.permissions.map((p) => <li key={p}>{p}</li>)}</ul><Soft>An app that uses it still needs your approval.</Soft>
      </Ask>
      <Ask open={!!gone} danger title={`Remove ${gone?.name}?`} text={gone?.used ? 'Apps use it. They stay, but cannot run until it is installed again.' : 'Its settings are deleted.'} yes="Remove" onNo={() => setGone(null)} onYes={() => { const x = gone; setGone(null); if (x) void act(() => remove(`extensions/${seg(x.id)}`), 'Removed.').then(again); }} />
    </Page>
  );
}
