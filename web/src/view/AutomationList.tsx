import { Button, Card, Switch, Table, TableBody, TableCell, TableHeader, TableHeaderCell, TableRow, Text } from '@fluentui/react-components';
import { post } from '../api';
import { PHONE, useMedia } from '../media';
import { AppState, ago, Empty, Soft, StateMark } from '../parts';
import { useStudio } from '../studio';
import type { AppCard } from '../types';

/** Apps with when they start, how they went, and the switch that lets them start by themselves. */
export function AutomationList({ apps, again }: { apps: AppCard[]; again: () => void }) {
  const { go, act, may } = useStudio();
  const phone = useMedia(PHONE);
  const last = (a: AppCard) => (a.last ? <><StateMark group={a.last.group} text={a.last.state} /> <Soft>{ago(a.last.started)}</Soft></> : <Soft>Not yet</Soft>);
  const itself = (a: AppCard) => (a.state === 'on' || a.state === 'off') && <Switch checked={a.state === 'on'} disabled={!may('run')} aria-label={`${a.name} starts by itself`} onChange={(_, d) => void act(() => post(`apps/${a.id}/switch`, { on: d.checked })).then(again)} />;
  const name = (a: AppCard) => <Button appearance="transparent" style={{ paddingLeft: 0, textAlign: 'left', justifyContent: 'flex-start' }} onClick={() => go(`/apps/${a.id}`)}>{a.name}</Button>;
  return apps.length === 0 ? <Empty text="No automations yet." /> : phone ? apps.map((a) => (
        <Card key={a.id} style={{ gap: 6 }}><div style={{ display: 'flex', gap: 8, alignItems: 'center' }}><div style={{ flex: 1, minWidth: 0 }}>{name(a)}</div><AppState state={a.state} />{itself(a)}</div><Text>{a.text}</Text><div>{last(a)}</div></Card>
      )) : <Card style={{ overflowX: 'auto', padding: '4px 16px' }}>
        <Table aria-label="Automations" style={{ minWidth: 560 }}><TableHeader><TableRow><TableHeaderCell>App</TableHeaderCell><TableHeaderCell>When</TableHeaderCell><TableHeaderCell>State</TableHeaderCell><TableHeaderCell>Last run</TableHeaderCell><TableHeaderCell style={{ width: 90 }}>By itself</TableHeaderCell></TableRow></TableHeader>
          <TableBody>{apps.map((a) => (
            <TableRow key={a.id}>
              <TableCell>{name(a)}</TableCell><TableCell>{a.text}</TableCell><TableCell><AppState state={a.state} /></TableCell><TableCell>{last(a)}</TableCell><TableCell>{itself(a)}</TableCell>
            </TableRow>
          ))}</TableBody></Table>
      </Card>;
}
