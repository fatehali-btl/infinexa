/** Lines or bars over the last runs, with a pointer that reads all lines at once and the same numbers as a table. */
import { Button, makeStyles, Text, tokens } from '@fluentui/react-components';
import { useCallback, useState } from 'react';
import { ago, Soft } from '../parts';
import { SERIES } from '../theme';
import { useDark } from '../dark';

export interface Series { name: string; points: { at: number; value: number }[] }
const H = 220, L = 52, R = 14, T = 12, B = 26;
const useStyles = makeStyles({
  frame: { position: 'relative' },
  legend: { display: 'flex', flexWrap: 'wrap', gap: '4px 16px', fontSize: tokens.fontSizeBase200, color: tokens.colorNeutralForeground2 },
  key: { display: 'inline-block', width: '12px', height: '3px', borderRadius: '2px', marginRight: '6px', verticalAlign: 'middle' },
  tip: { position: 'absolute', top: '8px', pointerEvents: 'none', padding: '8px 10px', borderRadius: tokens.borderRadiusMedium, backgroundColor: tokens.colorNeutralBackground1, boxShadow: tokens.shadow8, fontSize: tokens.fontSizeBase200, zIndex: 1 },
  table: { width: '100%', fontSize: tokens.fontSizeBase200, borderCollapse: 'collapse', '& td,& th': { textAlign: 'left', padding: '4px 8px', borderBottom: `1px solid ${tokens.colorNeutralStroke2}` } },
});

/** A round step for the lines behind the chart. */
export function steps(most: number): number[] {
  const raw = Math.max(most, 1e-9) / 4;
  const size = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((n) => n * size).find((n) => n >= raw) ?? raw;
  return [0, 1, 2, 3, 4].map((n) => Number((n * step).toPrecision(6)));
}

