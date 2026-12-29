import { Button, Card, Switch, Text } from '@fluentui/react-components';
import { post, put } from '../api';
import { Icon, Loading, Soft, StateMark } from '../parts';
import { Columns, Page } from '../layout';
import { useData, useStudio } from '../studio';

interface Device { id: string; name: string; system: string; ready: boolean; text: string; running: number; paused: boolean; capabilities: string[]; sign_in: boolean }
export default function Devices() {
  const { act, may } = useStudio();
  const { data, again } = useData<Device[]>('devices');
  if (!data) return <Page title="Devices"><Loading /></Page>;
  return (
    <Page title="Devices" text="Where steps run that need a computer, such as Git, files and applications.">
      <Columns>{data.map((d) => (
        <Card key={d.id}><div style={{ display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap' }}><Icon name="computer" /><div style={{ flex: '1 1 200px' }}><Text weight="semibold">{d.name}</Text><br /><Soft>{d.system}</Soft></div>
          <StateMark group={d.ready ? (d.paused ? 'warning' : 'good') : 'bad'} text={d.ready ? (d.paused ? 'Paused' : d.running ? `${d.running} running` : 'Ready') : d.text} />{!d.ready && may('manage') && <Button onClick={() => void act(() => post('devices/this/restart')).then(again)}>Start it</Button>}</div>
          <Switch checked={d.sign_in} disabled={!may('manage')} label="Start with Windows, so that schedules work without opening this page" onChange={(_, x) => void act(() => put('devices/this/sign-in', { on: x.checked })).then(again)} />
          <Text weight="semibold">What it can do</Text><Soft>{d.capabilities.join(', ')}</Soft></Card>
      ))}</Columns>
    </Page>
  );
}
