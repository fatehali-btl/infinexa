/** One place to find anything and to start any command. */
import { Dialog, DialogBody, DialogSurface, Input, makeStyles, mergeClasses, Text, tokens } from '@fluentui/react-components';
import { SearchRegular } from '@fluentui/react-icons';
import { useContext, useEffect, useState } from 'react';
import { get } from '../api';
import { COMMANDS, Running, shortcutOf, shown } from '../commands';
import { Soft } from '../parts';
import { useStudio } from '../studio';

interface Hit { kind: string; title: string; text: string; to: string }
const useStyles = makeStyles({
  list: { maxHeight: '55vh', overflowY: 'auto', display: 'flex', flexDirection: 'column', gridColumn: '1 / -1', padding: 0, margin: 0 },
  row: { display: 'flex', gap: '10px', alignItems: 'baseline', padding: '8px 10px', borderRadius: tokens.borderRadiusMedium, cursor: 'pointer' },
  on: { backgroundColor: tokens.colorNeutralBackground1Selected },
  kind: { width: '84px', flexShrink: 0, color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase200 },
  text: { flex: 1, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' },
});
/** only: commands alone, without what the server finds. */
export function Palette({ onClose, only }: { onClose: () => void; only?: boolean }) {
  const s = useStyles();
  const { go, me } = useStudio();
  const running = useContext(Running);
  const [text, setText] = useState('');
  const [hits, setHits] = useState<Hit[]>([]);
  const [at, setAt] = useState(0);
  useEffect(() => {
    if (!text.trim() || only) return;
    let current = true;
    const timer = setTimeout(() => { get<Hit[]>(`search?q=${encodeURIComponent(text)}`).then((found) => { if (current) setHits(found); }, () => undefined); }, 120);
    return () => { current = false; clearTimeout(timer); };
  }, [text, only]);
  const words = text.toLowerCase().split(/\s+/).filter(Boolean);
  const commands = COMMANDS.filter((c) => c.id !== 'palette' && c.id !== 'commands' && (c.to || running.has(c.id)) && words.every((w) => `${c.title} ${c.words ?? ''}`.toLowerCase().includes(w)));
  const rows = [
    ...(text.trim() && !only ? hits.map((h) => ({ ...h, keys: '', run: () => go(h.to) })) : []),
    ...commands.map((c) => ({ kind: 'Command', title: c.title, text: '', keys: shown(shortcutOf(c, me.shortcuts)), run: () => { const work = running.get(c.id); if (work) work(); else if (c.to) go(c.to); } })),
    ...(text.trim() && !only ? [{ kind: 'Assistant', title: `Ask: ${text}`, text: '', keys: '', run: () => go(`/chat?ask=${encodeURIComponent(text)}`) }] : []),
  ];
  const chosen = Math.min(at, rows.length - 1);
  const pick = (n: number) => { onClose(); setTimeout(() => rows[n]?.run(), 0); };
  return (
    <Dialog open onOpenChange={(_, d) => { if (!d.open) onClose(); }}>
      <DialogSurface aria-label="Search and commands" style={{ marginTop: '8vh', padding: 14 }}>
        <DialogBody>
          <Input style={{ gridColumn: '1 / -1' }} size="large" autoFocus value={text} contentBefore={<SearchRegular />} placeholder={only ? 'Run a command' : 'Search apps, chats, runs, settings and commands'} aria-label="Search" role="combobox" aria-expanded aria-controls="found" aria-activedescendant={`found-${chosen}`}
            onChange={(_, d) => { setText(d.value); setAt(0); }}
            onKeyDown={(e) => {
              if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); setAt((chosen + (e.key === 'ArrowDown' ? 1 : rows.length - 1)) % rows.length); }
              const jump = { PageDown: 8, PageUp: -8 }[e.key];
              if (jump) { e.preventDefault(); setAt(Math.max(0, Math.min(rows.length - 1, chosen + jump))); }
              if (e.key === 'Enter') { e.preventDefault(); pick(chosen); }
            }} />
          <div id="found" className={s.list} role="listbox" aria-label="Results">
            {rows.map((r, n) => (
              <div key={r.kind + r.title + n} id={`found-${n}`} role="option" aria-selected={n === chosen} className={mergeClasses(s.row, n === chosen && s.on)} onPointerMove={() => setAt(n)} onClick={() => pick(n)}
                ref={(el) => { if (n === chosen) el?.scrollIntoView({ block: 'nearest' }); }}>
                <span className={s.kind}>{r.kind}</span><span className={s.text}><Text>{r.title}</Text> <Soft>{r.text}</Soft></span>{r.keys && <Soft>{r.keys}</Soft>}
              </div>
            ))}
          </div>
        </DialogBody>
      </DialogSurface>
    </Dialog>
  );
}
