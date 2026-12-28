/** What could not be read from the server. A page that still waits shows it instead of waiting for ever. */
import { useSyncExternalStore } from 'react';

let troubles: { path: string; text: string; again: () => void }[] = [];
const listeners = new Set<() => void>();
export function trouble(path: string, text: string, again?: () => void) {
  if (!text && !troubles.some((x) => x.path === path)) return;
  troubles = [...troubles.filter((x) => x.path !== path), ...(text && again ? [{ path, text, again }] : [])];
  for (const tell of listeners) tell();
}
export const useTroubles = () => useSyncExternalStore((tell) => { listeners.add(tell); return () => { listeners.delete(tell); }; }, () => troubles);
