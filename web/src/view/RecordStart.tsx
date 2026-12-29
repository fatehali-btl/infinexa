/** What has to happen to a record so that an app starts, and which records count. */
import { Button, Combobox, Field, Input, Option, Select } from '@fluentui/react-components';
import { AddRegular, DeleteRegular } from '@fluentui/react-icons';
import { useState } from 'react';
import { Soft } from '../parts';
import { useData } from '../studio';
import type { RecordChoice, RecordStart } from '../types';
import { conditionOf, type Rule, rulesOf } from './conditions';

const HOW: [string, string][] = [['==', 'is'], ['!=', 'is not'], ['<', 'is below'], ['<=', 'is at most'], ['>', 'is above'], ['>=', 'is at least']];
/** The arrow of a field that can be typed into, large enough to be hit. What was typed and is no option is told as a choice of nothing, which is none. */
export const ARROW = { style: { width: 24, height: 24, display: 'grid', placeItems: 'center' } };
const ORDERED = ['number', 'date'];

const quoted = (text: string) => JSON.stringify(text);
const plain = (text: string) => { try { return text.startsWith('"') ? String(JSON.parse(text)) : text; } catch { return text; } };

export function RecordStartChoice({ value, label, onChange, disabled }: { value: RecordChoice | ''; label: string; onChange: (v: RecordChoice | '') => void; disabled?: boolean }) {
  const { data } = useData<RecordStart[]>('record-starts');
  const now: RecordChoice = value === '' ? { app: '', entity: '' } : value;
  const event = now.event ?? 'added';
  const all = data ?? [];
  const source = all.find((r) => r.app === now.app && r.entity === now.entity);
  const events: [string, string][] = !source ? [] : [
    ['added', 'It is added'], ['changed', 'It is changed'], ...source.states.map((x): [string, string] => [`state/${x.name}`, `It reaches “${x.label}”`]),
    ...source.balances.map((x): [string, string] => [`low/${x.name}`, `“${x.label}” gets low for it`]),
    ['field', 'One of its fields changes'], ['condition', 'It begins to meet a condition'], ['deleted', 'It is deleted'],
  ];
  const picked = event === 'state' ? `state/${now.state ?? ''}` : event === 'low' ? `low/${now.field ?? ''}` : event;
  const pick = (kind: string) => {
    const [what = 'added', name = ''] = kind.split('/');
    onChange({ app: now.app, entity: now.entity, event: what, ...(what === 'state' ? { state: name } : {}), ...(what === 'low' ? { field: name } : what === 'field' ? { field: source?.fields[0]?.name ?? '' } : {}), ...(now.condition ? { condition: now.condition } : {}) });
  };
  return (
    <div style={{ display: 'grid', gap: 10 }}>
      <Select value={now.app ? `${now.app}/${now.entity}` : ''} aria-label={label} disabled={disabled} onChange={(_, d) => { const [app = '', entity = ''] = d.value.split('/'); onChange(app ? { app, entity } : ''); }}>
        <option value="">Choose the records</option>
        {now.app && data && !source && <option value={`${now.app}/${now.entity}`}>Records that are no longer there</option>}
        {[...new Map(all.map((r) => [r.app, r.name]))].map(([id, name]) => <optgroup key={id} label={name}>{all.filter((r) => r.app === id).map((r) => <option key={r.entity} value={`${r.app}/${r.entity}`}>{r.label}</option>)}</optgroup>)}
      </Select>
      {data?.length === 0 && <Soft>No app here keeps records yet.</Soft>}
      {source && (
        <>
          <Field label="When">
            <Select value={picked} disabled={disabled} onChange={(_, d) => pick(d.value)}>
              {!events.some(([v]) => v === picked) && <option value={picked}>Something that is no longer there</option>}
              {events.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </Select>
          </Field>
          {event === 'field' && <Field label="Field"><Select value={now.field ?? ''} disabled={disabled} onChange={(_, d) => onChange({ ...now, field: d.value })}>{source.fields.map((f) => <option key={f.name} value={f.name}>{f.label}</option>)}</Select></Field>}
          <Condition key={`${now.app}/${now.entity}`} source={source} text={now.condition ?? ''} label={event === 'condition' ? 'The condition' : 'Only if'} onChange={(condition) => onChange({ ...now, condition })} disabled={disabled} />
        </>
      )}
    </div>
  );
}

/** Rules that all have to be met. What does not fit into them is a formula. */
function Condition({ source, text, label, onChange, disabled }: { source: RecordStart; text: string; label: string; onChange: (text: string) => void; disabled?: boolean }) {
  // Rules that are not complete yet stay here. Only complete ones are part of the app.
  const [rules, setRules] = useState<Rule[] | null>(() => rulesOf(text));
  const shown = rules && conditionOf(rules) === text ? rules : rulesOf(text);
  const set = (next: Rule[]) => { setRules(next); onChange(conditionOf(next)); };
  const fields = [...(source.states.length ? [{ name: 'status', label: 'Status', kind: 'status', options: [] as string[] }] : []), ...source.fields.filter((f) => !['link', 'person'].includes(f.kind))];
  if (!shown) return <Field label={`${label} (formula)`} hint="Uses the names of the fields. Empty it to choose again."><Input value={text} disabled={disabled} onChange={(_, d) => onChange(d.value)} /></Field>;
  return (
    <div role="group" aria-label={label} style={{ display: 'grid', gap: 8 }}>
      {shown.length > 0 && <Soft>{label}</Soft>}
      {shown.map((r, n) => {
        const field = fields.find((f) => f.name === r.field);
        const change = (more: Partial<Rule>) => set(shown.map((x, i) => (i === n ? { ...x, ...more } : x)));
        const ordered = ORDERED.includes(field?.kind ?? '');
        return (
          <div key={n} style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1fr) auto', gap: 6 }}>
            <Select aria-label={`Field of condition ${n + 1}`} style={{ gridColumn: '1 / 3' }} value={r.field} disabled={disabled} onChange={(_, d) => change({ field: d.value, how: '==', to: '' })}>
              <option value="">Choose a field</option>{fields.map((f) => <option key={f.name} value={f.name}>{f.label}</option>)}
            </Select>
            <Button appearance="subtle" icon={<DeleteRegular />} aria-label={`Remove condition ${n + 1}`} disabled={disabled} onClick={() => set(shown.filter((_, i) => i !== n))} />
            <Select aria-label={`Comparison of condition ${n + 1}`} value={r.how} disabled={disabled} onChange={(_, d) => change({ how: d.value })}>
              {HOW.filter(([h]) => ordered || h === '==' || h === '!=').map(([h, l]) => <option key={h} value={h}>{l}</option>)}
            </Select>
            <div style={{ gridColumn: '2 / 4', minWidth: 0 }}><Than source={source} field={field} label={`Value of condition ${n + 1}`} to={r.to} onChange={(to) => change({ to })} disabled={disabled} /></div>
          </div>
        );
      })}
      <div><Button size="small" icon={<AddRegular />} disabled={disabled} onClick={() => set([...shown, { field: '', how: '==', to: '' }])}>{shown.length ? 'And' : label === 'Only if' ? 'Only for some records' : 'Add a condition'}</Button></div>
    </div>
  );
}

