/** A project as the place where work happens: it knows its repositories, shows what starts next, decides for its apps and stays beside them. */

import { mkdirSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import AxeBuilder from '@axe-core/playwright';
import type { Page } from '@playwright/test';
import { approve } from './build';
import { picture } from './pictures';
import { expect, repository, test } from './server';

const to = (path: string, app: Page) => new URL(path, app.url()).href;
const send = <T>(app: Page, method: string, path: string, body: object = {}) => app.evaluate(async ([m, p, b]) => {
  const r = await fetch(`/api/${p}`, { method: m, headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: b });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}, [method, path, JSON.stringify(body)] as const) as Promise<T>;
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

test('one sentence in a project is enough, and the project stays beside what comes of it', async ({ app, studio }) => {
  await send(app, 'PUT', 'preferences/appearance.theme', { value: 'system' });
  const { id } = await send<{ id: string }>(app, 'POST', 'projects', { name: 'Web shop', description: 'The shop and its services' });
  for (const name of ['shop', 'payments']) await send(app, 'POST', `projects/${id}/items`, { kind: 'repository', name, value: repository(studio.work, name), more: {} });
  const old = join(studio.work, 'old');
  mkdirSync(old);
  await send(app, 'POST', `projects/${id}/items`, { kind: 'folder', name: 'Old exports', value: old });
  rmSync(old, { recursive: true });

  await app.goto(to(`/chat?project=${id}`, app));
  await app.getByLabel('Message', { exact: true }).fill('Reverse merge all my repositories every morning at 9.');
  await app.keyboard.press('Enter');
  const draft = app.getByRole('region', { name: 'App from this chat' });
  await expect(draft).toBeVisible();
  await expect(app.getByText('changes from “main” go into “feature”')).toContainText('In “payments” and “shop”');
  await look(app, 'project-sentence');
  await approve(app, draft);

  // The app is a page of the project.
  const side = app.getByRole('navigation', { name: 'Pages of the project' });
  await expect(side.getByRole('combobox', { name: 'Project' })).toHaveValue(id);
  await look(app, 'project-app');
  await app.getByRole('switch', { name: 'Start by itself' }).check();
  await side.getByRole('button', { name: 'Automations' }).click();
  const next = app.getByRole('list', { name: 'What starts next' }).getByRole('listitem');
  await expect(next).toHaveCount(1);
  await expect(next).toContainText(/(Today|Tomorrow), .*Reverse merge all repositories/);
  await look(app, 'project-automations');
  await app.setViewportSize({ width: 375, height: 812 });
  await app.waitForTimeout(350);
  await picture(app, 'mobile/light', 'project-automations');
  await app.setViewportSize({ width: 1440, height: 900 });

  await side.getByRole('button', { name: 'Resources' }).click();
  await expect(app.getByText('This folder is not there any more.')).toBeVisible();
  await look(app, 'project-resources');
  await side.getByRole('button', { name: 'Project settings' }).click();
  await app.getByLabel('Open an app in').selectOption('Technical view');
  await expect(app.getByText('Saved.')).toBeVisible();
  await look(app, 'project-settings');
  await side.getByRole('button', { name: 'Apps', exact: true }).click();
  await app.getByRole('main').getByRole('button', { name: 'Reverse merge all repositories' }).click();
  await expect(app.getByRole('button', { name: 'Technical view' })).toHaveAttribute('aria-pressed', 'true');
  await app.getByRole('button', { name: 'Back to the project' }).click();
  await expect(app).toHaveURL(new RegExp(`/projects/${id}\\?tab=apps`));
});
