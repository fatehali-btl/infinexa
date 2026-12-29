/** A step for each row that an earlier one found: chosen by hand, approved with its limit, reported row by row, tried again for the failed one, and cleared up after a loss. */
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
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
interface Made { id: string; version: number; workflow_id: string }
interface Ran { state: string; steps: { id: string; rows: { title: string; state: string; detail: string }[] }[] }
const define = (name: string, steps: object[], more = {}) => ({ definition: { name, steps, ...more }, values: {}, note: '' });
async function start(app: Page, made: Made) {
  await send(app, 'POST', `apps/${made.id}/approve`, { version: made.version });
  return (await send<{ run: string }>(app, 'POST', `apps/${made.id}/run`)).run;
}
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
const find = (folder: string, pattern: string) => ({ id: 'find', capability: 'files.find', title: 'Find the lists', params: { folder, pattern } });

test('a step is set to run for each row of a spreadsheet, and says so in the approval', async ({ app, studio }) => {
  await send(app, 'PUT', 'preferences/appearance.theme', { value: 'system' });
  const folder = join(studio.work, 'Invoices');
  mkdirSync(folder);
  writeFileSync(join(folder, 'open.csv'), 'Customer,Amount\nNorth Bakery,120\nHill Garage,85\nRiver Books,42\n');
  const made = await send<Made>(app, 'POST', 'apps', define('Open invoices', [
    find(folder, 'open.csv'), { id: 'read', capability: 'files.read_rows', title: 'Read the invoices', params: { columns: 'Customer, Amount' }, after: ['find'], files_from: 'find' },
    { id: 'tell', capability: 'notify.show', params: { text: '' }, after: ['read'] },
  ]));
  await app.goto(to(`/apps/${made.id}`, app));
  await app.getByRole('button', { name: 'Technical view' }).click();
  await app.getByLabel('Step', { exact: true }).selectOption('tell');
  await app.getByLabel('Runs for').selectOption('each row of Read the invoices');
  await expect(app.getByLabel('At most')).toHaveValue('50');
  await app.getByRole('button', { name: 'Insert a result' }).click();
  await app.getByRole('menuitem', { name: 'This row: Customer' }).click();
  await expect(app.getByRole('textbox', { name: 'Message' })).toHaveValue('[[row.Customer]]');
  await app.getByRole('textbox', { name: 'Message' }).fill('[[row.Customer]] still owes [[row.Amount]].');
  await look(app, 'found-rows-step');
  await app.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(app.getByRole('button', { name: 'Save', exact: true })).toBeDisabled();

  await app.goto(to('/approvals', app));
  const review = app.getByLabel('Approval of Open invoices');
  await expect(review.getByText('For each one found by “Read the invoices”, 50 at most: [[row.Customer]] still owes [[row.Amount]].')).toBeVisible();
  await look(app, 'found-rows-approval');
  await review.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(review).toHaveCount(0);
  const { run } = await send<{ run: string }>(app, 'POST', `apps/${made.id}/run`);
  await expect.poll(async () => (await send<Ran>(app, 'GET', `runs/${run}`)).state).toBe('Completed');
  expect((await send<Ran>(app, 'GET', `runs/${run}`)).steps[2]?.rows.map((r) => r.title)).toEqual(['North Bakery', 'Hill Garage', 'River Books']);
});

test('the report shows each row, and trying again does only the failed one', async ({ app, studio }) => {
  const folder = join(studio.work, 'Reports');
  mkdirSync(folder);
  writeFileSync(join(folder, 'April.csv'), 'Region,Total\nNorth,10\n');
  writeFileSync(join(folder, 'May.csv'), 'Region,Sum\nNorth,12\n');
  writeFileSync(join(folder, 'June.csv'), 'Region,Total\nNorth,9\n');
  const made = await send<Made>(app, 'POST', 'apps', define('Check the reports', [
    find(folder, '*.csv'), { id: 'check', capability: 'files.check_table', title: 'Check each report', params: { columns: 'Region, Total' }, after: ['find'], over: 'find', most: 20 },
  ], { on_failure: 'continue' }));
  const run = await start(app, made);
  await expect.poll(async () => (await send<Ran>(app, 'GET', `runs/${run}`)).state).toBe('Needs attention');
  await app.goto(to(`/activity/${run}`, app));
  await expect(app.getByText('“Check each report” did not work for 1 of 3. May.csv: Not valid.', { exact: false })).toBeVisible();
  await app.getByRole('button', { name: 'Check each report, 3 rows' }).click();
  await expect(app.getByText('3 rows, 2 worked, 1 with a problem')).toBeVisible();
  const rows = app.getByRole('table', { name: 'Rows of Check each report' }).getByRole('row');
  await expect(rows.first()).toContainText('May.csv');
  await expect(rows.first()).toContainText('missing Total');
  await look(app, 'found-rows-run');
  writeFileSync(join(folder, 'May.csv'), 'Region,Total\nNorth,12\n');
  await app.getByRole('button', { name: 'Try again what did not work' }).click();
  await expect(app).not.toHaveURL(new RegExp(run));
  // The list beside it shows “Completed” of other runs as well, so the run itself is asked.
  const second = app.url().split('/').pop();
  await expect.poll(async () => (await send<Ran>(app, 'GET', `runs/${second}`)).state).toBe('Completed');
  await expect(app.getByText('Completed').first()).toBeVisible();
  const again = await send<Ran>(app, 'GET', `runs/${second}`);
  expect(again.steps[1]?.rows.filter((r) => !r.detail.startsWith('Done in the earlier run.')).map((r) => r.title)).toEqual(['May.csv']);
});

test('after the worker was lost, only the row at work is asked about', async ({ app, studio }) => {
  const folder = join(studio.work, 'Letters');
  mkdirSync(folder);
  for (const [n, name] of ['Ash', 'Birch', 'Cedar'].entries()) writeFileSync(join(folder, `${name}.txt`), 'x'.repeat(30 - n));
  const made = await send<Made>(app, 'POST', 'apps', define('Send the letters', [
    find(folder, '*.txt'), { id: 'ask', capability: 'person.approve', title: 'Ask about each letter', params: { text: 'Send [[row.name]]?' }, after: ['find'], over: 'find', most: 5 },
  ]));
  const run = await start(app, made);
  const questions = async () => (await send<{ questions: { text: string }[] }>(app, 'GET', 'approvals')).questions.map((q) => q.text);
  await expect.poll(questions).toEqual(['Send Ash.txt?']);
  await app.goto(to('/approvals', app));
  await app.getByRole('button', { name: 'Agree', exact: true }).click();
  await expect.poll(questions).toEqual(['Send Birch.txt?']);
  // The worker of this test only. Its guard starts another one, which finds the run open.
  process.kill((JSON.parse(readFileSync(join(studio.home, 'agent.json'), 'utf8')) as { pid: number }).pid);
  await expect.poll(async () => (await send<Ran>(app, 'GET', `runs/${run}`)).state, { timeout: 45_000 }).toBe('Unknown');
  await app.goto(to(`/activity/${run}`, app));
  await expect(app.getByText('Did “Ask about each letter: Birch.txt” take effect?', { exact: false })).toBeVisible();
  await expect(app.getByRole('button', { name: 'Yes, it did' })).toHaveCount(1);
  await app.getByRole('button', { name: 'Ask about each letter, 3 rows' }).click();
  await look(app, 'found-rows-unknown');
  await app.getByRole('button', { name: 'No, it did not' }).click();
  await app.getByRole('button', { name: 'Try again what did not work' }).click();
  await expect.poll(questions).toEqual(['Send Birch.txt?']);
});
