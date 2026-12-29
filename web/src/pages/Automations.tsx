import { Button } from '@fluentui/react-components';
import { PauseRegular, PlayRegular, StopRegular } from '@fluentui/react-icons';
import { useState } from 'react';
import { post } from '../api';
import { Ask, Loading } from '../parts';
import { Page } from '../layout';
import { useData, useStudio } from '../studio';
import type { AppCard } from '../types';
import { AutomationList } from '../view/AutomationList';

/** What runs by itself, and the two switches that hold everything. */
export default function Automations() {
  const { act, may, state } = useStudio();
  const { data, again } = useData<AppCard[]>('apps');
  const [stop, setStop] = useState(false);
  if (!data) return <Page title="Automations"><Loading /></Page>;
  const apps = data.filter((a) => !a.archived);
  const paused = !!state?.agent.paused;
  return (
    <Page title="Automations" text={state?.agent.running ? `${state.agent.running} running now` : 'Nothing is running now'}
      actions={may('run') && <>
        <Button icon={paused ? <PlayRegular /> : <PauseRegular />} onClick={() => void act(() => post('pause', { on: !paused }))}>{paused ? 'Continue' : 'Pause all'}</Button>
        <Button icon={<StopRegular />} disabled={!state?.agent.running} onClick={() => setStop(true)}>Stop all runs</Button></>}>
      <AutomationList apps={apps} again={again} />
      <Ask open={stop} danger title="Stop all runs?" text="Each run ends after its current step. What was done already stays." yes="Stop all" onNo={() => setStop(false)} onYes={() => { setStop(false); void act(() => post('stop'), 'All runs are stopping.'); }} />
    </Page>
  );
}
