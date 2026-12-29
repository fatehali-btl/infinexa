/** Every screen with real content, on the window sizes that people have, in light and dark. scripts/gallery.py keeps the pictures, and they are looked at. */
import { execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import type { Page } from '@playwright/test';
import { approve, ask, type } from './build';
import { picture, type Place, shots, wanted } from './pictures';
import { expect, python, type Studio, test } from './server';

/** Where the picture of a size belongs. 1920 is checked, but looks like its neighbours. */
const PLACE: Record<string, [string, string]> = { 1366: ['desktop', ''], 2560: ['desktop', '-wide'], tablet: ['tablet', ''], phone: ['mobile', ''] };
test.describe.configure({ mode: 'parallel' });
// More than 30 pages in each test. A recording of all of them takes longer than the test itself, and the text of a failure names the page.
test.use({ trace: 'off' });
const send = (app: Page, method: string, path: string, body: object) => app.evaluate(async ([m, p, b]) => {
  const answer = await fetch(`/api/${p}`, { method: m as string, headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(b) });
  return (await answer.json()) as { id: string };
}, [method, path, body] as const);

/** Apps, runs, a chat, records and something to approve, made the way a person makes them. */
async function fill(app: Page, studio: Studio) {
  const [from, to] = [join(studio.work, 'Documents'), join(studio.work, 'Backup')];
  mkdirSync(from, { recursive: true }); mkdirSync(to, { recursive: true });
  writeFileSync(join(from, 'notes.txt'), 'hello');
  const draft = await ask(app, 'Every day at 8 PM back up my Documents folder and keep the newest 7 copies');
  const chat = app.url();
  await type(draft, 'Folder', from);
  await type(draft, 'Where to keep copies', to);
  await approve(app, draft);
  const backup = app.url();
  await app.getByRole('button', { name: 'Run now' }).click();
  await expect(app.getByText('Completed').first()).toBeVisible();
  const templates = await app.evaluate(async () => (await (await fetch('/api/templates')).json()) as { definition: object; values: object }[]);
  for (const t of templates.slice(0, 4)) await send(app, 'POST', 'apps', { definition: t.definition, values: t.values });
  const stock = JSON.parse(execFileSync(python, ['-c', 'import sys, json; sys.path.insert(0, "tests"); import data_apps as d; print(json.dumps(d.inventory()))'], { cwd: resolve(import.meta.dirname, '../..'), encoding: 'utf8', windowsHide: true })) as object;
  const records = `/apps/${(await send(app, 'POST', 'apps', { definition: stock, values: {} })).id}`;
  await app.goto(new URL(records, app.url()).href);
  await app.getByRole('tab', { name: 'Items', exact: true }).click();
  for (const [name, count] of [['Pens, blue', '40'], ['Paper A4', '12'], ['Labels', '3']] as const) {
    await app.getByRole('button', { name: 'New item' }).click();
    await app.getByRole('dialog').getByLabel('Name').fill(name);
    await app.getByRole('dialog').getByLabel('Opening stock').fill(count);
    await app.getByRole('dialog').getByRole('button', { name: 'Save' }).click();
    await expect(app.getByRole('dialog')).toHaveCount(0);
  }
  const project = (await send(app, 'POST', 'projects', { name: 'Web shop', description: 'Everything about the web shop: its repositories, checks and reports.' })).id;
  await send(app, 'PATCH', `projects/${project}`, { instructions: 'Answer briefly.\nThe shop is closed on Sundays.' });
  for (const [kind, name, value] of [['folder', 'Documents', from], ['note', 'Invoices', 'Invoices are due 14 days after they are sent.'], ['variable', 'region', 'North']]) await send(app, 'POST', `projects/${project}/items`, { kind, name, value });
  await send(app, 'POST', 'memory', { name: 'release day', value: 'Thursday', scope: 'project', place: project, days: 30 });
  await send(app, 'PATCH', records.slice(1), { project });
  await send(app, 'PATCH', `chats/${new URL(chat).pathname.split('/').pop()}`, { project });
  return { project: `/projects/${project}`, chat: new URL(chat).pathname, backup: new URL(backup).pathname, records };
}

const SIZES = [['1366', 1366, 768], ['1920', 1920, 1080], ['2560', 2560, 1440], ['tablet', 820, 1180], ['phone', 390, 844]] as const;
const GROUPS = ['Appearance', 'General', 'Chat', 'Apps', 'Automation', 'Notifications', 'Privacy', 'Developer', 'Shortcuts', 'Assistant', 'People', 'Records', 'System', 'About'];
/** The layout of each page, as docs/engineering/10-design-system.md names it. */
const LAYOUT: Record<string, string> = { home: 'dashboard', 'app-steps': 'editor', run: 'split',
  // This app belongs to a project, so the places of the project stand beside it.
  'app-records': 'split' };

/** What a machine can see of a layout. A person still looks at the pictures. */
const judge = (app: Page) => app.evaluate(() => {
  const box = (selector: string) => document.querySelector(selector)?.getBoundingClientRect();
  const main = document.querySelector('main') as HTMLElement;
  const faults: string[] = [];
  if (document.documentElement.scrollWidth > innerWidth + 1 || main.scrollWidth > main.clientWidth + 1) faults.push('The page is wider than the window.');
  for (const x of main.querySelectorAll<HTMLElement>('h1, h2, h3, label, nav button > span > span, .fui-Button, .fui-Tab')) {
    const cut = getComputedStyle(x);
    if (x.scrollWidth > x.clientWidth + 1 && x.clientWidth && cut.overflowX !== 'visible' && !x.closest('[title]') && !x.closest('[aria-label="Chats"]') && !(x.matches('h1') && cut.textOverflow === 'ellipsis')) faults.push(`Cut off: ${x.textContent}`);
  }
  const days = [...main.querySelectorAll('[role=group][aria-label="Days"] button')].map((x) => Math.round(x.getBoundingClientRect().top));
  if (new Set(days).size > 1) faults.push('The days of the week are not on one line.');
  const [area, side, page] = [main.getBoundingClientRect(), box('main nav'), box('main [data-layout]:not([data-layout=split])')];
  const items = [...document.querySelectorAll('nav[aria-label="Settings"] button')];
  return { faults, area: { left: area.left, right: area.right }, side: side && { left: side.left, right: side.right, height: side.height }, page: page && { left: page.left, right: page.right }, layout: document.querySelector('main [data-layout]')?.getAttribute('data-layout'),
    plain: items.filter((x) => !x.querySelector('svg')).map((x) => x.textContent), find: !!document.querySelector('nav[aria-label="Settings"] input[type=search]'), categories: items.length };
});
for (const [size, width, height] of SIZES) for (const theme of ['light', 'dark'] as const) {
  test(`every screen at ${size}, ${theme}`, async ({ app, studio }) => {
    test.setTimeout(240_000);
    const place = PLACE[size];
    test.skip(!!shots && !place, 'No picture of this size is kept.');
    const made = await fill(app, studio);
    const run = await app.evaluate(async () => ((await (await fetch('/api/runs')).json()) as { id: string }[])[0]?.id);
    await send(app, 'PUT', 'preferences/appearance.theme', { value: theme });
    await app.setViewportSize({ width, height });
    const pages: [string, string][] = [
      ['home', '/'], ['chat-new', '/chat'], ['chat', made.chat], ['apps', '/apps'], ['app', made.backup], ['app-steps', made.backup], ['app-records', made.records], ['projects', '/projects'], ...['overview', 'chats', 'apps', 'automations', 'resources', 'knowledge', 'memory', 'people', 'history', 'settings'].map((t): [string, string] => [`project-${t}`, `${made.project}?tab=${t}`]), ['extensions-actions', '/extensions?tab=actions'], ['automations', '/automations'], ['activity', '/activity'], ['run', `/activity/${run}`], ['approvals', '/approvals'],
      ['templates', '/templates'], ['extensions', '/extensions?show=x'], ['connections', '/connections'], ['devices', '/devices'], ['help', '/help'], ...GROUPS.map((g): [string, string] => [`settings-${g.toLowerCase()}`, `/settings?group=${g}`]), ['settings-find', '/settings?find=time'], ['settings', '/settings'],
    ];
    for (const [name, path] of pages.filter(([name]) => wanted(name))) {
      await app.goto(new URL(path, app.url()).href);
      await app.getByRole('main').getByRole('heading').first().waitFor();
      if (name === 'app-steps') { if (width <= 1100) { await app.getByRole('button', { name: 'More for this app' }).click(); await app.getByRole('menuitem', { name: 'Go to the technical view' }).click(); } else await app.getByRole('button', { name: 'Technical view' }).click(); await app.locator('.react-flow__node').first().waitFor(); }
      await app.waitForLoadState('networkidle').catch(() => undefined);
      if (place) await picture(app, `${place[0]}/${theme}` as Place, name + place[1]);
      expect.soft(await app.evaluate(() => document.title + document.body.innerText), name).not.toMatch(/auto.?pilot|studio next/i);
      const seen = await judge(app);
      expect.soft(seen.faults, name).toEqual([]);
      if (name.startsWith('chat')) continue;
      const settings = name.startsWith('settings');
      expect.soft(seen.layout, name).toBe(settings || name.startsWith('project-') ? 'split' : LAYOUT[name] ?? 'workspace');
      if (settings) expect.soft(seen.plain, name).toEqual([]);
      if (width <= 760) continue;
      // The content ends where the window ends. In the settings the sidebar stands directly beside the navigation, as high as the page.
      expect.soft(seen.page?.right ?? 0, name).toBeGreaterThan(seen.area.right - 20);
      if (!settings) continue;
      expect.soft(seen.categories, name).toBe(GROUPS.length + 1);
      expect.soft(seen.find, name).toBe(true);
      expect.soft(Math.abs((seen.side?.left ?? 0) - seen.area.left), name).toBeLessThan(3);
      expect.soft(Math.abs((seen.side?.right ?? 0) - (seen.page?.left ?? 0)), name).toBeLessThan(2);
      expect.soft(seen.side?.height, name).toBeGreaterThan(height - 60);
    }
  });
}
