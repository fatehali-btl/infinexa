/** What can be undone. Changes that follow each other quickly, such as typing, are one. */
import { useState } from 'react';

export interface Past<T> { now: T | null; before: T[]; after: T[]; at: number }
const KEPT = 60;
export const begin = <T>(now: T | null): Past<T> => ({ now, before: [], after: [], at: 0 });
export function changed<T>(h: Past<T>, now: T, at: number): Past<T> {
  if (h.now === null) return { ...begin(now), at };
  return at - h.at < 700 && h.before.length ? { ...h, now, after: [], at } : { now, before: [...h.before, h.now].slice(-KEPT), after: [], at };
}
export function undone<T>(h: Past<T>): Past<T> {
  const last = h.before.at(-1);
  return last === undefined || h.now === null ? h : { now: last, before: h.before.slice(0, -1), after: [h.now, ...h.after], at: 0 };
}
export function redone<T>(h: Past<T>): Past<T> {
  const next = h.after[0];
  return next === undefined || h.now === null ? h : { now: next, before: [...h.before, h.now], after: h.after.slice(1), at: 0 };
}
export function useHistory<T>() {
  const [h, set] = useState<Past<T>>(() => begin<T>(null));
  return {
    now: h.now, canUndo: h.before.length > 0, canRedo: h.after.length > 0,
    reset: (now: T) => set(begin(now)), change: (now: T) => { const at = Date.now(); set((old) => changed(old, now, at)); },
    undo: () => set(undone), redo: () => set(redone),
  };
}
