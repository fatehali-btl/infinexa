import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import type { Page } from '@playwright/test';
import { approve, ask } from './build';
import { picture } from './pictures';
import { expect, test } from './server';

const to = (path: string, url: string) => new URL(path, url).href;
const choose = (app: Page, key: string, value: unknown) => app.evaluate(async ([k, v]) => (await fetch(`/api/preferences/${String(k)}`, { method: 'PUT', headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: JSON.stringify({ value: v }) })).status, [key, value] as const);

test('a chat takes a folder along, and is renamed, pinned and found', async ({ app, studio }) => {
  const folder = join(studio.work, 'letters'); mkdirSync(folder); writeFileSync(join(folder, 'letter.txt'), 'x');
  await app.goto(to('/chat', app.url()));
  await app.getByRole('button', { name: 'Add a folder of this computer' }).click();
  const dialog = app.getByRole('dialog');
  for (const part of [folder.slice(0, 3), ...folder.slice(3).split('\\')]) await dialog.getByRole('button', { name: part, exact: true }).first().click();
  await dialog.getByRole('button', { name: 'Use this folder' }).click();
  await expect(app.getByText(`${folder}\\`)).toBeVisible();
  await app.getByLabel('Message', { exact: true }).fill('Copy this folder every day at 8 PM');
  await app.keyboard.press('Enter');
  await expect(app).toHaveURL(/\/chat\/.+/);
  await expect(app.getByRole('region', { name: 'App from this chat' })).toBeVisible();
  await expect(app.getByRole('region', { name: 'App from this chat' }).getByText('Still missing: Where to keep copies')).toBeVisible();
  await expect(app.getByLabel('Who answers')).toBeVisible();
  const list = app.getByRole('navigation', { name: 'Chats' });
  await list.getByRole('button', { name: /^More for/ }).first().click();
  await app.getByRole('menuitem', { name: 'Rename' }).click();
  await app.getByRole('dialog').getByLabel('Name').fill('Evening copy');
  await app.getByRole('dialog').getByRole('button', { name: 'Rename' }).click();
  await list.getByRole('button', { name: 'More for Evening copy' }).click();
  await app.getByRole('menuitem', { name: 'Pin', exact: true }).click();
  await expect(list.getByText('Pinned')).toBeVisible();
  await list.getByLabel('Search chats').fill('evening');
  await expect(list.getByRole('button', { name: /^More for/ })).toHaveCount(1);
  // The draft is put away and comes back.
  await app.keyboard.press('Control+Shift+B');
  await expect(app.getByRole('region', { name: 'App from this chat' })).toBeHidden();
  await app.getByRole('button', { name: 'Draft', exact: true }).click();
  await expect(app.getByRole('region', { name: 'App from this chat' })).toBeVisible();
});

test('another program starts an app with its key, and messages follow Do not disturb', async ({ app }) => {
  // Nothing sounds here: the browser gets a counter in place of its loudspeaker.
  await app.addInitScript(() => {
    const heard = { n: 0 };
    const part = { connect: (x: unknown) => x, frequency: { value: 0 }, gain: { setValueAtTime: () => 0, exponentialRampToValueAtTime: () => 0 }, start: () => { heard.n += 1; }, stop: () => 0 };
    Object.assign(window, { heard, AudioContext: class { currentTime = 0; destination = {}; createOscillator() { return part; } createGain() { return part; } close() { return Promise.resolve(); } } });
  });
  for (const [key, value] of [['notifications.results', 'all'], ['notifications.sound', true]] as const) expect(await choose(app, key, value)).toBe(200);
  const draft = await ask(app, 'Show me a message');
  await draft.getByRole('tab', { name: 'Setup' }).click();
  await draft.getByRole('textbox').first().fill('Good morning');
  await approve(app, draft);
  await app.getByRole('button', { name: 'Technical view' }).click();
  await app.getByLabel('How it starts').selectOption('hook');
  await expect(app.getByRole('button', { name: 'Save', exact: true })).toBeEnabled();
  await app.keyboard.press('Control+S');
  await app.getByRole('button', { name: 'Approve', exact: true }).click();
  const on = app.getByRole('switch', { name: 'Start by itself' });
  await expect(on).toBeVisible();
  if (!(await on.isChecked())) await on.click();
  await app.getByRole('button', { name: 'Make a key for other programs' }).click();
  await app.getByRole('dialog').getByRole('button', { name: 'Make a key' }).click();
  const dialog = app.getByRole('dialog', { name: 'Key for other programs' });
  const [address, header, key] = [await dialog.getByLabel('Address').inputValue(), await dialog.getByLabel('Header').inputValue(), await dialog.getByLabel('Key', { exact: true }).inputValue()];
  await dialog.getByRole('button', { name: 'Cancel' }).click();
  await app.goto(to('/help', app.url()));
  await app.waitForLoadState('networkidle').catch(() => undefined);
  expect((await fetch(address, { method: 'POST', headers: { [header]: 'wrong' }, body: '' })).status).toBeGreaterThanOrEqual(400);
  expect((await fetch(address, { method: 'POST', headers: { [header]: key }, body: '' })).status).toBeLessThan(300);
  await expect(app.getByRole('group').filter({ hasText: 'Good morning' }).first()).toBeVisible();
  const heard = () => app.evaluate(() => (window as unknown as { heard: { n: number } }).heard.n);
  await expect.poll(heard).toBeGreaterThan(0);
  await app.reload();
  await app.getByRole('button', { name: /^Notifications|messages|waiting/i }).last().click();
  await app.getByRole('menuitem', { name: 'Do not disturb' }).click();
  await app.waitForLoadState('networkidle').catch(() => undefined);
  const runs = () => app.evaluate(async () => ((await (await fetch('/api/runs')).json()) as { finished: number | null }[]).filter((r) => r.finished).length);
  const before = await runs();
  expect((await fetch(address, { method: 'POST', headers: { [header]: key }, body: '' })).status).toBeLessThan(300);
  await expect.poll(runs).toBeGreaterThan(before);
  await app.waitForTimeout(1500);
  expect(await heard()).toBe(0);
  await expect(app.getByRole('group').filter({ hasText: 'Good morning' })).toHaveCount(0);
});

