/** From a failed run to a proposed correction: the draft with its comparison, applied and approved by a person, and the honest answer where nothing is known. */
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import AxeBuilder from '@axe-core/playwright';
import type { Page } from '@playwright/test';
import { SlowModel } from './model';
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
/** An approved app that ran once and did not work. */
async function failed(app: Page, name: string, steps: object[]) {
  await send(app, 'PUT', 'preferences/appearance.theme', { value: 'system' });
  const made = await send<Made>(app, 'POST', 'apps', { definition: { name, steps }, values: {}, note: '' });
  await send(app, 'POST', `apps/${made.id}/approve`, { version: made.version });
  const { run } = await send<{ run: string }>(app, 'POST', `apps/${made.id}/run`);
  await expect.poll(async () => (await send<{ state: string }>(app, 'GET', `runs/${run}`)).state).toBe('Needs attention');
  await app.goto(to(`/activity/${run}`, app));
  return made;
}
function lists(folder: string, names: string[]) {
  mkdirSync(folder);
  for (const name of names) writeFileSync(join(folder, `${name}.csv`), 'Customer,Sum\nNorth Bakery,12\n');
  return { id: 'find', capability: 'files.find', title: 'Find the lists', params: { folder, pattern: '*.csv' } };
}

test('a limit that stopped a run is raised as a draft, compared, applied and approved', async ({ app, studio }) => {
  const made = await failed(app, 'Tell me about each list', [
    lists(join(studio.work, 'Lists'), ['April', 'May', 'June']),
    { id: 'tell', capability: 'notify.show', title: 'Name each list', params: { text: '[[row.name]] is there.' }, after: ['find'], over: 'find', most: 2 },
  ]);
  await look(app, 'correction-run');
  await app.getByRole('button', { name: 'Propose a correction' }).click();
  await expect(app).toHaveURL(/\/chat\/.+/);
  await expect(app.getByText('Changed step: Name each list (at most: 2 → 3 rows)')).toBeVisible();
  await expect(app.getByText('It needs your approval again.', { exact: false })).toBeVisible();
  await expect(app.getByText('Changes are not applied yet', { exact: false })).toBeVisible();
  expect((await send<Made>(app, 'GET', `apps/${made.id}`)).version).toBe(1);
  await look(app, 'correction-draft');
  await app.getByRole('button', { name: 'Apply changes' }).click();
  await expect.poll(async () => (await send<Made>(app, 'GET', `apps/${made.id}`)).state).toBe('review');
  await app.goto(to('/approvals', app));
  await expect(app.getByText('3 at most', { exact: false })).toBeVisible();
});

test('without a known cause nothing is changed, and a model can propose something', async ({ app, studio }) => {
  const find = lists(join(studio.work, 'Sales'), ['Sales']);
  const check = { id: 'check', capability: 'files.check_table', title: 'Check the columns', params: { columns: 'Customer, Total' }, after: ['find'], files_from: 'find' };
  const made = await failed(app, 'Check the sales list', [find, check]);
  const page = app.url();
  await app.getByRole('button', { name: 'Propose a correction' }).click();
  await expect(app.getByText('I changed nothing', { exact: false })).toBeVisible();
  await expect(app.getByText('missing Total', { exact: false }).first()).toBeVisible();
  await look(app, 'correction-none');
  const model = await SlowModel.start();
  try {
    const better = { name: 'Check the sales list', steps: [find, { ...check, params: { columns: 'Customer, Sum' } }] };
    model.plan = () => [{ text: `The list has a column **Sum** and none called Total, so the check looks for the wrong name.\n\n\`\`\`automation\n${JSON.stringify(better)}\n\`\`\`` }];
    await model.use(app, 'ollama');
    await app.goto(page);
    await app.getByRole('button', { name: 'Propose a correction' }).click();
    await expect(app.getByText('Customer, Total → Customer, Sum', { exact: false })).toBeVisible();
    expect(model.calls).toHaveLength(1);
    expect((await send<Made>(app, 'GET', `apps/${made.id}`)).version).toBe(1);
    await look(app, 'correction-model');
  } finally { await model.stop(); }
});
