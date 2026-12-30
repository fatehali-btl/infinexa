/** Apps that keep records, used like a person does. The definitions come from tests/data_apps.py, written as a model would write them. */
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import AxeBuilder from '@axe-core/playwright';
import type { Page } from '@playwright/test';
import { picture, shots } from './pictures';
import { expect, python, test } from './server';

const project = resolve(import.meta.dirname, '../..');
const [leave, halfDays, stock] = JSON.parse(execFileSync(python, ['-c', 'import sys, json; sys.path.insert(0, "tests"); import data_apps as d; print(json.dumps([d.leave(), d.with_half_days(d.leave()), d.inventory()]))'],
  { cwd: project, encoding: 'utf8', windowsHide: true })) as [object, object, object];

const send = (app: Page, method: string, path: string, body: object) => app.evaluate(async ([m, p, b]) => {
  const answer = await fetch(`/api/${p}`, { method: m as string, headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(b) });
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

/** Files with names in several writings are added, downloaded and deleted. */
async function files(app: Page) {
  const table = app.getByRole('table', { name: 'Leave requests' });
  await table.getByRole('button', { name: 'Files', exact: true }).click();
  const dialog = app.getByRole('dialog', { name: /^Files of/ });
  await expect(dialog).toContainText('No files yet.');
  const content = Buffer.from('%PDF-1.7\nnote');
  const add = (name: string, buffer = content) => dialog.locator('input[type=file]').setInputFiles({ name, mimeType: 'application/pdf', buffer });
  await add('setup.exe');
  await expect(dialog).toContainText('This kind of file cannot be added.');
  const names = ['डॉक्टर की पर्ची.pdf', '医師の診断書.pdf', 'تقرير الطبيب.pdf'];
  for (const [n, name] of names.entries()) {
    await add(name);
    await expect(dialog.getByRole('listitem')).toHaveCount(n + 1);
  }
  const [saved] = await Promise.all([app.waitForEvent('download'), dialog.getByRole('link', { name: `Download ${names[1]}` }).click()]);
  expect(saved.suggestedFilename()).toBe(names[1]);
  await dialog.getByRole('button', { name: `Delete ${names[2]}` }).click();
  await app.getByRole('dialog', { name: 'Delete this file?' }).getByRole('button', { name: 'Delete', exact: true }).click();
  await expect(dialog.getByRole('listitem')).toHaveCount(2);
  // The focus stays in the dialog when the file that had it is gone.
  await expect(dialog.getByRole('button', { name: 'Add file' })).toBeFocused();
  await app.waitForTimeout(350);
  await picture(app, 'interactions', 'records-files-light');
  const found = await new AxeBuilder({ page: app }).exclude('[data-tabster-dummy]').withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
  expect(found.violations.map((v) => `files ${v.id} ${v.nodes[0]?.target.join(' ')}`)).toEqual([]);
  // The keyboard is back where it was, although the number on the button changed.
  const opener = table.getByRole('button', { name: 'Files (2)' });
  await dialog.getByRole('button', { name: 'Close', exact: true }).click();
  await expect(app.getByRole('dialog')).toHaveCount(0);
  await expect(opener).toBeFocused();
  await app.keyboard.press('Enter');
  await expect(dialog.getByRole('listitem')).toHaveCount(2);
  await app.keyboard.press('Escape');
  await expect(app.getByRole('dialog')).toHaveCount(0);
  await expect(opener).toBeFocused();
  await opener.click();
  await app.setViewportSize({ width: 375, height: 780 });
  await app.waitForTimeout(350);
  await picture(app, 'mobile/light', 'records-files');
  expect(await dialog.evaluate((d) => d.scrollWidth - d.clientWidth)).toBeLessThanOrEqual(1);
  await app.setViewportSize({ width: 1360, height: 860 });
  await dialog.getByRole('button', { name: 'Close', exact: true }).click();
  await expect(app.getByRole('dialog')).toHaveCount(0);
}

async function look(app: Page, name: string, tab: string) {
  if (!shots) return;
  for (const theme of ['light', 'dark'] as const) {
    await send(app, 'PUT', 'preferences/appearance.theme', { value: theme });
    await app.reload();
    await app.getByRole('main').getByRole('heading').first().waitFor();
    if (tab) await open(app, tab);
    await app.waitForTimeout(600);
    await picture(app, `desktop/${theme}`, name);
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
  await files(app);
  await table.getByRole('button', { name: 'Approve' }).click();
  await expect(table).toContainText('Approved');
  await look(app, 'records-table', 'Leave requests');
  // Decided records keep their files, and they can no longer be changed.
  await table.getByRole('button', { name: 'Files (2)' }).click();
  await expect(app.getByRole('dialog').getByRole('button', { name: 'Add file' })).toHaveCount(0);
  await expect(app.getByRole('dialog').getByRole('button', { name: /^Delete/ })).toHaveCount(0);
  await app.getByRole('dialog').getByRole('button', { name: 'Close', exact: true }).click();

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
  await picture(app, 'interactions', 'records-form-light');
  await form.getByRole('button', { name: 'Save' }).click();
  await expect(form).toHaveCount(0);
  await table.getByRole('button', { name: 'Approve' }).click();
  await open(app, 'Reports');
  await app.getByRole('combobox', { name: 'Report' }).selectOption({ label: 'Days of leave by department' });
  await expect(app.getByRole('table', { name: 'Report' })).toContainText('1.5');
  await picture(app, 'interactions', 'records-report-light');

  for (const name of ['Overview', 'Leave requests', 'Access']) {
    await open(app, name);
    await app.waitForTimeout(400);
    const result = await new AxeBuilder({ page: app }).exclude('[data-tabster-dummy]').withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
    expect(result.violations.map((v) => `${name} ${v.id} ${v.nodes[0]?.target.join(' ')}`)).toEqual([]);
  }
  await app.setViewportSize({ width: 375, height: 780 });
  await open(app, 'Leave requests');
  expect(await app.evaluate(() => { const main = document.querySelector('main'); return main ? main.scrollWidth - main.clientWidth : 0; })).toBeLessThanOrEqual(1);
  // On a phone a record is a card, and all that can be done with it is on the screen.
  const card = app.getByRole('group', { name: /Asha/ }).first();
  await expect(card).toContainText('Annual');
  await card.getByRole('button', { name: /^More for/ }).click();
  await expect(app.getByRole('menuitem')).toHaveText(['Ask Infinexa AI about this', 'History', 'Delete']);
  for (const one of await app.getByRole('menuitem').all()) await expect(one).toBeInViewport();
  await app.waitForTimeout(350);
  await picture(app, 'interactions', 'records-phone-menu-light');
  await app.keyboard.press('Escape');
  await expect(app.getByRole('menu')).toHaveCount(0);
  await picture(app, 'mobile/light', 'records-table');
  const found = await new AxeBuilder({ page: app }).exclude('[data-tabster-dummy]').withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
  expect(found.violations.map((v) => `phone ${v.id} ${v.nodes[0]?.target.join(' ')}`)).toEqual([]);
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
  const moved = app.getByRole('table', { name: 'Movements' });
  await expect(moved).toContainText('Out');
  // A column says to everybody how it is sorted.
  await moved.getByRole('columnheader', { name: 'Quantity' }).getByRole('button').click();
  await expect(moved.getByRole('columnheader', { name: 'Quantity' })).toHaveAttribute('aria-sort', 'ascending');
  // The focus stays there, so the same key turns the order round.
  await app.waitForLoadState('networkidle');
  await app.keyboard.press('Enter');
  await expect(moved.getByRole('columnheader', { name: 'Quantity' })).toHaveAttribute('aria-sort', 'descending');
  await moved.getByRole('button', { name: 'Delete' }).click();
  await expect(app.getByRole('dialog')).toContainText('Delete this movement?');
  await app.waitForTimeout(350);
  await picture(app, 'interactions', 'records-delete-light');
  await app.getByRole('dialog').getByRole('button', { name: 'Cancel' }).click();
  await expect(moved).toContainText('Out');
});

test('the assistant is asked about a record, says what changed, and keeps what was not sent', async ({ app }) => {
  await send(app, 'PUT', 'preferences/appearance.theme', { value: 'system' });
  const made = await send(app, 'POST', 'apps', { definition: stock, values: {} });
  await app.goto(new URL(`/apps/${made.body.id}`, app.url()).href);
  await open(app, 'Items');
  await add(app, 'item', { Name: 'Stapler', 'Opening stock': '7' });
  const row = app.getByRole('row', { name: /Stapler/ });
  await row.getByRole('button', { name: 'Ask Infinexa AI about this' }).click();
  const panel = app.getByRole('complementary', { name: 'Infinexa AI' });
  await expect(panel.getByText('It sees: Item “Stapler”')).toBeVisible();
  await panel.getByRole('button', { name: 'What is the status of this?' }).click();
  await expect(panel.getByText('Opening stock: 7')).toBeVisible();
  // What would be sent is shown before, with the record that is chosen now.
  await panel.getByRole('button', { name: 'What it knows here' }).click();
  await expect(app.getByRole('dialog')).toContainText('Stapler');
  await app.waitForTimeout(400);
  await picture(app, 'interactions', 'assistant-record-known-light');
  await app.getByRole('dialog').getByRole('button', { name: 'Close' }).click();
  for (const theme of ['dark', 'light'] as const) {
    await app.emulateMedia({ colorScheme: theme });
    await app.waitForTimeout(500);
    await picture(app, 'interactions', `assistant-record-${theme}`);
    const result = await new AxeBuilder({ page: app }).exclude('[data-tabster-dummy]').withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
    expect(result.violations.map((v) => `${theme} ${v.id} ${v.nodes[0]?.target.join(' ')}`)).toEqual([]);
  }
  await panel.getByRole('button', { name: 'Stop asking about this record' }).click();
  await expect(panel.getByText('It sees: Item')).toHaveCount(0);
  await expect(row.getByRole('button', { name: 'Ask Infinexa AI about this' })).toHaveAttribute('aria-pressed', 'false');

  expect((await send(app, 'PATCH', `apps/${made.body.id}`, { name: 'Office stock' })).status).toBe(200);
  const box = panel.getByLabel('Message to Infinexa AI');
  await box.fill('Show me what changed');
  await app.keyboard.press('Enter');
  await expect(panel.getByText('→ Office stock')).toBeVisible();
  await picture(app, 'interactions', 'assistant-changes-light');
  // What was typed beside a page is there after the page was loaded again.
  await box.fill('Not sent yet');
  await app.reload();
  await app.getByRole('main').getByRole('heading').first().waitFor();
  await app.keyboard.press('Alt+A');
  await expect(box).toHaveValue('Not sent yet');
  // On a phone the panel lies over the page, and a record is chosen there as well.
  await app.setViewportSize({ width: 375, height: 780 });
  await panel.getByRole('button', { name: 'Close', exact: true }).click();
  await open(app, 'Items');
  await app.getByRole('button', { name: 'More for Stapler' }).click();
  await app.getByRole('menuitem', { name: 'Ask Infinexa AI about this' }).click();
  await expect(panel.getByText('It sees: Item “Stapler”')).toBeVisible();
  await app.waitForTimeout(400);
  await picture(app, 'mobile/light', 'assistant-record');
  // The chosen one is marked, and can be put aside where it was chosen.
  await panel.getByRole('button', { name: 'Close', exact: true }).click();
  await expect(app.getByRole('group', { name: 'Stapler' })).toHaveAttribute('aria-current', 'true');
  await app.getByRole('button', { name: 'More for Stapler' }).click();
  await app.getByRole('menuitem', { name: 'Stop asking about this record' }).click();
  await expect(app.getByRole('group', { name: 'Stapler' })).not.toHaveAttribute('aria-current', 'true');
});
