import { Button, Card, Input, Text } from '@fluentui/react-components';
import { SearchRegular } from '@fluentui/react-icons';
import { Fragment, useState } from 'react';
import { post } from '../api';
import { Empty, Icon, Loading, Page } from '../parts';
import { useData, useStudio } from '../studio';
import type { AppDetail, Definition, Values } from '../types';
import { useCards } from './Home';

/** Templates are ordinary definitions. Everything about an app also holds for them. */
export default function Templates() {
  const s = useCards();
  const { act, go, may } = useStudio();
  const { data } = useData<{ id: string; name: string; description: string; icon: string; category: string; definition: Definition; values: Values }[]>('templates');
  const [find, setFind] = useState('');
  if (!data) return <Loading />;
  const fits = data.filter((t) => `${t.name} ${t.description} ${t.category}`.toLowerCase().includes(find.toLowerCase()));
  return (
    <Page title="Templates" text="A quick start. For anything else, describe it to the assistant." actions={<Input value={find} onChange={(_, d) => setFind(d.value)} contentBefore={<SearchRegular />} placeholder="Search templates" aria-label="Search templates" />}>
      {fits.length === 0 && <Empty text="No template fits. Describe what you need to the assistant."><Button appearance="primary" onClick={() => go(`/chat?ask=${encodeURIComponent(find)}`)}>Ask the assistant</Button></Empty>}
      {[...new Set(fits.map((t) => t.category))].sort((a, b) => a.localeCompare(b)).map((group) => <Fragment key={group}><Text as="h2" size={400} weight="semibold" style={{ margin: 0 }}>{group}</Text>
        <div className={s.grid}>{fits.filter((t) => t.category === group).map((t) => (
          <Card key={t.id} className={s.card}><div className={s.head}><Icon name={t.icon} /><Text className={s.name} weight="semibold">{t.name}</Text></div><Text size={200} style={{ flex: 1 }}>{t.description}</Text>
            {may('edit') && <div><Button size="small" aria-label={`Use ${t.name}`} onClick={() => void act(async () => { go(`/apps/${(await post<AppDetail>('apps', { definition: t.definition, values: t.values, note: 'From a template' })).id}`); })}>Use</Button></div>}</Card>
        ))}</div></Fragment>)}
    </Page>
  );
}
