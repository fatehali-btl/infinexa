/** Where a person stands with a model on this computer (Ollama): one of four states, the plain steps, and the models found. It downloads nothing. */
import { Button, Link, makeStyles, Text, tokens } from '@fluentui/react-components';
import { ArrowClockwiseRegular, OpenRegular } from '@fluentui/react-icons';
import type { Group } from '../types';
import { Soft, StateMark } from '../parts';
import { useData } from '../studio';

interface Setup { state: 'missing' | 'stopped' | 'empty' | 'ready'; title: string; steps: string[]; models: { name: string; size: number }[]; download: string; library: string; problem: string }
const GROUP: Record<Setup['state'], Group> = { missing: 'neutral', stopped: 'warning', empty: 'warning', ready: 'good' };
const useStyles = makeStyles({
  box: { display: 'flex', flexDirection: 'column', gap: '8px', paddingTop: '8px', borderTop: `1px solid ${tokens.colorNeutralStroke2}` },
  steps: { margin: 0, paddingInlineStart: '20px', display: 'flex', flexDirection: 'column', gap: '4px' },
  model: { display: 'flex', justifyContent: 'space-between', gap: '8px', overflowWrap: 'anywhere' },
  links: { display: 'flex', gap: '12px', flexWrap: 'wrap', alignItems: 'center' },
});
/** “1.3 GB”, “700 MB”; nothing when the size is not known. */
export function sizeOf(bytes: number): string {
  if (!(bytes > 0)) return '';
  return bytes >= 1e9 ? `${(bytes / 1e9).toFixed(1)} GB` : `${Math.max(1, Math.round(bytes / 1e6))} MB`;
}
export function LocalModel() {
  const s = useStyles();
  const { data, again } = useData<Setup>('local-model');
  if (!data) return null;
  const link = (href: string, text: string) => <Link href={href} target="_blank" rel="noreferrer">{text} <OpenRegular fontSize={14} /></Link>;
  return (
    <div className={s.box} aria-label="Models on this computer" role="group">
      <Text weight="semibold">Models on this computer</Text>
      <StateMark group={GROUP[data.state]} text={data.title} />
      <ol className={s.steps}>{data.steps.map((t) => <li key={t}><Text>{t}</Text></li>)}</ol>
      {data.models.length > 0 && <div role="list" aria-label="Models found">{data.models.map((m) => <div role="listitem" key={m.name} className={s.model}><Text>{m.name}</Text><Soft>{sizeOf(m.size)}</Soft></div>)}</div>}
      <div className={s.links}>
        {data.state === 'missing' && link(data.download, 'Get Ollama')}
        {data.state === 'empty' && link(data.library, 'Models in the Ollama library')}
        <Button size="small" icon={<ArrowClockwiseRegular />} onClick={again}>Check again</Button>
      </div>
      <Soft>Nothing is downloaded or installed by this program. You do that yourself, on the page of Ollama.</Soft>
    </div>
  );
}
