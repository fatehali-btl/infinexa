import { useEffect, useState } from 'react';

/** The widths at which a layout changes. The numbers in the styles are the same ones, see docs/engineering/10-design-system.md. */
export const PHONE = '(max-width: 760px)';
export function useMedia(query: string) {
  const [on, setOn] = useState(() => window.matchMedia(query).matches);
  useEffect(() => { const m = window.matchMedia(query); const change = () => setOn(m.matches); m.addEventListener('change', change); return () => m.removeEventListener('change', change); }, [query]);
  return on;
}
/** Up to here a page has little room beside its sidebar, so its head keeps only the main action. */
export const NARROW = '(max-width: 1100px)';
