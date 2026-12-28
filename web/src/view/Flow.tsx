/** The steps as a picture, to look at or to connect. Loaded only for the technical view. */
import { useCallback, useState } from 'react';
import { Handle, Position, MarkerType, ReactFlow, Background, Controls, type Edge, type Node, type NodeProps, type OnNodesChange } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { makeStyles, mergeClasses, Text, tokens } from '@fluentui/react-components';
import { useDark } from '../dark';
import { Icon, StateMark } from '../parts';
import type { Run, RunStep } from '../types';

const useStyles = makeStyles({
  frame: { height: '460px', border: `1px solid ${tokens.colorNeutralStroke2}`, borderRadius: tokens.borderRadiusLarge, overflow: 'hidden' },
  // Where the steps are the page, the picture takes what the window has.
  tall: { height: 'max(420px, calc(100vh - 340px))', '@media (max-width: 1000px)': { height: '420px' } },
  node: { display: 'flex', gap: '10px', width: '250px', padding: '10px 12px', borderRadius: tokens.borderRadiusLarge, border: `1px solid ${tokens.colorNeutralStroke1}`, backgroundColor: tokens.colorNeutralBackground1, color: tokens.colorNeutralForeground1, boxShadow: tokens.shadow4 },
  text: { minWidth: 0, display: 'flex', flexDirection: 'column', overflowWrap: 'anywhere' },
  picked: { border: `1px solid ${tokens.colorBrandStroke1}`, boxShadow: `0 0 0 1px ${tokens.colorBrandStroke1}` },
});
export interface Drawn { id: string; title: string; capability: string; after: string[]; when: string; icon?: string; sub?: string }
export interface Changes { picked: string; pick: (id: string) => void; join: (from: string, to: string) => void; part: (from: string, to: string) => void }
type Data = { title: string; sub: string; icon: string; state?: RunStep; picked: boolean };
function StepNode({ data }: NodeProps<Node<Data>>) {
  const s = useStyles();
  return (
    <div className={mergeClasses(s.node, data.picked && s.picked)}>
      <Handle type="target" position={Position.Left} /><Icon name={data.icon} />
      <div className={s.text}><Text weight="semibold">{data.title}</Text><Text size={200}>{data.sub}</Text>{data.state && <StateMark group={data.state.group} text={data.state.state} />}</div>
      <Handle type="source" position={Position.Right} />
    </div>
  );
}
const TYPES = { step: StepNode };

/** A step that ran once for each row has one state here: the worst. */
const RANK = ['bad', 'busy', 'waiting', 'warning', 'good', 'neutral'];
const stateOf = (run: Run | null, id: string) =>
  run?.steps.filter((r) => r.id === id || new RegExp(`^${id}_\\d+$`).test(r.id)).sort((a, b) => RANK.indexOf(a.group) - RANK.indexOf(b.group))[0];

export default function FlowPicture({ steps, run, when, changes, tall }: { steps: Drawn[]; run: Run | null; when: string; changes?: Changes; tall?: boolean }) {
  const s = useStyles();
  const dark = useDark();
  // Each drawing makes new nodes. Without their sizes React Flow would hide them until they are measured again.
  const [sizes, setSizes] = useState<Record<string, { width: number; height: number }>>({});
  const measured: OnNodesChange<Node<Data>> = useCallback((changes) => {
    const news = changes.getByType('dimensions').flatMap((c) => (c.dimensions ? [[c.id, c.dimensions] as const] : []));
    if (news.length) setSizes((old) => ({ ...old, ...Object.fromEntries(news) }));
  }, []);
  const size = (id: string) => ({ initialWidth: 276, initialHeight: 64, measured: sizes[id] });
  const depth: Record<string, number> = {};
  const rows: Record<number, number> = {};
  const nodes: Node<Data>[] = [{ id: '$start', type: 'step', ...size('$start'), position: { x: 0, y: 0 }, data: { title: 'Start', sub: when, icon: 'bolt', picked: changes?.picked === '$start' } }];
  const edges: Edge[] = [];
  for (let round = 0; round <= steps.length; round++) {
    for (const step of steps) depth[step.id] = step.after.length ? 1 + Math.max(...step.after.map((p) => depth[p] ?? 1)) : 1;
  }
  for (const step of steps) {
    const x = depth[step.id] ?? 1;
    const y = rows[x] ?? 0;
    rows[x] = y + 1;
    nodes.push({ id: step.id, type: 'step', ...size(step.id), position: { x: x * 350, y: y * 120 }, data: { title: step.title || step.capability, sub: step.sub ?? step.capability, icon: step.icon ?? 'grid', state: stateOf(run, step.id), picked: changes?.picked === step.id } });
    for (const from of step.after.length ? step.after : ['$start']) edges.push({ id: `${from}-${step.id}`, source: from, target: step.id, deletable: from !== '$start', markerEnd: { type: MarkerType.ArrowClosed }, label: { failure: 'if it fails', always: 'always', found: 'if it found files', empty: 'if it found nothing' }[step.when] });
  }
  return (
    <div className={mergeClasses(s.frame, tall && s.tall)}>
      <ReactFlow nodes={nodes} edges={edges} nodeTypes={TYPES} onNodesChange={measured} fitView fitViewOptions={{ maxZoom: 1.1 }} className={dark ? 'dark' : ''} nodesDraggable={false} nodesConnectable={!!changes} deleteKeyCode={null}
        onNodeClick={(_, n) => changes?.pick(n.id)} onConnect={(c) => changes?.join(c.source, c.target)} onEdgeDoubleClick={(_, e) => { if (e.source !== '$start') changes?.part(e.source, e.target); }} aria-label="Steps of the automation">
        <Background /><Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