export function Chart({ series, kind, unit, label }: { series: Series[]; kind: 'line' | 'bar'; unit: string; label: string }) {
  const s = useStyles();
  const dark = useDark();
  const [at, setAt] = useState<number | null>(null);
  const [table, setTable] = useState(false);
  // Drawn in the real width, so that text keeps its size and is not stretched with the card.
  const [W, setW] = useState(720);
  const frame = useCallback((box: HTMLDivElement | null) => {
    if (!box) return;
    const watch = new ResizeObserver(() => setW(Math.max(240, box.clientWidth)));
    watch.observe(box);
    return () => watch.disconnect();
  }, []);
  const times = [...new Set(series.flatMap((x) => x.points.map((p) => p.at)))].sort((a, b) => a - b);
  if (times.length === 0) return <Soft>There is nothing to show yet. The chart fills with each run.</Soft>;
  const shown = series.slice(0, 8);
  const colours = dark ? SERIES.dark : SERIES.light;
  const lines = steps(Math.max(...shown.flatMap((x) => x.points.map((p) => p.value))));
  const top = lines[lines.length - 1] ?? 1;
  const slot = (W - L - R) / times.length;
  const x = (t: number) => (times.length === 1 ? L + (W - L - R) / 2 : kind === 'bar' ? L + slot * (times.indexOf(t) + 0.5) : L + ((W - L - R) * times.indexOf(t)) / (times.length - 1));
  const y = (v: number) => T + (H - T - B) * (1 - v / top);
  const bar = Math.max(2, Math.min(24, (slot * 0.8) / shown.length - 2));
  const word = (v: number) => `${v.toLocaleString()} ${unit}`.trim();
  const valueAt = (one: Series, t: number) => one.points.find((p) => p.at === t)?.value;
  const chosen = at !== null ? times[at] : undefined;
  return (
    <div>
      {shown.length > 1 && <div className={s.legend}>{shown.map((one, n) => <span key={one.name}><span className={s.key} style={{ background: colours[n] }} />{one.name}</span>)}</div>}
      <div className={s.frame} ref={frame}>
        <svg viewBox={`0 0 ${W} ${H}`} width="100%" height={H} role="img" aria-label={`${label}, ${times.length} runs. The table has the numbers.`} tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); setAt((n) => Math.max(0, Math.min(times.length - 1, (n ?? times.length) + (e.key === 'ArrowLeft' ? -1 : 1)))); }
          }}
          onPointerLeave={() => setAt(null)}
          onPointerMove={(e) => {
            const box = e.currentTarget.getBoundingClientRect();
            const px = ((e.clientX - box.left) / box.width) * W;
            setAt(times.reduce((best, t, n) => (Math.abs(x(t) - px) < Math.abs(x(times[best] ?? 0) - px) ? n : best), 0));
          }}>
          {lines.map((v) => (
            <g key={v}>
              <line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke={v === 0 ? tokens.colorNeutralStroke1 : tokens.colorNeutralStroke3} />
              <text x={L - 8} y={y(v) + 4} textAnchor="end" fontSize={11} fill={tokens.colorNeutralForeground3}>{v.toLocaleString()}</text>
            </g>
          ))}
          <text x={times.length > 1 ? L : x(times[0] ?? 0)} y={H - 6} textAnchor={times.length > 1 ? 'start' : 'middle'} fontSize={11} fill={tokens.colorNeutralForeground3}>{ago(times[0] ?? 0)}</text>
          {times.length > 1 && <text x={W - R} y={H - 6} textAnchor="end" fontSize={11} fill={tokens.colorNeutralForeground3}>{ago(times[times.length - 1] ?? 0)}</text>}
          {chosen !== undefined && <line x1={x(chosen)} x2={x(chosen)} y1={T} y2={H - B} stroke={tokens.colorNeutralStroke1} />}
          {shown.map((one, n) => kind === 'line' ? (
            <g key={one.name}>
              <polyline fill="none" stroke={colours[n]} strokeWidth={2} strokeLinejoin="round" points={one.points.map((p) => `${x(p.at)},${y(p.value)}`).join(' ')} />
              {one.points.map((p) => (one.points.length === 1 || p.at === chosen) && <circle key={p.at} cx={x(p.at)} cy={y(p.value)} r={4} fill={colours[n]} stroke={tokens.colorNeutralBackground1} strokeWidth={2} />)}
            </g>
          ) : (
            <g key={one.name}>
              {one.points.map((p) => <rect key={p.at} x={x(p.at) + (n - shown.length / 2) * (bar + 2)} y={y(p.value)} width={bar} height={Math.max(1, y(0) - y(p.value))} rx={Math.min(4, bar / 3)} fill={colours[n]} />)}
            </g>
          ))}
        </svg>
        {chosen !== undefined && (
          <div className={s.tip} style={x(chosen) > W / 2 ? { left: 60 } : { right: 14 }}>
            <Text size={200} weight="semibold" block>{ago(chosen)}</Text>
            {shown.map((one, n) => { const v = valueAt(one, chosen); return v === undefined ? null : <div key={one.name}><span className={s.key} style={{ background: colours[n] }} />{one.name}: {word(v)}</div>; })}
          </div>
        )}
      </div>
      {series.length > shown.length && <Soft>{series.length - shown.length} more are only in the table.</Soft>}
      <Button size="small" appearance="subtle" onClick={() => setTable(!table)} aria-expanded={table}>{table ? 'Hide table' : 'Show as table'}</Button>
      {table && (
        <div style={{ overflowX: 'auto', maxHeight: 260 }}>
          <table className={s.table}>
            <thead><tr><th>Run</th>{series.map((one) => <th key={one.name}>{one.name}</th>)}</tr></thead>
            <tbody>{[...times].reverse().map((t) => <tr key={t}><td>{ago(t)}</td>{series.map((one) => { const v = valueAt(one, t); return <td key={one.name}>{v === undefined ? '–' : word(v)}</td>; })}</tr>)}</tbody>
          </table>
        </div>
      )}
    </div>
  );
}
