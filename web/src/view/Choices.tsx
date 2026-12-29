/** Choosing by a picture: each card shows what the choice looks like, drawn with the real colours of the themes. */
import { makeStyles, mergeClasses, Text, type Theme, tokens } from '@fluentui/react-components';
import { CheckmarkCircleFilled, CircleRegular } from '@fluentui/react-icons';
import { type ReactNode, useId } from 'react';
import { ACCENTS, themeFor } from '../theme';

const useStyles = makeStyles({
  all: { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 148px), 1fr))', gap: '12px', border: 'none', padding: 0, margin: 0, minWidth: 0 },
  small: { gridTemplateColumns: 'repeat(auto-fill, minmax(104px, 1fr))' },
  card: { position: 'relative', display: 'flex', flexDirection: 'column', borderRadius: tokens.borderRadiusLarge, border: `1px solid ${tokens.colorNeutralStroke1}`, backgroundColor: tokens.colorNeutralBackground1, overflow: 'hidden', cursor: 'pointer', ':hover': { backgroundColor: tokens.colorNeutralBackground1Hover }, ':focus-within': { outline: `2px solid ${tokens.colorStrokeFocus2}`, outlineOffset: '2px' } },
  on: { border: `1px solid ${tokens.colorCompoundBrandStroke}`, boxShadow: `inset 0 0 0 1px ${tokens.colorCompoundBrandStroke}` },
  off: { cursor: 'not-allowed', opacity: 0.6 },
  // The radio button itself stays there for the keyboard and for screen readers.
  radio: { position: 'absolute', inset: 0, width: '100%', height: '100%', margin: 0, opacity: 0, zIndex: 1, cursor: 'inherit' },
  picture: { height: '92px', margin: '8px 8px 0', borderRadius: tokens.borderRadiusMedium, overflow: 'hidden', position: 'relative' },
  low: { height: '44px', display: 'grid', placeItems: 'center' },
  name: { display: 'flex', alignItems: 'center', gap: '8px', padding: '8px 10px 10px', '& svg': { flexShrink: 0, fontSize: tokens.fontSizeBase500 } },
  mark: { color: tokens.colorCompoundBrandForeground1 },
});
/** A small window in a theme. `rows` is their number, so that more of them look tighter. */
function Small({ theme, rows = 3, rail = 'names' }: { theme: Partial<Theme>; rows?: number; rail?: 'names' | 'symbols' }) {
  const wide = rail === 'names' ? 26 : 14;
  const line = `1px solid ${theme.colorNeutralStroke1 ?? ''}`;
  const bar = (width: string | number, height: number, color?: string) => <span style={{ display: 'block', width, height, borderRadius: 2, backgroundColor: color, flexShrink: 0 }} />;
  return (
    <span style={{ position: 'absolute', inset: 0, display: 'grid', gridTemplateColumns: `${wide}px 1fr`, gridTemplateRows: '12px 1fr', backgroundColor: theme.colorNeutralBackground4, border: line, borderRadius: 'inherit', boxSizing: 'border-box' }}>
      <span style={{ gridColumn: '1 / -1', display: 'grid', placeItems: 'center' }}>{bar('40%', 5, theme.colorNeutralStroke1)}</span>
      <span style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 5, paddingTop: 5 }}>{[0, 1, 2].map((n) => <span key={n} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 2 }}>{bar(8, 8, n ? theme.colorNeutralForeground3 : theme.colorBrandBackground)}{rail === 'names' && bar(16, 2, theme.colorNeutralForeground3)}</span>)}</span>
      <span style={{ backgroundColor: theme.colorNeutralBackground2, borderTopLeftRadius: 6, padding: '7px 8px', display: 'flex', flexDirection: 'column', gap: rows > 3 ? 3 : 6, overflow: 'hidden' }}>
        <span style={{ display: 'flex', justifyContent: 'space-between' }}>{bar('45%', 6, theme.colorNeutralForeground1)}{bar(18, 6, theme.colorBrandBackground)}</span>
        {Array.from({ length: rows }, (_, n) => <span key={n} style={{ display: 'flex', alignItems: 'center', height: rows > 3 ? 9 : 14, padding: '0 5px', borderRadius: 3, backgroundColor: theme.colorNeutralBackground1, border: line, boxSizing: 'border-box', flexShrink: 0 }}>{bar(`${70 - n * 9}%`, 3, theme.colorNeutralForeground3)}</span>)}
      </span>
    </span>
  );
}
export interface Look { dark: boolean; theme: string; accent: string }
/** The pictures of the settings that change how the application looks. */
export function pictureOf(key: string, value: string, now: Look): ReactNode {
  const own = themeFor(now.theme, now.dark, now.accent).theme;
  if (key === 'appearance.theme') {
    if (value !== 'system') return <Small theme={themeFor(value, false, now.accent).theme} />;
    return <><Small theme={themeFor('light', false, now.accent).theme} /><span style={{ position: 'absolute', inset: 0, clipPath: 'polygon(58% 0, 100% 0, 100% 100%, 42% 100%)' }}><Small theme={themeFor('dark', true, now.accent).theme} /></span></>;
  }
  if (key === 'appearance.density') return <Small theme={own} rows={value === 'compact' ? 5 : 3} />;
  if (key === 'navigation.labels') return <Small theme={own} rail={value === 'true' ? 'names' : 'symbols'} />;
  return <span style={{ width: 28, height: 28, borderRadius: '50%', backgroundColor: ACCENTS[value]?.[80] }} />;
}
export const PICTURED = new Set(['appearance.theme', 'appearance.density', 'navigation.labels', 'appearance.accent']);

export function Choices({ label, options, value, disabled, small, picture, onChange }: { label: string; options: [string, string][]; value: string; disabled?: boolean; small?: boolean; picture: (value: string) => ReactNode; onChange: (value: string) => void }) {
  const s = useStyles();
  const name = useId();
  return (
    <div role="radiogroup" aria-label={label} className={mergeClasses(s.all, small && s.small)}>
      {options.map(([v, text]) => (
        <label key={v} className={mergeClasses(s.card, v === value && s.on, disabled && s.off)}>
          <input type="radio" className={s.radio} name={name} value={v} checked={v === value} disabled={disabled} onChange={() => onChange(v)} />
          <span aria-hidden className={mergeClasses(s.picture, small && s.low)}>{picture(v)}</span>
          <span className={s.name}>{v === value ? <CheckmarkCircleFilled className={s.mark} /> : <CircleRegular />}<Text size={small ? 200 : 300} weight={v === value ? 'semibold' : 'regular'}>{text}</Text></span>
        </label>
      ))}
    </div>
  );
}
