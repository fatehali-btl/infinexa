/** What every page shares: who is signed in, live changes, preferences, messages in the corner and the address. */
import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { get, prefer, Refused } from './api';
import { setClock } from './times';
import { trouble } from './troubles';
import type { Json, Me, State } from './types';
import { ended, type Part, receive } from './writing';

export interface Toast { id: number; text: string; kind: 'success' | 'error' | 'info'; to?: string }
interface Studio {
  me: Me; state: State | null; tick: number; path: string; query: URLSearchParams;
  go: (to: string) => void;
  /** Steps through the pages that were open. False when there is none in that direction. */
  canGo: { back: boolean; forward: boolean };
  pref: <T extends Json>(key: string) => T;
  setPref: (key: string, value: Json, scope?: string) => Promise<void>;
  reload: () => Promise<void>;
  may: (what: string) => boolean;
  tell: (text: string, kind?: Toast['kind'], to?: string) => void;
  toasts: Toast[]; dismiss: (id: number) => void;
  /** Do something and show why when it is refused. True when it worked. */
  act: (work: () => Promise<unknown>, done?: string) => Promise<boolean>;
  setDirty: (key: string, dirty: boolean) => void;
  /** The program was asked to end. The page says so, instead of loading itself again from a server that is on its way out. */
  off: () => void;
}
/** Pages with changes that are not saved. There is one page, so there is one set. */
const unsaved = new Set<string>();
let toastNumber = 0;
/** The number of this page among those that were opened here, and of the last one. The browser itself does not tell. */
const numberOf = (state: unknown) => (typeof state === 'object' && state && 'n' in state ? Number(state.n) : 0);
const trail = { at: numberOf(history.state), last: numberOf(history.state) };
const clockOf = (preferences: Me['preferences']) => setClock({ dates: String(preferences['general.dates']?.value), clock: String(preferences['general.clock']?.value) });
const Context = createContext<Studio | null>(null);
export function useStudio(): Studio {
  const found = useContext(Context);
  if (!found) throw new Error('useStudio works only inside StudioProvider');
  return found;
}

