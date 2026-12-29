/** How the interface says when something happened. The person chooses it in Settings. */
export interface Clock { dates: string; clock: string }
let chosen: Clock = { dates: 'relative', clock: 'system' };
export const setClock = (next: Clock) => { chosen = next; };

export function timeOf(when: Date, clock = chosen.clock): string {
  return when.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', ...(clock === 'system' ? {} : { hourCycle: clock === '24' ? 'h23' : 'h12' }) });
}
/** The day and the time of something that has to be told apart from others. */
export const stamp = (at: number) => `${new Date(at * 1000).toLocaleDateString()} ${timeOf(new Date(at * 1000))}`;
/** A day that is near, as people say it. */
export function dayOf(when: Date, now = new Date()): string {
  const days = Math.round((new Date(when.toDateString()).getTime() - new Date(now.toDateString()).getTime()) / 86_400_000);
  return days === 0 ? 'Today' : days === 1 ? 'Tomorrow' : when.toLocaleDateString([], { weekday: 'long', day: 'numeric', month: 'long' });
}
export function ago(at: number, now = Date.now()): string {
  const when = new Date(at * 1000);
  if (chosen.dates === 'exact') return `${when.toLocaleDateString()} ${timeOf(when)}`;
  const seconds = now / 1000 - at;
  if (seconds < 60) return 'just now';
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  return when.toDateString() === new Date(now).toDateString() ? `Today ${timeOf(when)}` : `${when.toLocaleDateString()} ${timeOf(when)}`;
}

/** Whether messages wait: always with Do not disturb, and between two times with quiet hours, also over midnight. */
export function silent(now: Date, dnd: boolean, quiet: boolean, from: string, to: string): boolean {
  if (dnd) return true;
  if (!quiet || from === to) return false;
  const at = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
  return from < to ? at >= from && at < to : at >= from || at < to;
}

/** A short tone, made here so that no file has to be loaded. */
export function tone(): void {
  const audio = new AudioContext();
  const source = audio.createOscillator();
  const level = audio.createGain();
  source.frequency.value = 660;
  level.gain.setValueAtTime(0.08, audio.currentTime);
  level.gain.exponentialRampToValueAtTime(0.001, audio.currentTime + 0.35);
  source.connect(level).connect(audio.destination);
  source.onended = () => void audio.close();
  source.start();
  source.stop(audio.currentTime + 0.35);
}
