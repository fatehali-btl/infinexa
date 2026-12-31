import { describe, expect, it } from 'vitest';
import { conditionOf, rulesOf } from './view/conditions';
import { COMMANDS, keysOf, problemWith, shortcutOf, shown } from './commands';
import { ordered, PLACES } from './places';
import { cronOf, simple } from './schedule';
import { ACCENTS, themeFor } from './theme';
import { ago, setClock, silent } from './times';
import { steps } from './view/Chart';
import { begin, changed, redone, undone } from './view/history';
import type { Message } from './types';
import { blocks } from './view/blocks';
import { before } from './view/order';
import { seg } from './api';
import { known } from './loaded';
import { joined, nameOf, type Part, shown as visible } from './writing';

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
    expect(contrast(night.colorBrandForegroundLink, night.colorNeutralBackground1)).toBeGreaterThanOrEqual(4.5);
    // The name of a table row under the pointer.
    expect(contrast(night.colorNeutralForeground2BrandHover, night.colorNeutralBackground1Hover)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(night.colorNeutralForeground2BrandPressed, night.colorNeutralBackground1Hover)).toBeGreaterThanOrEqual(4.5);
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
  const step = (id: string, ...after: string[]) => ({ id, after, capability: '', version: 1, title: '', params: {}, each: '', when: 'success', files_from: '', over: '', most: 0, timeout: 60, retries: 0 });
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

describe('an answer in parts', () => {
  const text = '# Title\n\nFirst **words**.\n\n1. one\n\n2. two\n   more\n\nAfter.\n\n```js\nlet a;\n\nlet b;\n```\n\n| a |\n|---|\n| 1 |\n';
  it('is cut where nothing belongs together', () => expect(blocks(text)).toEqual(['# Title', 'First **words**.', '1. one\n\n2. two\n   more', 'After.', '```js\nlet a;\n\nlet b;\n```', '| a |\n|---|\n| 1 |\n']));
  it('keeps every finished part the same while more arrives', () => {
    let before: string[] = [];
    for (let n = 1; n <= text.length; n++) {
      const now = blocks(text.slice(0, n));
      // Only the last two may still change: a list learns from the next line whether it goes on.
      expect(now.slice(0, Math.max(0, before.length - 2))).toEqual(before.slice(0, Math.max(0, before.length - 2)));
      before = now;
    }
  });
  it('stays whole when a link is explained elsewhere', () => expect(blocks('See [this][1].\n\n[1]: https://example.com')).toHaveLength(1));
  const part = (more: Partial<Part>): Part => ({ id: 'c', number: 2, at: 0, text: '', problem: '', streams: true, by: '', ...more });
  it('takes only what is new, corrects what was wrong, and ignores an older answer', () => {
    const one = joined(undefined, part({ text: 'Hello wor' }));
    expect(joined(one, part({ at: 9, text: 'ld' }))?.text).toBe('Hello world');
    expect(joined(one, part({ at: 6, text: 'you' }))?.text).toBe('Hello you');
    expect(joined(one, part({ number: 1, text: 'old' }))).toBe(one);
    expect(joined(one, part({ number: 3, text: 'new' }))?.text).toBe('new');
  });
  const m = (id: number, role: string, at = id): Message => ({ id, role, text: `${role} ${id}`, at, extra: {} });
  it('shows a message before the server has it, and never twice', () => {
    const stored = [m(1, 'user'), m(2, 'assistant')];
    const way = { text: 'next', files: [], hides: [], seen: stored.map(nameOf) };
    expect(visible(stored, way).messages.map((x) => x.text)).toEqual(['user 1', 'assistant 2', 'next']);
    expect(visible([...stored, m(3, 'user')], way)).toEqual({ messages: [...stored, m(3, 'user')], waiting: false });
    // A changed message gets the number of the one that it replaces.
    const changed = { text: 'other', files: [], hides: stored.map(nameOf), seen: stored.map(nameOf) };
    expect(visible(stored, changed).messages.map((x) => x.text)).toEqual(['other']);
    expect(visible([m(1, 'user', 9)], changed).waiting).toBe(false);
  });
});

describe('the condition of a record that starts an app', () => {
  it('goes from rules to a formula and back', () => {
    for (const text of ['', 'stock < minimum', 'status == "approved" and days >= 2.5', 'name != "this and that == \\"x\\""']) expect(conditionOf(rulesOf(text) ?? [])).toBe(text);
  });
  it('leaves alone what is more than rules', () => { for (const text of ['a == 1 or b == 2', 'days(start, end) > 3', 'not done']) expect(rulesOf(text)).toBeNull(); });
  it('leaves out a rule that is not complete', () => { expect(conditionOf([{ field: 'days', how: '>', to: '' }, { field: 'days', how: '>', to: '2' }])).toBe('days > 2'); });
});

describe('a part of an address', () => {
  const hostile = ['../quit#', '..', '.', '', '?x=1', 'a/b', 'a\\b', '%2e%2e', '%2e', 'a%00b', 'x#y', ' ', '\u2024\u2024', '\uff0e\uff0e', 'e\u0301'.repeat(5000)];
  it.each(hostile)('keeps %j inside one part', (id) => {
    const part = seg(id);
    // What a browser makes of the address: the same host, below /api/apps, one more part and nothing else.
    const made = new URL(`/api/apps/${part}/run?retry=${encodeURIComponent(id)}`, 'http://localhost');
    expect(made.pathname.split('/')).toHaveLength(5);
    expect(made.pathname.startsWith('/api/apps/')).toBe(true);
    expect(made.pathname.endsWith('/run')).toBe(true);
    expect(made.hash).toBe('');
    expect(decodeURIComponent(part) === id || part === '-').toBe(true);
  });
  it('is the id itself when the program made it', () => {
    expect(seg('0123456789abcdef0123456789abcdef')).toBe('0123456789abcdef0123456789abcdef');
    expect(seg('owner')).toBe('owner');
  });
  it('turns a step up into a part that no record has', () => {
    expect(seg('..')).toBe('-');
    expect(seg('.')).toBe('-');
    expect(seg(undefined)).toBe('-');
  });
});

describe('the last run is known before Run now is possible', () => {
  const run = { repeats: ['Keep a copy'], finished: 1 };
  it('waits for the list of runs', () => expect(known(false, '', null, false)).toBe(false));
  it('waits for the last run once the list names one', () => expect(known(true, 'r1', null, false)).toBe(false));
  it('is known with the run, or with no run at all', () => { expect(known(true, 'r1', run, false)).toBe(true); expect(known(true, '', null, false)).toBe(true); });
  it('does not wait for ever when something could not be loaded', () => { expect(known(false, '', null, true)).toBe(true); expect(known(true, 'r1', null, true)).toBe(true); });
});