export function StudioProvider({ children, out }: { children: ReactNode; out: (gone: boolean) => ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [state, setState] = useState<State | null>(null);
  const [gone, setGone] = useState<'' | 'out' | 'off'>('');
  const [tick, setTick] = useState(0);
  const [place, setPlace] = useState(location.pathname + location.search);
  const [toasts, setToasts] = useState<Toast[]>([]);

  const reload = useCallback(async () => {
    try {
      const found = await get<Me>('me');
      clockOf(found.preferences);
      setMe(found);
      setGone('');
    } catch (error) {
      setGone(error instanceof Refused && error.status === 0 ? 'off' : 'out');
    }
  }, []);
  useEffect(() => { void Promise.resolve().then(reload); }, [reload]);

  const off = useCallback(() => { unsaved.clear(); setGone('off'); }, []);
  // An open question hides the rest from screen readers. When everything goes away together with it, nobody takes that back.
  useEffect(() => {
    if (!gone) return;
    const root = document.getElementById('root');
    const show = () => { if (root?.hasAttribute('aria-hidden')) root.removeAttribute('aria-hidden'); };
    show();
    const watch = new MutationObserver(show);
    if (root) watch.observe(root, { attributes: true, attributeFilter: ['aria-hidden'] });
    return () => watch.disconnect();
  }, [gone]);
  const dismiss = useCallback((id: number) => setToasts((all) => all.filter((t) => t.id !== id)), []);
  const tell = useCallback((text: string, kind: Toast['kind'] = 'info', to?: string) => {
    const id = ++toastNumber;
    // Newer ones push out what goes by itself, but never an error. The same one is not shown twice.
    setToasts((all) => {
      const others = all.filter((t) => t.text !== text || t.kind !== kind);
      const passing = others.filter((t) => t.kind !== 'error').slice(-2);
      return [...others.filter((t) => t.kind === 'error' || passing.includes(t)), { id, text, kind, to }];
    });
  }, []);
  const act = useCallback(async (work: () => Promise<unknown>, done?: string) => {
    try {
      await work();
      if (done) tell(done, 'success');
      return true;
    } catch (error) {
      tell(error instanceof Error ? error.message : 'This did not work.', 'error');
      return false;
    }
  }, [tell]);

  const setDirty = useCallback((key: string, on: boolean) => { if (on) unsaved.add(key); else unsaved.delete(key); }, []);
  const leave = useCallback(() => {
    if (unsaved.size && !confirm('Your changes on this page are not saved. Leave them?')) return false;
    unsaved.clear();
    return true;
  }, []);
  const go = useCallback((to: string) => {
    if (to === location.pathname + location.search || !leave()) return;
    trail.at += 1;
    trail.last = trail.at;
    history.pushState({ n: trail.at }, '', to);
    setPlace(to);
  }, [leave]);
  useEffect(() => {
    let here = location.pathname + location.search;
    const back = () => {
      if (!leave()) { history.pushState({ n: trail.at }, '', here); trail.last = trail.at; return; }
      trail.at = numberOf(history.state);
      trail.last = Math.max(trail.last, trail.at);
      here = location.pathname + location.search;
      setPlace(here);
    };
    const close = (e: BeforeUnloadEvent) => { if (unsaved.size) e.preventDefault(); };
    addEventListener('popstate', back);
    addEventListener('beforeunload', close);
    return () => { removeEventListener('popstate', back); removeEventListener('beforeunload', close); };
  }, [leave, place]);

  const signedIn = me !== null && gone === '';
  useEffect(() => {
    if (!signedIn) return;
    const source = new EventSource('/api/events');
    let timer = 0;
    source.addEventListener('changed', () => {
      clearTimeout(timer);
      timer = window.setTimeout(() => setTick((n) => n + 1), 120);
    });
    source.addEventListener('hello', () => { ended(); setTick((n) => n + 1); });
    source.addEventListener('chat', (e) => receive(JSON.parse(e.data) as Part));
    source.addEventListener('answered', (e) => {
      const { id, number } = JSON.parse(e.data) as { id: string; number: number };
      ended(id, number);
      setTick((n) => n + 1);
    });
    // The connection comes back by itself. Only a session that ended needs a look.
    source.onerror = () => { if (source.readyState === EventSource.CLOSED) void reload(); };
    return () => { clearTimeout(timer); source.close(); };
  }, [signedIn, reload]);
  useEffect(() => {
    if (!signedIn) return;
    get<State>('state').then(setState, (e: unknown) => { if (e instanceof Refused && e.status === 401) setGone('out'); });
  }, [signedIn, tick]);

  const value = useMemo<Studio | null>(() => me && {
    me, state, tick, toasts, dismiss, tell, act, go, reload, setDirty, off, canGo: { back: trail.at > 0, forward: trail.at < trail.last },
    path: place.split('?')[0] ?? '/', query: new URLSearchParams(place.split('?')[1] ?? ''),
    pref: <T extends Json>(key: string) => me.preferences[key]?.value as T,
    setPref: async (key, wanted, scope = 'user') => {
      const preferences = await prefer<Me['preferences']>(key, { value: wanted, scope });
      clockOf(preferences);
      setMe((old) => old && { ...old, preferences });
    },
    may: (what) => me.may.includes(what),
  }, [me, state, tick, toasts, dismiss, tell, act, go, reload, setDirty, off, place]);

  if (gone) return out(gone === 'off');
  return value ? <Context.Provider value={value}>{children}</Context.Provider> : null;
}

/** Data of the server that follows live changes. */
export function useData<T>(path: string | null): { data: T | null; problem: string; again: () => void } {
  const { tick } = useStudio();
  const [found, setFound] = useState<{ path: string; data: T | null; problem: string }>({ path: '', data: null, problem: '' });
  const [extra, setExtra] = useState(0);
  useEffect(() => {
    if (!path) return;
    let current = true;
    get<T>(path).then(
      (data) => { if (current) { setFound({ path, data, problem: '' }); trouble(path, ''); } },
      (e: unknown) => { if (!current) return; const problem = e instanceof Error ? e.message : 'This did not work.'; setFound({ path, data: null, problem }); trouble(path, problem, () => setExtra((n) => n + 1)); },
    );
    return () => { current = false; };
  }, [path, tick, extra]);
  useEffect(() => () => { if (path) trouble(path, ''); }, [path]);
  const fits = found.path === path;
  return { data: fits ? found.data : null, problem: fits ? found.problem : '', again: () => setExtra((n) => n + 1) };
}
