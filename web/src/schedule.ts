/** Between a cron expression and the few choices that people make. Everything else stays as an expression. */
export interface Simple { how: 'minutes' | 'hours' | 'days'; every: number; time: string; days: number[] }
export const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

export function simple(cron: string): Simple | null {
  let m = /^\*\/(\d+) \* \* \* \*$/.exec(cron);
  if (m) return { how: 'minutes', every: Number(m[1]), time: '09:00', days: [] };
  m = /^0 \*(?:\/(\d+))? \* \* \*$/.exec(cron);
  if (m) return { how: 'hours', every: Number(m[1] ?? 1), time: '09:00', days: [] };
  m = /^(\d+) (\d+) \* \* (\*|[\d,-]+)$/.exec(cron);
  if (!m) return null;
  const days: number[] = [];
  if (m[3] !== '*') {
    for (const part of (m[3] ?? '').split(',')) {
      const [from = 0, to = from] = part.split('-').map(Number);
      for (let d = from; d <= to; d++) days.push(d % 7);
    }
  }
  return { how: 'days', every: 1, time: `${(m[2] ?? '').padStart(2, '0')}:${(m[1] ?? '').padStart(2, '0')}`, days: [...new Set(days)].sort() };
}

export function cronOf(s: Simple): string {
  if (s.how === 'minutes') return `*/${s.every} * * * *`;
  if (s.how === 'hours') return s.every === 1 ? '0 * * * *' : `0 */${s.every} * * *`;
  const [hour = 9, minute = 0] = s.time.split(':').map(Number);
  const days = [...s.days].sort();
  return `${minute} ${hour} * * ${days.length === 0 || days.length === 7 ? '*' : days.join() === '1,2,3,4,5' ? '1-5' : days.join()}`;
}
