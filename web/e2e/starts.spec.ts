/** An app that starts when a record of another app reaches a state: chosen by hand, approved, and started once with the values of the record. */
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import AxeBuilder from '@axe-core/playwright';
import type { Page } from '@playwright/test';
import { picture } from './pictures';
import { expect, python, test } from './server';

const project = resolve(import.meta.dirname, '../..');
const leave = JSON.parse(execFileSync(python, ['-c', 'import sys, json; sys.path.insert(0, "tests"); import data_apps as d; print(json.dumps(d.leave()))'], { cwd: project, encoding: 'utf8', windowsHide: true })) as object;
const to = (path: string, app: Page) => new URL(path, app.url()).href;
const send = <T>(app: Page, method: string, path: string, body: object = {}) => app.evaluate(async ([m, p, b]) => {
  const r = await fetch(`/api/${p}`, { method: m, headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: m === 'GET' ? undefined : b });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}, [method, path, JSON.stringify(body)] as const) as Promise<T>;
interface Made { id: string; version: number }
interface Ran { id: string; reason: string }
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

test('an approved request starts another app once, with its values', async ({ app }) => {
  await send(app, 'PUT', 'preferences/appearance.theme', { value: 'system' });
  const source = await send<Made>(app, 'POST', 'apps', { definition: leave, values: {}, note: '' });
  const add = async (kind: string, values: object) => (await send<{ id: string }>(app, 'POST', `apps/${source.id}/data/${kind}`, { values })).id;
  const type = await add('leave_type', { name: 'Annual', per_year: 12 });
  const employee = await add('employee', { name: 'Asha' });
  const day = `${new Date().getFullYear()}-03-0${1 + ((8 - new Date(Date.UTC(new Date().getFullYear(), 2, 1)).getUTCDay()) % 7)}`;
  await add('request', { employee, type, start: day, end: day });

  const made = await send<Made>(app, 'POST', 'apps', { definition: { name: 'Tell the team', steps: [{ id: 'tell', capability: 'notify.show', params: { text: 'Hello' } }] }, values: {}, note: '' });
  await app.goto(to(`/apps/${made.id}`, app));
  await app.getByRole('button', { name: 'Technical view' }).click();
  await app.getByLabel('How it starts').selectOption('When something happens to a record');
  await app.getByLabel('What starts it').selectOption('Leave request');
  await app.getByLabel('When', { exact: true }).selectOption('It reaches “Approved”');
  await app.getByRole('button', { name: 'Only for some records' }).click();
  await app.getByLabel('Field of condition 1').selectOption('Days');
  await app.getByLabel('Comparison of condition 1').selectOption('is at least');
  await app.getByRole('combobox', { name: 'Value of condition 1' }).fill('1');
  await app.getByLabel('Comparison of condition 1').focus();
  await expect(app.getByRole('combobox', { name: 'Value of condition 1' })).toHaveValue('1');
  await look(app, 'record-start');
  await app.getByLabel('Step', { exact: true }).selectOption('tell');
  await app.getByLabel('Runs for').selectOption('the record that starts the app');
  await expect(app.getByLabel('At most')).toHaveCount(0);
  await app.getByRole('button', { name: 'Insert a result' }).click();
  await look(app, 'record-start-values');
  await app.getByRole('menuitem', { name: 'The record: Employee', exact: true }).click();
  const message = app.getByRole('textbox', { name: 'Message' });
  await expect(message).toHaveValue('Hello[[row.employee]]');
  await message.fill('[[row.employee]] is away on [[row.start]].');
  await app.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(app.getByRole('button', { name: 'Save', exact: true })).toBeDisabled();

  await app.goto(to('/approvals', app));
  const review = app.getByLabel('Approval of Tell the team');
  await expect(review.getByText('When this happens: Leave request is “Approved” in Leave management, only if “Days” is at least 1')).toBeVisible();
  await expect(review.getByText('With the record that starts it: [[row.employee]] is away on [[row.start]].')).toBeVisible();
  await look(app, 'record-start-approval');
  await review.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(review).toHaveCount(0);

  // Somebody decides in the other app, and this one follows.
  await app.goto(to(`/apps/${source.id}`, app));
  await app.getByRole('tab', { name: 'Leave requests', exact: true }).click();
  await app.getByRole('table', { name: 'Leave requests' }).getByRole('button', { name: 'Approve' }).click();
  await expect(app.getByRole('table', { name: 'Leave requests' })).toContainText('Approved');
  let runs: Ran[] = [];
  await expect.poll(async () => (runs = await send<Ran[]>(app, 'GET', `apps/${made.id}/runs`)).length, { timeout: 30_000 }).toBe(1);
  await app.goto(to(`/activity/${runs[0]?.id}`, app));
  await app.getByRole('button', { name: 'Notify me, 1 row' }).click();
  await expect(app.getByText(`Asha is away on ${day}.`).first()).toBeVisible();
  await expect(app.getByText('Leave request is “Approved” in Leave management, only if “Days” is at least 1').first()).toBeVisible();
  await look(app, 'record-start-run');
  await app.waitForTimeout(2500);
  expect(await send<Ran[]>(app, 'GET', `apps/${made.id}/runs`)).toHaveLength(1);
});

test('on a narrow screen the choice fits', async ({ app }) => {
  await app.setViewportSize({ width: 390, height: 844 });
  await send(app, 'POST', 'apps', { definition: leave, values: {}, note: '' });
  const made = await send<Made>(app, 'POST', 'apps', { definition: { name: 'Tell the team', steps: [{ id: 'tell', capability: 'notify.show', params: { text: 'Hello' } }] }, values: {}, note: '' });
  await app.goto(to(`/apps/${made.id}`, app));
  await app.getByRole('button', { name: 'More for this app' }).click();
  await app.getByRole('menuitem', { name: 'Go to the technical view' }).click();
  await app.getByLabel('How it starts').selectOption('When something happens to a record');
  await app.getByLabel('What starts it').scrollIntoViewIfNeeded();
  await app.getByLabel('What starts it').selectOption('Leave request');
  await app.getByLabel('When', { exact: true }).selectOption('It begins to meet a condition');
  await app.getByRole('button', { name: 'Add a condition' }).click();
  await app.getByLabel('Field of condition 1').selectOption('Status');
  await app.getByLabel('Value of condition 1').selectOption('Waiting');
  await app.getByRole('button', { name: 'And', exact: true }).scrollIntoViewIfNeeded();
  expect(await app.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await picture(app, 'mobile/light', 'record-start');
});

test('a branch that is not known yet can be typed and stays', async ({ app }) => {
  const made = await send<Made>(app, 'POST', 'apps', { definition: { name: 'Watch a branch', steps: [{ id: 'tell', capability: 'notify.show', params: { text: 'Hello' } }] }, values: {}, note: '' });
  await app.goto(to(`/apps/${made.id}`, app));
  await app.getByRole('button', { name: 'Technical view' }).click();
  await app.getByLabel('How it starts').selectOption('After a new commit');
  const branch = app.getByRole('combobox', { name: /branch/i });
  await branch.fill('release/7');
  await app.getByLabel('How it starts').focus();
  await expect(branch).toHaveValue('release/7');
});
