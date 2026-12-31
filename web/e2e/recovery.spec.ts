/** A run that did not finish, after its app was corrected: go on safely, see why that is not possible, or begin again knowing what happens twice. */
import { mkdirSync, readdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import AxeBuilder from '@axe-core/playwright';
import type { Page } from '@playwright/test';
import { picture } from './pictures';
import { expect, test } from './server';

const to = (path: string, app: Page) => new URL(path, app.url()).href;
const send = <T>(app: Page, method: string, path: string, body: object = {}) => app.evaluate(async ([m, p, b]) => {
  const r = await fetch(`/api/${p}`, { method: m, headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: m === 'GET' ? undefined : b });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}, [method, path, JSON.stringify(body)] as const) as Promise<T>;
interface Made { id: string; version: number; state: string }
async function look(app: Page, name: string) {
  for (const theme of ['light', 'dark'] as const) {
    await app.emulateMedia({ colorScheme: theme });
    await app.waitForTimeout(350);
    await picture(app, 'interactions', `${name}-${theme}`);
    const result = await new AxeBuilder({ page: app }).exclude('[data-tabster-dummy]').withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
    expect(result.violations.map((v) => `${name} ${theme} ${v.id} ${v.nodes[0]?.target.join(' ')} ${v.nodes[0]?.failureSummary ?? ''}`)).toEqual([]);
  }
  await app.emulateMedia({ colorScheme: 'light' });
}
interface Shown { state: string; steps: { id: string; state: string; detail: string }[] }
const run = async (app: Page, id: string) => send<Shown>(app, 'GET', `runs/${id}`);
const ended = (app: Page, id: string) => expect.poll(async () => (await run(app, id)).state, { timeout: 20_000 }).not.toBe('Running');

/** Copies a list, which must not happen twice, and then looks for a column that is not there. */
async function broken(app: Page, work: string, place: string) {
  await send(app, 'PUT', 'preferences/appearance.theme', { value: 'system' });
  const [folder, safe, other] = ['Sales', 'Safe', 'Other'].map((n) => join(work, place, n)) as [string, string, string];
  for (const f of [folder, safe, other]) mkdirSync(f, { recursive: true });
  writeFileSync(join(folder, 'April.csv'), 'Customer,Sum\nNorth Bakery,12\n');
  const steps = (columns: string, to = safe) => [
    { id: 'find', capability: 'files.find', title: 'Find the lists', params: { folder, pattern: '*.csv' } },
    { id: 'copy', capability: 'files.copy', title: 'Keep a copy', params: { folder: to }, after: ['find'], files_from: 'find' },
    { id: 'check', capability: 'files.check_table', title: 'Check the columns', params: { columns }, after: ['copy'], files_from: 'copy' },
  ];
  const name = 'Check the sales lists';
  const made = await send<Made>(app, 'POST', 'apps', { definition: { name, steps: steps('Total') }, values: {}, note: '' });
  await send(app, 'POST', `apps/${made.id}/approve`, { version: made.version });
  const first = (await send<{ run: string }>(app, 'POST', `apps/${made.id}/run`)).run;
  await ended(app, first);
  const correct = async (columns: string, to = safe) => (await send<Made>(app, 'PUT', `apps/${made.id}`, { definition: { name, steps: steps(columns, to) }, values: {}, note: '' })).version;
  const approve = (version: number) => send(app, 'POST', `apps/${made.id}/approve`, { version });
  return { id: made.id, first, correct, approve, safe, other };
}

test('a corrected app goes on with the step that failed, and the copy is not made again', async ({ app, studio }) => {
  const x = await broken(app, studio.work, 'One');
  const version = await x.correct('Customer, Sum');
  await app.goto(to(`/activity/${x.first}`, app));
  await app.getByRole('button', { name: 'Go on with this run' }).click();
  const dialog = app.getByRole('dialog');
  await expect(dialog).toContainText('Review and approve the changed app first');
  await expect(dialog.getByRole('button', { name: 'Continue safely' })).toHaveCount(0);
  await dialog.getByRole('button', { name: 'Cancel' }).click();
  await x.approve(version);
  await app.reload();
  await app.getByRole('button', { name: 'Go on with this run' }).click();
  await expect(dialog).toContainText('Going on is safe: 2 steps stay as they are, 1 is done now.');
  await dialog.getByRole('button', { name: 'Review affected steps' }).click();
  await expect(dialog.getByRole('listitem').filter({ hasText: 'Keep a copy' })).toContainText('Stays as it is');
  await expect(dialog.getByRole('listitem').filter({ hasText: 'Check the columns' })).toContainText('It was changed.');
  await look(app, 'recovery-safe');
  const copies = readdirSync(x.safe, { recursive: true }).length;
  await dialog.getByRole('button', { name: 'Continue safely' }).click();
  await expect(app).not.toHaveURL(new RegExp(x.first));
  const next = app.url().split('/').pop() ?? '';
  await ended(app, next);
  const after = await run(app, next);
  expect(after.steps.map((s) => s.state)).toEqual(['Completed', 'Completed', 'Completed']);
  expect(after.steps[1]?.detail).toContain('Done in the earlier run.');
  expect(readdirSync(x.safe, { recursive: true })).toHaveLength(copies);
  // The first run was gone on with, so it is not offered a second time as something safe.
  await app.goto(to(`/activity/${x.first}`, app));
  await app.getByRole('button', { name: 'Go on with this run' }).click();
  await expect(dialog).toContainText('A later run went on from here already');
});

test('when it is not safe the reason is said, and a new run needs a clear yes', async ({ app, studio }) => {
  const x = await broken(app, studio.work, 'Two');
  await x.approve(await x.correct('Customer, Sum', x.other));
  await app.goto(to(`/apps/${x.id}`, app));
  await app.getByRole('button', { name: 'Run now' }).click();
  const dialog = app.getByRole('dialog');
  await expect(dialog).toContainText('Going on safely is not possible.');
  await expect(dialog).toContainText('“Keep a copy” took effect with the earlier settings');
  await expect(dialog.getByRole('button', { name: 'Continue safely' })).toBeDisabled();
  await look(app, 'recovery-not-safe');
  // The server keeps to it as well, whoever asks.
  await expect(send(app, 'POST', `apps/${x.id}/run`)).rejects.toThrow('once more: Keep a copy');
  await dialog.getByRole('button', { name: 'Start a completely new run' }).click();
  await expect(dialog.getByRole('list', { name: 'Happens a second time' })).toContainText('Keep a copy');
  await expect(dialog.getByRole('button', { name: 'Start a completely new run' })).toBeDisabled();
  await dialog.getByRole('checkbox').check();
  await look(app, 'recovery-new-run');
  await dialog.getByRole('button', { name: 'Start a completely new run' }).click();
  await expect(dialog).toHaveCount(0);
  await expect.poll(() => readdirSync(x.other, { recursive: true }).length).toBeGreaterThan(0);
});

test('Run now waits for the last run, so the question always comes first', async ({ app, studio }) => {
  const x = await broken(app, studio.work, 'Four');
  await x.approve(await x.correct('Customer, Sum', x.other));
  // The last run is held back on its way, as it is on a busy computer.
  let release = () => {};
  const held = new Promise<void>((resolve) => { release = resolve; });
  await app.route(`**/api/runs/${x.first}`, async (route) => { await held; await route.continue(); });
  await app.goto(to(`/apps/${x.id}`, app));
  const button = app.getByRole('button', { name: 'Run now' });
  await expect(button).toBeDisabled();
  release();
  await expect(button).toBeEnabled();
  await button.click();
  await expect(app.getByRole('dialog')).toContainText('Going on safely is not possible.');
});

test('on a narrow screen the question fits', async ({ app, studio }) => {
  const x = await broken(app, studio.work, 'Three');
  await x.approve(await x.correct('Customer, Sum'));
  await app.setViewportSize({ width: 390, height: 844 });
  await app.goto(to(`/activity/${x.first}`, app));
  await app.getByRole('button', { name: 'Go on with this run' }).click();
  await app.getByRole('button', { name: 'Review affected steps' }).click();
  expect(await app.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await app.waitForTimeout(350);
  await picture(app, 'mobile/light', 'recovery');
});
