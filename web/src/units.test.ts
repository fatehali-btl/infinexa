import { describe, expect, it } from 'vitest';
import { COMMANDS, keysOf, problemWith, shortcutOf, shown } from './commands';
import { ordered, PLACES } from './places';
import { cronOf, simple } from './schedule';
import { ACCENTS, themeFor } from './theme';
import { ago, setClock, silent } from './times';
import { steps } from './view/Chart';
import { begin, changed, redone, undone } from './view/history';
import { before } from './view/order';

describe('schedules', () => {
  it.each(['*/5 * * * *', '0 * * * *', '0 */6 * * *', '0 9 * * *', '30 7 * * 1-5', '0 20 * * 0,6'])('%s stays the same after editing', (cron) => {
    const parts = simple(cron);
    expect(parts && cronOf(parts)).toBe(cron);
  });
  it.each(['0 9 1 * *', '0 9-17 * * *', 'nonsense', ''])('%s is left as an expression', (cron) => expect(simple(cron)).toBeNull());
  it('knows Sunday under both numbers', () => expect(simple('0 9 * * 7')?.days).toEqual([0]));
});

describe('shortcuts', () => {
  const press = (key: string, code: string, more = {}) => keysOf({ key, code, ctrlKey: false, metaKey: false, altKey: false, shiftKey: false, ...more });
  it('names keys by their place, whatever sign Alt or Shift make', () => {
    expect(press('™', 'Digit2', { altKey: true })).toBe('Alt+2');
    expect(press('L', 'KeyL', { ctrlKey: true, shiftKey: true })).toBe('Ctrl+Shift+L');
    expect(press('Control', 'ControlLeft', { ctrlKey: true })).toBe('');
  });
  it('has no conflict and nothing of the browser to begin with', () => {
    for (const c of COMMANDS) expect(problemWith(c.id, c.keys, {}), c.id).toBe('');
    expect(new Set(COMMANDS.map((c) => c.id)).size).toBe(COMMANDS.length);
  });
  it('refuses what is taken, what the browser keeps and plain letters', () => {
    expect(problemWith('app.run', 'Ctrl+S', {})).toContain('Save the open app');
    expect(problemWith('app.run', 'Ctrl+W', {})).toContain('browser');
    expect(problemWith('app.run', 'A', {})).toContain('typing');
    expect(problemWith('app.run', 'Ctrl+S', { 'app.save': 'Ctrl+Shift+S' }), 'free again after the other one moved').toBe('');
  });
  it('can be switched off', () => {
    const save = COMMANDS.find((c) => c.id === 'app.save');
    expect(save && shortcutOf(save, { 'app.save': '' })).toBe('');
  });
  it('offers no command that approves or deletes', () => expect(COMMANDS.filter((c) => /approve|reject|delete|remove/i.test(c.title) && !c.to)).toEqual([]));
});

describe('places', () => {
  it('keeps places that an old order does not know', () => {
    const found = ordered(['activity', 'home', 'gone'], ['chat']).map((p) => p.id);
    expect(found.slice(0, 2)).toEqual(['activity', 'home']);
    expect(found).toHaveLength(PLACES.length - 1);
  });
});

describe('the scale of a chart', () => {
  it.each([[0, 0], [7, 8], [100, 100], [1234, 2000], [0.03, 0.04]])('%d fits below %d', (most, top) => {
    const lines = steps(most);
    expect(lines.at(-1)).toBeGreaterThanOrEqual(most);
    if (top) expect(lines.at(-1)).toBe(top);
  });
});

describe('quiet hours', () => {
  const at = (h: number, m = 0) => new Date(2026, 0, 5, h, m);
  it('hold messages between two times, also over midnight', () => {
    expect([19, 20, 23, 3, 8, 12].map((h) => silent(at(h), false, true, '20:00', '08:00'))).toEqual([false, true, true, true, false, false]);
    expect([8, 9, 16, 17].map((h) => silent(at(h), false, true, '09:00', '17:00'))).toEqual([false, true, true, false]);
  });
  it('are nothing while switched off, and Do not disturb is always', () => {
    expect(silent(at(23), false, false, '20:00', '08:00')).toBe(false);
    expect(silent(at(12), true, false, '20:00', '08:00')).toBe(true);
    expect(silent(at(12), false, true, '08:00', '08:00')).toBe(false);
  });
});

describe('times', () => {
  it('follow what the person chose', () => {
    const now = new Date(2026, 0, 5, 15, 30).getTime();
    expect(ago(now / 1000 - 120, now)).toBe('2 min ago');
    setClock({ dates: 'exact', clock: '24' });
    expect(ago(now / 1000, now)).toContain('15:30');
    setClock({ dates: 'exact', clock: '12' });
    expect(ago(now / 1000, now)).toMatch(/0?3:30/);
    setClock({ dates: 'relative', clock: 'system' });
  });
});

describe('colours', () => {
  const light = (hex: string) => { const [r = 0, g = 0, b = 0] = [1, 3, 5].map((n) => parseInt(hex.slice(n, n + 2), 16) / 255).map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const contrast = (a: string, b: string) => { const [x, y] = [light(a), light(b)]; return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  it.each(Object.keys(ACCENTS))('%s can be read in both themes', (name) => {
    const [day, night] = [themeFor('light', false, name).theme, themeFor('dark', false, name).theme];
    expect(contrast(day.colorNeutralForegroundOnBrand, day.colorBrandBackground)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(day.colorBrandForeground1, day.colorNeutralBackground1)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(night.colorNeutralForegroundOnBrand, night.colorBrandBackground)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(night.colorBrandForeground1, night.colorNeutralBackground1)).toBeGreaterThanOrEqual(4.5);
  });
});

describe('undo', () => {
  it('goes back and forward, and takes quick typing as one change', () => {
    let h = begin('');
    h = changed(h, 'a', 1000); h = changed(h, 'ab', 1100); h = changed(h, 'abc', 5000);
    h = undone(h); expect(h.now).toBe('ab');
    h = undone(h); expect(h.now).toBe('');
    expect(undone(h)).toBe(h);
    h = redone(redone(h)); expect(h.now).toBe('abc');
    h = changed(undone(h), 'x', 9000); expect(h.after).toEqual([]);
  });
});

describe('steps', () => {
  const step = (id: string, ...after: string[]) => ({ id, after, capability: '', version: 1, title: '', params: {}, each: '', when: 'success', files_from: '', timeout: 60, retries: 0 });
  it('know what has ended before them', () => {
    const all = [step('a'), step('b', 'a'), step('c', 'b'), step('d', 'a')];
    expect(before(all, 'c').map((x) => x.id)).toEqual(['a', 'b']);
    expect(before(all, 'a')).toEqual([]);
  });
});

it('names keys as each computer does', () => {
  expect(shown('Ctrl+Shift+P', true)).toBe('⌘⇧P');
  expect(shown('Alt+ArrowLeft', false)).toBe('Alt+←');
});
