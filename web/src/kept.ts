/** Text that a person has not sent. It stays in this browser until it is sent or deleted, also after the program was closed. */
import { useCallback, useState } from 'react';
import { useStudio } from './studio';

export function useKept(place: string): [string, (text: string) => void] {
  const { me, pref } = useStudio();
  const keeps = pref<boolean>('privacy.drafts');
  const key = `draft:${me.user}:${place}`;
  const [typed, setTyped] = useState<Record<string, string>>({});
  const set = useCallback((text: string) => {
    if (text && keeps) localStorage.setItem(key, text); else localStorage.removeItem(key);
    setTyped((all) => ({ ...all, [key]: text }));
  }, [key, keeps]);
  return [typed[key] ?? localStorage.getItem(key) ?? '', set];
}
