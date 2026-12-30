/** What to do with a run that did not finish: go on safely, look at each step, or begin a new one knowing what happens twice. */
import {
  Button, Checkbox, Dialog, DialogActions, DialogBody, DialogContent, DialogSurface, DialogTitle, MessageBar, MessageBarBody, Spinner, Text,
} from '@fluentui/react-components';
import { useState } from 'react';
import { post, seg } from '../api';
import { Soft, StateMark } from '../parts';
import { useData, useStudio } from '../studio';
import type { Fate, GoingOn, Group } from '../types';

const FATE: Record<Fate, [Group, string]> = {
  keep: ['good', 'Stays as it is'], rest: ['good', 'What worked stays, the rest is done'], run: ['waiting', 'Is done now'], again: ['waiting', 'Is done again'], new: ['waiting', 'Is done now'], stop: ['bad', 'Stands in the way'],
};
const count = (n: number, one: string, many: string) => (n ? [`${n} ${n === 1 ? one : many}`] : []);

/** Whether a run needs this question instead of a plain start. */
export const asks = (run: { repeats: string[]; finished: number | null } | null | undefined) => !!run?.finished && run.repeats.length > 0;

export function Recover({ run, onClose, onStarted }: { run: string; onClose: () => void; onStarted: (run: string) => void }) {
  const { act, go, may } = useStudio();
  const { data: x, problem, again } = useData<GoingOn>(`runs/${seg(run)}/going-on`);
  const [open, setOpen] = useState<boolean | null>(null);
  const [whole, setWhole] = useState(false);
  const [sure, setSure] = useState(false);
  const [busy, setBusy] = useState(false);
  const start = (query: string) => { if (!x) return; setBusy(true); void act(async () => { onStarted((await post<{ run: string }>(`apps/${seg(x.app)}/run?${query}`)).run); }).finally(() => { setBusy(false); void again(); }); };
  const number = (...fates: Fate[]) => x?.steps.filter((s) => fates.includes(s.fate)).length ?? 0;
  const ready = !!x && x.possible && x.useful && x.approved;
  const list = open ?? (!!x && !x.possible);
  return (
    <Dialog open onOpenChange={(_, d) => { if (!d.open) onClose(); }}>
      <DialogSurface>
        <DialogBody>
          <DialogTitle>{whole ? 'Start a completely new run?' : 'The last run did not finish'}</DialogTitle>
          <DialogContent style={{ display: 'grid', gap: 12, alignContent: 'start' }}>
            {problem ? <MessageBar intent="error"><MessageBarBody>{problem}</MessageBarBody></MessageBar> : !x ? <Spinner label="Looking at each step" /> : whole ? (
              <>
                <Text>A new run begins with the first step and knows nothing of the last one. {x.repeats.length ? 'This took effect already and happens a second time:' : 'Nothing of the last run took effect, so nothing happens twice.'}</Text>
                {x.repeats.length > 0 && <>
                  <ul style={{ margin: 0, paddingInlineStart: 20 }} aria-label="Happens a second time">{x.repeats.map((r) => <li key={r}>{r}</li>)}</ul>
                  <Checkbox checked={sure} onChange={(_, d) => setSure(d.checked === true)} label="I know that this happens a second time." />
                </>}
              </>
            ) : (
              <>
                {x.changed && <Text>The app was changed since that run. Each step was compared.</Text>}
                {!x.approved && <MessageBar intent="warning" layout="multiline"><MessageBarBody>Review and approve the changed app first. This is what would happen then.</MessageBarBody></MessageBar>}
                {x.possible
                  ? <Text>{x.useful ? `Going on is safe: ${[...count(number('keep'), 'step stays as it is', 'steps stay as they are'), ...count(number('rest'), 'does only what is left', 'do only what is left'), ...count(number('run', 'new'), 'is done now', 'are done now'), ...count(number('again'), 'is done again', 'are done again')].join(', ')}.` : 'Nothing of that run can be used, so a new run does the same.'}</Text>
                  : <MessageBar intent="error" layout="multiline"><MessageBarBody><b>Going on safely is not possible.</b><ul style={{ margin: '4px 0 0', paddingInlineStart: 20 }}>{x.reasons.map((r) => <li key={r}>{r}</li>)}</ul></MessageBarBody></MessageBar>}
                {x.notes.map((n) => <MessageBar key={n} intent="warning" layout="multiline"><MessageBarBody>{n}</MessageBarBody></MessageBar>)}
                <div><Button size="small" aria-expanded={list} onClick={() => setOpen(!list)}>{list ? 'Hide the steps' : 'Review affected steps'}</Button></div>
                {list && <ul aria-label="What becomes of each step" style={{ listStyle: 'none', margin: 0, padding: 0, display: 'grid', gap: 10 }}>{x.steps.map((s) => (
                  <li key={s.id} style={{ display: 'grid', gap: 2 }}><Text weight="semibold">{s.title}</Text><StateMark group={FATE[s.fate][0]} text={`${FATE[s.fate][1]}${s.kept ? ` (${s.kept} done)` : ''}`} />{s.why && s.fate !== 'stop' && <Soft>It {s.why}</Soft>}</li>
                ))}</ul>}
              </>
            )}
          </DialogContent>
          <DialogActions fluid>
            {whole ? <>
              <Button onClick={() => { setWhole(false); setSure(false); }}>Back</Button>
              <Button appearance="primary" disabled={busy || !may('run') || (!!x?.repeats.length && !sure)} onClick={() => start('again=true')}>Start a completely new run</Button>
            </> : <>
              <Button onClick={onClose}>Cancel</Button>
              {x && !x.approved ? <Button appearance="primary" onClick={() => { onClose(); go(`/apps/${seg(x.app)}`); }}>Review the app</Button> : <>
                <Button disabled={!x || !may('run')} onClick={() => setWhole(true)}>Start a completely new run</Button>
                <Button appearance="primary" disabled={busy || !ready || !may('run')} onClick={() => { if (x) start(`retry=${encodeURIComponent(x.run)}&plan=${encodeURIComponent(x.token)}`); }}>Continue safely</Button>
              </>}
            </>}
          </DialogActions>
        </DialogBody>
      </DialogSurface>
    </Dialog>
  );
}
