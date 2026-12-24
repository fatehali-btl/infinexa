/** Apps that keep records, used like a person does. The definitions come from tests/data_apps.py, written as a model would write them. */
import { execFileSync } from 'node:child_process';
import { join, resolve } from 'node:path';
import AxeBuilder from '@axe-core/playwright';
import type { Page } from '@playwright/test';
import { expect, python, test } from './server';

const project = resolve(import.meta.dirname, '../..');
const shot = process.env.SHOTS;
const [leave, halfDays, stock] = JSON.parse(execFileSync(python, ['-c', 'import sys, json; sys.path.insert(0, "tests"); import data_apps as d; print(json.dumps([d.leave(), d.with_half_days(d.leave()), d.inventory()]))'],
  { cwd: project, encoding: 'utf8', windowsHide: true })) as [object, object, object];

const send = (app: Page, method: string, path: string, body: object) => app.evaluate(async ([m, p, b]) => {
  const answer = await fetch(`/api/${p}`, { method: m as string, headers: { 'X-AutoPilot': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(b) });
  return { status: answer.status, body: (await answer.json()) as { id: string; message?: string } };
}, [method, path, body] as const);

async function add(app: Page, what: string, fields: Record<string, string>, choose: Record<string, string> = {}) {
  await app.getByRole('button', { name: `New ${what}` }).click();
  const form = app.getByRole('dialog');
  for (const [label, value] of Object.entries(fields)) await form.getByLabel(label).fill(value);
  for (const [label, value] of Object.entries(choose)) await form.getByLabel(label).selectOption({ label: value });
  await form.getByRole('button', { name: 'Save' }).click();
  await expect(form).toHaveCount(0);
}

const open = (app: Page, name: string) => app.getByRole('tab', { name, exact: true }).click();
/** The first Monday of March of this year. */
const monday = () => { const d = new Date(Date.UTC(new Date().getFullYear(), 2, 1)); d.setUTCDate(1 + ((8 - d.getUTCDay()) % 7)); return d.toISOString().slice(0, 10); };

async function look(app: Page, name: string, tab: string) {
  if (!shot) return;
  for (const theme of ['light', 'dark']) {
    await send(app, 'PUT', 'preferences/appearance.theme', { value: theme });
    await app.reload();
    await app.getByRole('main').getByRole('heading').first().waitFor();
    if (tab) await open(app, tab);
    await app.waitForTimeout(600);
    await app.screenshot({ path: join(shot, `${name}-${theme}.png`) });
  }
  await send(app, 'PUT', 'preferences/appearance.theme', { value: 'light' });
  await app.reload();
  await open(app, tab);
}

test('leave is entered, approved and reported, and half days are added', async ({ app }) => {
  const made = await send(app, 'POST', 'apps', { definition: leave, values: {} });
  expect(made.status, made.body.message).toBe(200);
  await app.goto(new URL(`/apps/${made.body.id}`, app.url()).href);
  await expect(app.getByRole('button', { name: 'Run now' })).toHaveCount(0);

  await open(app, 'Departments');
  await add(app, 'department', { Name: 'Sales' });
  await open(app, 'Employees');
  await add(app, 'employee', { Name: 'Asha' }, { Department: 'Sales' });
  await open(app, 'Leave types');
  await add(app, 'leave type', { Name: 'Annual', 'Days each year': '6' });
  await open(app, 'Leave requests');
  await add(app, 'leave request', { 'First day': monday(), 'Last day': monday() }, { Employee: 'Asha', 'Leave type': 'Annual' });
  const table = app.getByRole('table', { name: 'Leave requests' });
  await expect(table).toContainText('Waiting');
  await table.getByRole('button', { name: 'Approve' }).click();
  await expect(table).toContainText('Approved');
  await look(app, 'records-table', 'Leave requests');

  await open(app, 'Overview');
  await expect(app.getByRole('table', { name: 'Leave balance' })).toContainText('Asha');
  await expect(app.getByRole('table', { name: 'Leave balance' }).getByRole('cell').last()).toHaveText('5');
  await look(app, 'records-overview', 'Overview');

  const changed = await send(app, 'PUT', `apps/${made.body.id}`, { definition: halfDays, values: {} });
  expect(changed.status, changed.body.message).toBe(200);
  await app.reload();
  await open(app, 'Leave requests');
  await expect(table).toContainText('Approved');
  await app.getByRole('button', { name: 'New leave request' }).click();
  const form = app.getByRole('dialog');
  const april = monday().replace('-03-', '-04-');
  await form.getByLabel('Employee').selectOption({ label: 'Asha' });
  await form.getByLabel('Leave type').selectOption({ label: 'Annual' });
  await form.getByLabel('First day').fill(april);
  await form.getByLabel('Last day').fill(april);
  await form.getByRole('checkbox', { name: 'Half day' }).check();
  if (shot) await app.screenshot({ path: join(shot, 'records-form.png') });
  await form.getByRole('button', { name: 'Save' }).click();
  await expect(form).toHaveCount(0);
  await table.getByRole('button', { name: 'Approve' }).click();
  await open(app, 'Reports');
  await app.getByRole('combobox', { name: 'Report' }).selectOption({ label: 'Days of leave by department' });
  await expect(app.getByRole('table', { name: 'Report' })).toContainText('1.5');
  if (shot) await app.screenshot({ path: join(shot, 'records-report.png') });

  for (const name of ['Overview', 'Leave requests', 'Access']) {
    await open(app, name);
    await app.waitForTimeout(400);
    const result = await new AxeBuilder({ page: app }).exclude('[data-tabster-dummy]').withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
    expect(result.violations.map((v) => `${name} ${v.id} ${v.nodes[0]?.target.join(' ')}`)).toEqual([]);
  }
  await app.setViewportSize({ width: 375, height: 780 });
  await open(app, 'Leave requests');
  expect(await app.evaluate(() => { const main = document.querySelector('main'); return main ? main.scrollWidth - main.clientWidth : 0; })).toBeLessThanOrEqual(1);
  if (shot) await app.screenshot({ path: join(shot, 'records-phone.png') });
});

test('a refusal is shown in the form, and stock stays right', async ({ app }) => {
  const made = await send(app, 'POST', 'apps', { definition: stock, values: {} });
  await app.goto(new URL(`/apps/${made.body.id}`, app.url()).href);
  await open(app, 'Items');
  await add(app, 'item', { Name: 'Pen', 'Opening stock': '5' });
  await open(app, 'Movements');
  await app.getByRole('button', { name: 'New movement' }).click();
  const form = app.getByRole('dialog');
  await form.getByLabel('Item').selectOption({ label: 'Pen' });
  await form.getByLabel('In or out').selectOption({ label: 'Out' });
  await form.getByLabel('Quantity').fill('9');
  await form.getByLabel('Date').fill('2026-03-02');
  await form.getByRole('button', { name: 'Save' }).click();
  await expect(form).toContainText('5 left');
  await form.getByLabel('Quantity').fill('2');
  await form.getByRole('button', { name: 'Save' }).click();
  await expect(app.getByRole('table', { name: 'Movements' })).toContainText('Out');
});
