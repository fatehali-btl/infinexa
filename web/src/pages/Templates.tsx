import { Button, Card, Text } from '@fluentui/react-components';
import { Fragment, useState } from 'react';
import { post, remove, seg } from '../api';
import { Ask, Empty, Icon, Loading } from '../parts';
import { Columns, Find, Heading, Page } from '../layout';
import { useData, useStudio } from '../studio';
import type { AppDetail, Definition, Values } from '../types';
import { useCards } from './Home';

/** Templates are ordinary definitions. Everything about an app also holds for them. */
export default function Templates() {
  const s = useCards();
  const { act, go, may } = useStudio();
  const { data, again } = useData<{ id: string; name: string; description: string; icon: string; category: string; definition: Definition; values: Values; own?: boolean; project?: string }[]>('templates');
  const [gone, setGone] = useState<{ id: string; name: string } | null>(null);
  const [find, setFind] = useState('');
  if (!data) return <Page title="Templates"><Loading /></Page>;
  const fits = data.filter((t) => `${t.name} ${t.description} ${t.category}`.toLowerCase().includes(find.toLowerCase()));
  return (
    <Page title="Templates" text="A quick start. For anything else, describe it to the assistant." tools={<Find main value={find} onFind={setFind} label="Search templates" />}>
      {fits.length === 0 && <Empty text="No template fits. Describe what you need to the assistant."><Button appearance="primary" onClick={() => go(`/chat?ask=${encodeURIComponent(find)}`)}>Ask the assistant</Button></Empty>}
      {[...new Set(fits.map((t) => t.category))].sort((a, b) => a.localeCompare(b)).map((group) => <Fragment key={group}><Heading>{group}</Heading>
        <Columns of="cards">{fits.filter((t) => t.category === group).map((t) => (
          <Card key={t.id} className={s.card}><div className={s.head}><Icon name={t.icon} /><Text className={s.name} weight="semibold">{t.name}</Text></div><Text size={200} style={{ flex: 1 }}>{t.description}</Text>
            {may('edit') && <div><Button size="small" aria-label={`Use ${t.name}`} onClick={() => void act(async () => { go(`/apps/${seg((await post<AppDetail>('apps', { definition: t.definition, values: t.values, note: 'From a template', project: t.project ?? '' })).id)}`); })}>Use</Button>{t.own && <Button size="small" appearance="subtle" aria-label={`Delete ${t.name}`} onClick={() => setGone(t)}>Delete</Button>}</div>}</Card>
        ))}</Columns></Fragment>)}
      <Ask open={!!gone} danger title={`Delete the template “${gone?.name}”?`} text="Apps that were made from it stay as they are." yes="Delete" onNo={() => setGone(null)} onYes={() => { const t = gone; setGone(null); if (t) void act(() => remove(`templates/${seg(t.id)}`), 'Deleted.').then(again); }} />
    </Page>
  );
}
