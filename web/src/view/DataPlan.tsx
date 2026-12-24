/** What a proposed app will keep, before it is saved. */
import { Card, Text } from '@fluentui/react-components';
import { Soft } from '../parts';
import type { DataModel } from '../types';

export function DataPlan({ model }: { model: DataModel }) {
  const role = (name: string) => model.roles?.find((r) => r.name === name)?.label ?? name;
  return (
    <>
      {model.entities.map((e) => (
        <Card key={e.name} size="small">
          <Text as="h3" weight="semibold" style={{ margin: 0 }}>{e.plural}</Text>
          <Soft>{e.fields.map((f) => `${f.label}${f.formula ? ' (calculated)' : ''}`).join(', ')}</Soft>
          {e.flow && <Soft>{e.flow.states.map((x) => x.label).join(' → ')}. {e.flow.moves.map((m) => `${m.label}: ${m.roles?.map(role).join(', ') || 'who manages the app'}`).join('; ')}</Soft>}
          {!!e.access?.length && <Soft>{e.access.map((a) => `${role(a.role)}: ${(a.may ?? ['view']).join(', ')}${a.own ? ' their own' : ''}`).join('; ')}</Soft>}
          {e.rules?.map((r) => <Soft key={r.message}>Refused: {r.message}</Soft>)}
        </Card>
      ))}
      {!!model.tallies?.length && <Soft>Kept up to date: {model.tallies.map((t) => t.label).join(', ')}</Soft>}
      {!!model.reports?.length && <Soft>Reports: {model.reports.map((r) => r.label).join(', ')}</Soft>}
    </>
  );
}