function Than({ source, field, label, to, onChange, disabled }: { source: RecordStart; field: { name: string; kind: string; options: string[] } | undefined; label: string; to: string; onChange: (to: string) => void; disabled?: boolean }) {
  const [typed, setTyped] = useState<string | null>(null);
  const style = { width: '100%', minWidth: 0 };
  const kind = field?.kind ?? 'text';
  const fixed: [string, string][] | null = kind === 'status' ? source.states.map((x) => [quoted(x.name), x.label]) : kind === 'choice' ? (field?.options ?? []).map((o) => [quoted(o), o]) : kind === 'flag' ? [['True', 'Yes'], ['False', 'No']] : null;
  if (fixed) return <Select style={style} aria-label={label} value={to} disabled={disabled || !field} onChange={(_, d) => onChange(d.value)}><option value="">Choose</option>{fixed.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select>;
  if (kind === 'number') {
    const others = source.fields.filter((f) => f.kind === 'number' && f.name !== field?.name);
    const write = (text: string) => { setTyped(text); if (/^-?\d+(\.\d+)?$/.test(text.trim())) onChange(text.trim()); else if (!text.trim()) onChange(''); };
    return (
      <Combobox freeform expandIcon={ARROW} style={style} input={{ style }} aria-label={label} disabled={disabled} placeholder="Number or field" value={typed ?? others.find((f) => f.name === to)?.label ?? to} selectedOptions={[to]}
        onChange={(e) => write(e.target.value)} onOptionSelect={(_, d) => { if (d.optionValue !== undefined) { setTyped(null); onChange(d.optionValue); } }}>
        {others.map((f) => <Option key={f.name} value={f.name}>{f.label}</Option>)}
      </Combobox>
    );
  }
  return <Input style={style} input={{ style }} type={kind === 'date' ? 'date' : 'text'} aria-label={label} value={plain(to)} disabled={disabled || !field} onChange={(_, d) => onChange(d.value ? quoted(d.value) : '')} />;
}
