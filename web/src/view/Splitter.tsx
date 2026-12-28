/** The line between two panels. It moves with the mouse and with the arrow keys. */
import { makeStyles, tokens } from '@fluentui/react-components';
import { useState } from 'react';

const useStyles = makeStyles({
  line: { position: 'absolute', top: 0, bottom: 0, width: '9px', zIndex: 3, cursor: 'col-resize', touchAction: 'none', border: 'none', padding: 0, background: 'none',
    '::after': { content: '""', position: 'absolute', top: 0, bottom: 0, left: '4px', width: '1px', backgroundColor: 'transparent' },
    ':hover::after': { backgroundColor: tokens.colorBrandStroke1, width: '2px' }, ':focus-visible': { outline: `2px solid ${tokens.colorStrokeFocus2}` } },
  right: { right: '-5px' }, left: { left: '-5px' },
});
/** The width while it moves, and the width that was kept. Only the end of a move is saved. */
export function useWidth(kept: number, keep: (width: number) => void, low: number, high: number) {
  // Stays after the move: the answer of the server comes later, and more keys may come before it.
  const [moving, setMoving] = useState<number | null>(null);
  const fit = (n: number) => Math.round(Math.min(high, Math.max(low, n)));
  // A step builds on the latest pending width, so fast key presses are not lost.
  return { width: moving ?? kept, low, high, move: (n: number) => setMoving(fit(n)), step: (by: number) => setMoving((now) => fit((now ?? kept) + by)), end: (n: number) => { setMoving(fit(n)); if (fit(n) !== kept) keep(fit(n)); } };
}
export function Splitter({ label, side, size }: { label: string; side: 'left' | 'right'; size: ReturnType<typeof useWidth> }) {
  const s = useStyles();
  const [from, setFrom] = useState<{ x: number; width: number } | null>(null);
  const sign = side === 'right' ? 1 : -1;
  const at = (x: number) => (from ? from.width + sign * (x - from.x) : size.width);
  return (
    <div role="separator" aria-orientation="vertical" aria-label={label} aria-valuenow={size.width} aria-valuemin={size.low} aria-valuemax={size.high} tabIndex={0} className={`${s.line} ${side === 'right' ? s.right : s.left}`}
      onPointerDown={(e) => { e.preventDefault(); e.currentTarget.setPointerCapture(e.pointerId); setFrom({ x: e.clientX, width: size.width }); }}
      onPointerMove={(e) => { if (from) size.move(at(e.clientX)); }}
      onPointerUp={(e) => { if (from) { size.end(at(e.clientX)); setFrom(null); } }}
      onKeyDown={(e) => {
        const by = { ArrowLeft: -20, ArrowRight: 20 }[e.key];
        if (by) { e.preventDefault(); size.step(sign * by); }
        if (e.key === 'Home' || e.key === 'End') { e.preventDefault(); size.move(e.key === 'Home' ? size.low : size.high); }
      }}
      onKeyUp={(e) => { if (/^(Arrow|Home|End)/.test(e.key)) size.end(size.width); }} />
  );
}
