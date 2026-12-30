import { Button, Card, Text } from '@fluentui/react-components';
import { post, seg } from '../api';
import { ago, Empty, Loading, Soft } from '../parts';
import { Columns, Page } from '../layout';
import { useData, useStudio } from '../studio';
import type { AppDetail, Decision } from '../types';
import { Review } from '../view/Review';

export default function Approvals() {
  const { act, may, go } = useStudio();
  const { data, again } = useData<{ apps: AppDetail[]; questions: Decision[] }>('approvals');
  if (!data) return <Page title="Approvals"><Loading /></Page>;
  const decide = (d: Decision, on: boolean) => void act(() => post(`decisions/${seg(d.run)}/${seg(d.step)}`, { on }), on ? 'Agreed. The run goes on.' : 'Declined. The step does not run.').then(again);
  return (
    <Page title="Approvals" text="Nothing with an effect happens without your approval.">
      {data.apps.length + data.questions.length === 0 && <Empty text="Nothing waits for you." />}
      <Columns>{data.questions.map((d) => (
        <Card key={d.run + d.step} aria-label={`Question of ${d.name}`}>
          <Text weight="semibold">{d.name} waits for an answer</Text><Text style={{ whiteSpace: 'pre-wrap' }}>{d.text}</Text><Soft>{ago(d.asked)}</Soft>
          <div style={{ display: 'flex', gap: 8 }}>
            {may('approve') && <><Button appearance="primary" onClick={() => decide(d, true)}>Agree</Button><Button onClick={() => decide(d, false)}>Decline</Button></>}<Button appearance="subtle" onClick={() => go(`/activity/${seg(d.run)}`)}>Open run</Button>
          </div>
        </Card>
      ))}
      {data.apps.map((a) => <Review key={a.id} app={a} again={again} />)}</Columns>
    </Page>
  );
}
