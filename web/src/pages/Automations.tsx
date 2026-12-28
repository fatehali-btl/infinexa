import { Button, Card, Switch, Table, TableBody, TableCell, TableHeader, TableHeaderCell, TableRow, Text } from '@fluentui/react-components';
import { PauseRegular, PlayRegular, StopRegular } from '@fluentui/react-icons';
import { useState } from 'react';
import { post } from '../api';
import { AppState, ago, Ask, Empty, Loading, Soft, StateMark } from '../parts';
import { Page } from '../layout';
import { PHONE, useMedia } from '../media';
import { useData, useStudio } from '../studio';
import type { AppCard } from '../types';

/** What runs by itself, and the two switches that hold everything. */
export default function Automations() {
  const { go, act, may, state } = useStudio();
  const { data, again } = useData<AppCard[]>('apps');
  const [stop, setStop] = useState(false);
  const phone = useMedia(PHONE);
  if (!data) return <Loading />;
  const apps = data.filter((a) => !a.archived);
  const paused = !!state?.agent.paused;
  const last = (a: AppCard) => (a.last ? <><StateMark group={a.last.group} text={a.last.state} /> <Soft>{ago(a.last.started)}</Soft></> : <Soft>Not yet</Soft>);
  const itself = (a: AppCard) => (a.state === 'on' || a.state === 'off') && <Switch checked={a.state === 'on'} disabled={!may('run')} aria-label={`${a.name} starts by itself`} onChange={(_, d) => void act(() => post(`apps/${a.id}/switch`, { on: d.checked })).then(again)} />;
  const name = (a: AppCard) => <Button appearance="transparent" style={{ paddingLeft: 0, textAlign: 'left', justifyContent: 'flex-start' }} onClick={() => go(`/apps/${a.id}`)}>{a.name}</Button>;
  return (
    <Page title="Automations" text={state?.agent.running ? `${state.agent.running} running now` : 'Nothing is running now'}
      actions={may('run') && <>
        <Button icon={paused ? <PlayRegular /> : <PauseRegular />} onClick={() => void act(() => post('pause', { on: !paused }))}>{paused ? 'Continue' : 'Pause all'}</Button>
        <Button icon={<StopRegular />} disabled={!state?.agent.running} onClick={() => setStop(true)}>Stop all runs</Button></>}>
      {apps.length === 0 ? <Empty text="No automations yet." /> : phone ? apps.map((a) => (
        <Card key={a.id} style={{ gap: 6 }}><div style={{ display: 'flex', gap: 8, alignItems: 'center' }}><div style={{ flex: 1, minWidth: 0 }}>{name(a)}</div><AppState state={a.state} />{itself(a)}</div><Text>{a.text}</Text><div>{last(a)}</div></Card>
      )) : <Card style={{ overflowX: 'auto', padding: '4px 16px' }}>
        <Table aria-label="Automations" style={{ minWidth: 560 }}><TableHeader><TableRow><TableHeaderCell>App</TableHeaderCell><TableHeaderCell>When</TableHeaderCell><TableHeaderCell>State</TableHeaderCell><TableHeaderCell>Last run</TableHeaderCell><TableHeaderCell style={{ width: 90 }}>By itself</TableHeaderCell></TableRow></TableHeader>
          <TableBody>{apps.map((a) => (
            <TableRow key={a.id}>
              <TableCell>{name(a)}</TableCell><TableCell>{a.text}</TableCell><TableCell><AppState state={a.state} /></TableCell><TableCell>{last(a)}</TableCell><TableCell>{itself(a)}</TableCell>
            </TableRow>
          ))}</TableBody></Table>
      </Card>}
      <Ask open={stop} danger title="Stop all runs?" text="Each run ends after its current step. What was done already stays." yes="Stop all" onNo={() => setStop(false)} onYes={() => { setStop(false); void act(() => post('stop'), 'All runs are stopping.'); }} />
    </Page>
  );
}
