/** An app that runs another app: chosen by hand, approved with everything inside, followed into its run, and cleared up after the worker was lost. */
import { readFileSync } from 'node:fs';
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
const define = (name: string, steps: object[]) => ({ definition: { name, steps }, values: {}, note: '' });
const say = (id: string, text: string, more = {}) => ({ id, capability: 'notify.show', params: { text }, ...more });
async function agreed(app: Page, name: string, steps: object[]) {
  const made = await send<Made>(app, 'POST', 'apps', define(name, steps));
  return send<Made>(app, 'POST', `apps/${made.id}/approve`, { version: made.version });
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

test('an app is chosen as a step, approved with what it does, and its run can be opened', async ({ app }) => {
  await send(app, 'PUT', 'preferences/appearance.theme', { value: 'system' });
  await agreed(app, 'Tidy up', [say('one', 'The desk is clear.')]);
  const outer = await send<Made>(app, 'POST', 'apps', define('Monday morning', [say('hello', 'Good morning.')]));
  await app.goto(to(`/apps/${outer.id}`, app));
  await app.getByRole('button', { name: 'Technical view' }).click();
  await app.getByRole('button', { name: 'Add a step' }).click();
  const dialog = app.getByRole('dialog');
  await dialog.getByLabel('Search steps').fill('another app');
  await dialog.getByRole('button', { name: /^Run another app/ }).click();
  await expect(dialog).toHaveCount(0);
  await app.getByLabel('Step', { exact: true }).selectOption({ index: 2 });
  await app.getByRole('combobox', { name: 'Run another app: App to run' }).selectOption('Tidy up');
  await look(app, 'app-as-a-step');
  await app.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(app.getByRole('button', { name: 'Save', exact: true })).toBeDisabled();

  await app.goto(to('/approvals', app));
  const review = app.getByLabel('Approval of Monday morning');
  await expect(review.getByText('Runs another app')).toBeVisible();
  await expect(review.getByText('Tidy up: Notify me')).toBeVisible();
  await expect(review.getByText('The desk is clear.')).toBeVisible();
  await look(app, 'app-as-a-step-approval');
  await review.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(review).toHaveCount(0);

  const { run } = await send<{ run: string }>(app, 'POST', `apps/${outer.id}/run`);
  await expect.poll(async () => (await send<{ state: string }>(app, 'GET', `runs/${run}`)).state).toBe('Completed');
  await app.goto(to(`/activity/${run}`, app));
  await app.getByRole('button', { name: 'Run another app: Tidy up', exact: true }).click();
  await expect(app.getByText('Notify me: Completed')).toBeVisible();
  await look(app, 'app-as-a-step-run');
  await app.getByRole('button', { name: 'Open the run of Tidy up' }).click();
  await expect(app.getByText('Step of Monday morning', { exact: false }).first()).toBeVisible();
  await expect(app.getByRole('heading', { level: 1, name: 'Tidy up' })).toBeVisible();
});

test('a circle is refused in words', async ({ app }) => {
  const one = await agreed(app, 'First', [say('a', 'one')]);
  const two = await send<Made>(app, 'POST', 'apps', define('Second', [{ id: 'do', capability: 'app.run', params: { app: one.workflow_id } }]));
  await app.goto(to(`/apps/${one.id}`, app));
  await app.getByRole('button', { name: 'Technical view' }).click();
  await app.getByRole('button', { name: 'Add a step' }).click();
  await app.getByRole('dialog').getByLabel('Search steps').fill('another app');
  await app.getByRole('dialog').getByRole('button', { name: /^Run another app/ }).click();
  await app.getByLabel('Step', { exact: true }).selectOption({ index: 2 });
  await app.getByRole('combobox', { name: 'Run another app: App to run' }).selectOption('Second');
  await app.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(app.getByText('These apps would start each other for ever.')).toBeVisible();
  expect((await send<{ version: number }>(app, 'GET', `apps/${one.id}`)).version).toBe(1);
  expect(two.version).toBe(1);
});

test('after the worker was lost, one answer clears up both runs', async ({ app, studio }) => {
  const ask = { id: 'ask', capability: 'person.approve', params: { text: 'Send it?' }, timeout: 600 };
  const inner = await agreed(app, 'Send the report', [ask]);
  const outer = await agreed(app, 'End of the month', [{ id: 'do', capability: 'app.run', params: { app: inner.workflow_id }, timeout: 900 }]);
  const { run } = await send<{ run: string }>(app, 'POST', `apps/${outer.id}/run`);
  const state = async () => (await send<{ state: string }>(app, 'GET', `runs/${run}`)).state;
  await expect.poll(async () => (await send<{ questions: unknown[] }>(app, 'GET', 'approvals')).questions.length).toBe(1);
  // The worker of this test only. Its guard starts another one, which finds both runs open.
  process.kill((JSON.parse(readFileSync(join(studio.home, 'agent.json'), 'utf8')) as { pid: number }).pid);
  await expect.poll(state, { timeout: 45_000 }).toBe('Unknown');
  await app.goto(to(`/activity/${run}`, app));
  await expect(app.getByText('Nobody knows whether everything in “Send the report” took effect.', { exact: false })).toHaveCount(1);
  await expect(app.getByRole('button', { name: 'Yes, it did' })).toHaveCount(0);
  await look(app, 'app-as-a-step-unknown');
  await app.getByRole('button', { name: 'Open the run of Send the report' }).click();
  await app.getByRole('button', { name: 'Yes, it did' }).click();
  await expect.poll(state).toBe('Completed');
});
