/** Every shared part and every block of generated interfaces with sample data. For developers and for tests of appearance. */
import { TableCell, TableRow } from '@fluentui/react-components';
import { AppsRegular, ChatRegular, ColorRegular } from '@fluentui/react-icons';
import { useState } from 'react';
import { AppState, Empty, Icon, StateMark, Views } from '../parts';
import { Columns, Grid, Page, Section, Sidebar, SideItem } from '../layout';
import type { Block, Column, Definition, Group, Input, Json, Run, Values } from '../types';
import { AppView } from '../view/AppView';
import { Chart } from '../view/Chart';
import { Choices, pictureOf } from '../view/Choices';
import { Code } from '../view/Safe';
import { useDark } from '../dark';
import { Splitter, useWidth } from '../view/Splitter';

const column = (name: string, label: string, kind: Column['kind'], more: Partial<Column> = {}): Column => ({ name, label, kind, help: '', default: '', required: false, options: [], low: 0, high: 100, advanced: false, ...more });
const input = (c: Column, columns: Column[] = []): Input => ({ ...c, columns });
const inputs = [
  input(column('words', 'Text', 'text', { required: true })), input(column('long', 'Long text', 'long_text')), input(column('folder', 'Folder', 'folder')), input(column('many', 'Number', 'number', { default: 5 })),
  input(column('yes', 'Yes or no', 'flag', { default: true })), input(column('choice', 'Choice', 'choice', { options: ['One', 'Two'], default: 'One' })), input(column('rows', 'Table', 'table'), [column('name', 'Name', 'text'), column('url', 'Address', 'url')]), input(column('time', 'Schedule', 'schedule')),
];
const block = (b: object): Block => ({ title: '', show_if: null, ...b }) as Block;
const definition: Definition = {
  format: 'infinexa-app/1', name: 'Sample', description: '', icon: 'bolt', inputs, trigger: { kind: 'manual', schedule: '', folder: '', pattern: '' }, steps: [], on_failure: 'stop', parallel: 1, extensions: {},
  view: [{ title: 'Form', blocks: [block({ component: 'form', title: 'Settings', inputs: inputs.map((i) => i.name) })] }, { title: 'Result', blocks: [block({ component: 'summary' }), block({ component: 'text', title: 'Text', text: 'A text of the app.' }), block({ component: 'results', title: 'Results', order: 'failed_first', filter: true, values: ['ms'] }), block({ component: 'files', title: 'Files' }), block({ component: 'history', title: 'History', only: 'all' })] }],
};
const states: [string, Group][] = [['Completed', 'good'], ['Failed', 'bad'], ['Running', 'busy'], ['Waiting', 'waiting'], ['Conflict', 'warning'], ['Skipped', 'neutral']];
const NOW = 1_780_000_000;
const run: Run = { id: 'r', workflow: 'w', name: 'Sample', state: 'Needs attention', group: 'bad', reason: 'Started by you', started: NOW, finished: NOW + 12, seconds: 12, seen: true, app: '', explanation: '', retry: false, changed: false, repeats: [],
  steps: states.map(([state, group], n) => ({ id: `s${n}`, title: `Step ${n + 1}`, capability: 'web.check', state, group, detail: 'What happened in this step.', files: n ? [] : ['C:\\data\\report.html'], data: { ms: 120 * (n + 1) }, started: NOW + n, finished: NOW + n + 1 })) };
const series = ['One', 'Two', 'Three'].map((name, n) => ({ name, points: [0, 1, 2, 3, 4, 5].map((t) => ({ at: NOW + t * 3600, value: 100 + 40 * n + 25 * ((t * (n + 2)) % 4) })) }));
export default function Showcase() {
  const [values, setValues] = useState<Values>({ words: '', long: '', folder: '', many: 5, yes: true, choice: 'One', rows: [{ on: true, name: 'Site', url: 'https://site.example' }], time: { on: true, cron: '0 9 * * 1-5', zone: '', missed: 'run_once' } as Json });
  const [tab, setTab] = useState('');
  const dark = useDark();
  const [look, setLook] = useState('light');
  const [item, setItem] = useState('First');
  const [technical, setTechnical] = useState(false);
  const [down, setDown] = useState(false);
  const size = useWidth(280, () => undefined, 180, 480);
  return (
    <Page title="Components" text="Every shared part with sample data.">
      <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap' }}>{states.map(([t, g]) => <StateMark key={t} group={g} text={t} />)}</div>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>{['on', 'ready', 'off', 'review', 'incomplete', 'rejected', 'blocked', 'problem', 'archived'].map((x) => <AppState key={x} state={x} />)}</div>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>{['bolt', 'branch', 'globe', 'grid', 'computer', 'copy', 'send', 'shield'].map((x) => <Icon key={x} name={x} />)}</div>
      <AppView definition={definition} values={values} onValues={setValues} app="" run={run} runs={[run]} gaps={[{ input: 'words', label: 'Text', row: null, column: '' }]} onOpenRun={() => undefined} tab={tab} onTab={setTab} />
      <Chart series={series} kind="line" unit="ms" label="Response time" /><Chart series={series.slice(0, 1)} kind="bar" unit="s" label="Duration" />
      <Code language="powershell" text={'# Only shown, never run here\nforeach ($file in Get-ChildItem "C:\\Reports" -Filter *.csv) { Write-Output "$($file.Name) $($file.Length)" }'} />
      <div style={{ position: 'relative', width: size.width, maxWidth: '100%', padding: 12, boxSizing: 'border-box' }}>A panel that can be made wider.<Splitter label="Width of the sample" side="right" size={size} /></div>
      <Columns>
        <Section title="Choosing by a picture" icon={ColorRegular} text="For a few choices that change how something looks.">
          <Choices label="Sample theme" options={[['light', 'Light'], ['dark', 'Dark'], ['contrast', 'High contrast']]} value={look} onChange={setLook} picture={(v) => pictureOf('appearance.theme', v, { dark, theme: look, accent: 'violet' })} /></Section>
        <Section title="Sidebar" icon={AppsRegular}><Sidebar title="Sample" label="Sample" width="100%">{['First', 'Second'].map((t) => <SideItem key={t} icon={ChatRegular} text={t} on={t === item} onClick={() => setItem(t)} />)}</Sidebar></Section>
      </Columns>
      <div><Views technical={technical} onChange={setTechnical} /></div>
      <Grid label="Sample table" head={[{ label: 'Name', sorted: down ? 'descending' : 'ascending', onSort: () => setDown(!down) }, 'State']}>{(down ? ['Second', 'First'] : ['First', 'Second']).map((x) => <TableRow key={x}><TableCell>{x}</TableCell><TableCell><StateMark group="good" text="Completed" /></TableCell></TableRow>)}</Grid>
      <Empty text="Nothing here yet." />
    </Page>
  );
}