test('a suggestion comes from what happened, and waits for a yes', async ({ app }) => {
  await app.goto(to('/', app.url()));
  const draft = await ask(app, 'Check my website every day at 8 PM');
  // Nothing listens at this port of the own computer.
  await draft.getByRole('textbox', { name: /^Address/ }).first().fill('http://127.0.0.1:9/');
  await approve(app, draft);
  for (let n = 1; n <= 3; n++) {
    await app.getByRole('button', { name: 'Run now' }).click();
    await expect.poll(() => app.evaluate(async () => ((await (await fetch('/api/runs')).json()) as { group: string }[]).filter((r) => r.group === 'bad').length)).toBe(n);
    await expect(app.getByRole('button', { name: 'Run now' })).toBeEnabled();
  }
  await app.goto(to('/', app.url()));
  await expect(app.getByRole('heading', { name: 'Suggestions' })).toHaveCount(0);
  expect(await choose(app, 'automation.suggestions', true)).toBe(200);
  await app.reload();
  await expect(app.getByRole('heading', { name: 'Suggestions' })).toBeVisible();
  await app.getByRole('button', { name: 'Look at the change' }).first().click();
  await expect(app.getByText('What changes')).toBeVisible();
  await app.goto(to('/', app.url()));
  await app.getByRole('heading', { level: 1 }).waitFor();
  await app.waitForLoadState('networkidle').catch(() => undefined);
  await expect(app.getByRole('heading', { name: 'Suggestions' })).toHaveCount(0);
});

test('code is coloured, copied and never run', async ({ app }) => {
  await app.addInitScript(() => { const kept: string[] = []; Object.assign(window, { kept }); Object.defineProperty(navigator, 'clipboard', { value: { writeText: (t: string) => { kept.push(t); return Promise.resolve(); } } }); });
  await app.goto(to('/components', app.url()));
  await expect(app.locator('.hljs-keyword').first()).toBeVisible();
  await app.getByRole('button', { name: 'Copy code' }).first().click();
  expect(await app.evaluate(() => (window as unknown as { kept: string[] }).kept[0])).toContain('Get-ChildItem');
});

test('related chats are offered by their words, and opened from the chat', async ({ app }) => {
  const post = <T,>(path: string, body: object) => app.evaluate(async ([p, b]) => (await (await fetch(`/api/${p}`, { method: 'POST', headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(b) })).json()) as T, [path, body] as const);
  const ours = (await post<{ id: string }>('chats', {})).id;
  const other = (await post<{ id: string }>('chats', {})).id;
  await post(`chats/${ours}/messages`, { text: 'Send the shop invoices every Friday' });
  await post(`chats/${other}/messages`, { text: 'Shop invoices are due in 14 days' });
  // Five more chats of long titles, one of them with a single word of 60 letters, so the strip is looked at as a person would meet it.
  const long = ['Shop invoices for every customer in the north district, all due in 14 days, sent by e-mail', 'Shop invoices and the shop photos of the week, reviewed before Friday', 'Shop invoices to check against the bank statement of the month, every single one', 'Shop invoices about a long word ' + 'x'.repeat(60), 'Shop invoices with a very long explanation that goes on and on past any sensible width of the screen'];
  for (const text of long) await post(`chats/${(await post<{ id: string }>('chats', {})).id}/messages`, { text });
  await app.goto(new URL(`/chat/${ours}`, app.url()).href);
  const related = app.getByRole('region', { name: 'Related chats' });
  await expect(related).toBeVisible();
  for (const [width, height] of [[1360, 768], [820, 1180], [390, 844]] as const) {
    await app.setViewportSize({ width, height });
    for (const theme of ['light', 'dark'] as const) {
      await app.emulateMedia({ colorScheme: theme });
      await app.waitForTimeout(350);
      await picture(app, 'interactions', `chat-related-${width}-${theme}`);
    }
  }
  await app.setViewportSize({ width: 1360, height: 768 });
  await app.emulateMedia({ colorScheme: 'light' });
  // Only the five most related chats are offered, so the first one is opened and is not the chat that is open.
  await expect(related.getByRole('button')).toHaveCount(5);
  await related.getByRole('button').first().click();
  await expect(app).toHaveURL(/\/chat\/[^/]+$/);
  await expect(app).not.toHaveURL(new RegExp(`/chat/${ours}$`));
});
