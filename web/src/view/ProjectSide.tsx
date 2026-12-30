/** The places of one project. They stand beside its pages and beside its apps, so that a person stays inside the project. */
import { Button, Select } from '@fluentui/react-components';
import { seg } from '../api';
import {
  AppsRegular, ArrowLeftRegular, BookRegular, BrainCircuitRegular, CalendarClockRegular, ChatRegular, FolderRegular, HistoryRegular, HomeRegular, PeopleRegular, SettingsRegular,
} from '@fluentui/react-icons';
import type { ComponentType } from 'react';
import { Sidebar, SideItem } from '../layout';
import { useData, useStudio } from '../studio';
import type { ProjectCard } from '../types';

export const PLACES: [string, string, ComponentType][] = [
  ['overview', 'Overview', HomeRegular], ['chats', 'Chats', ChatRegular], ['apps', 'Apps', AppsRegular], ['automations', 'Automations', CalendarClockRegular], ['resources', 'Resources', FolderRegular],
  ['knowledge', 'Knowledge', BookRegular], ['memory', 'Memory', BrainCircuitRegular], ['people', 'People', PeopleRegular], ['history', 'History', HistoryRegular], ['settings', 'Project settings', SettingsRegular],
];
export const placeOf = (id: string, tab: string) => `/projects/${seg(id)}${tab === 'overview' ? '' : `?tab=${tab}`}`;

export function ProjectSide({ id, tab }: { id: string; tab: string }) {
  const { go } = useStudio();
  const { data } = useData<ProjectCard[]>('projects');
  return (
    <Sidebar title="Project" label="Pages of the project" actions={<Button size="small" appearance="subtle" icon={<ArrowLeftRegular />} onClick={() => go('/projects')}>All projects</Button>}
      tools={<Select aria-label="Project" value={id} onChange={(_, d) => go(placeOf(d.value, tab))}>{data?.filter((p) => !p.archived || p.id === id).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select>}>
      {PLACES.map(([m, name, icon]) => <SideItem key={m} icon={icon} text={name} on={m === tab} onClick={() => go(placeOf(id, m))} />)}
    </Sidebar>
  );
}
