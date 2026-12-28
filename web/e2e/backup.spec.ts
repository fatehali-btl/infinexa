/** A backup of another data folder is put back into this empty one, over a real end and start of the program with its background process. */
import { execFileSync } from 'node:child_process';
import { statSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import AxeBuilder from '@axe-core/playwright';
import type { Page } from '@playwright/test';
import { picture } from './pictures';
import { expect, python, test } from './server';

const to = (path: string, url: string) => new URL(path, url).href;
// Another computer, as far as this one can tell.
const OTHER = `
import sys
from pathlib import Path
from infinexa.app.services import Services
from infinexa.app.studio import Studio
from infinexa.domain.apps import App
from infinexa.domain.roles import Role
from infinexa.kernel.vault import MemoryVault
from infinexa.persistence import backups
from infinexa.persistence.people import People
root = Path(sys.argv[1])
services = Services(root, MemoryVault())
studio = Studio(services)
for name, text in (('Morning greeting', 'Good morning'), ('Evening greeting', 'Good night')):
    made = studio.save('personal', App.model_validate({'name': name, 'steps': [{'id': 'say', 'capability': 'notify.show', 'params': {'text': text}}]}), {}, 'You')
    services.approve(services.review(made.workflow))
services.conversations.create('Ideas for the office', 'owner')
People(services.database).add('Rita Example', 'a very long password', 'personal', Role.VIEWER)
backups.make(root, Path(sys.argv[2]))
`;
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

test('a backup is looked at, put back at the next start, and then waits for approvals', async ({ app, studio }) => {
  test.setTimeout(120_000);
  const file = join(studio.work, 'backup.zip');
  execFileSync(python, ['-c', OTHER, join(studio.work, 'other'), file], { env: { ...process.env, PYTHONPATH: resolve(import.meta.dirname, '../../src') }, windowsHide: true });
  await app.evaluate(async () => fetch('/api/preferences/appearance.theme', { method: 'PUT', headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: JSON.stringify({ value: 'system' }) }));
  await app.goto(to('/settings?group=System', app.url()));
  await expect(app.getByRole('button', { name: 'Choose a backup' })).toBeEnabled();
  await look(app, 'backup');
  // Something else is refused in words, and nothing is kept of it.
  const wrong = join(studio.work, 'wrong.zip');
  writeFileSync(wrong, 'Not a backup');
  await app.getByLabel('Backup file').setInputFiles(wrong);
  await expect(app.getByText('This file is damaged, or it is no backup.')).toBeVisible();
  await expect(app.getByRole('dialog')).toHaveCount(0);
  // The way out of the question.
  await app.getByLabel('Backup file').setInputFiles(file);
  await expect(app.getByRole('dialog').getByText('2 apps, 1 chat, 1 other person', { exact: false })).toBeVisible();
  await app.getByRole('dialog').getByRole('button', { name: 'Cancel' }).click();
  await expect(app.getByRole('dialog')).toHaveCount(0);
  await app.getByLabel('Backup file').setInputFiles(file);
  await expect(app.getByRole('dialog')).toBeVisible();
  await look(app, 'backup-question');
  await app.getByRole('button', { name: 'Put it back and end' }).click();
  await expect(app.getByRole('button', { name: 'Try again' })).toBeVisible();
  await look(app, 'backup-ended');
  await expect.poll(async () => fetch(studio.address).then(() => 'there', () => 'gone'), { timeout: 20_000 }).toBe('gone');

  await studio.again();
  await app.goto(studio.address);
  await app.goto(to('/approvals', studio.address));
  await expect(app.getByLabel('Approval of Morning greeting')).toBeVisible();
  await expect(app.getByLabel('Approval of Evening greeting')).toBeVisible();
  await look(app, 'backup-approvals');
  // The background process works with the data that came back.
  await app.getByLabel('Approval of Morning greeting').getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(app.getByLabel('Approval of Morning greeting')).toHaveCount(0);
  const state = await app.evaluate(async () => {
    const send = async (path: string, method = 'GET') => (await fetch(`/api/${path}`, { method, headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: method === 'GET' ? undefined : '{}' })).json();
    const made = (await send('apps') as { id: string; name: string }[]).find((a) => a.name === 'Morning greeting');
    const { run } = await send(`apps/${made?.id}/run`, 'POST') as { run: string };
    for (let n = 0; n < 100; n++) { const found = await send(`runs/${run}`) as { state: string; group: string }; if (found.group !== 'busy') return found.state; await new Promise((done) => setTimeout(done, 100)); }
    return 'busy';
  });
  expect(state).toBe('Completed');

  await app.goto(to('/settings?group=People', app.url()));
  await expect(app.getByText('Has no password, so cannot sign in')).toBeVisible();
  await look(app, 'backup-people');
  await app.getByRole('button', { name: 'New password' }).click();
  await app.getByRole('dialog').getByLabel('Password').fill('another long password');
  await app.getByRole('dialog').getByRole('button', { name: 'Set it' }).click();
  await expect(app.getByText('Has no password, so cannot sign in')).toHaveCount(0);

  await app.goto(to('/settings?group=System', app.url()));
  await expect(app.getByText('There are data here already.', { exact: false })).toBeVisible();
  const [saved] = await Promise.all([app.waitForEvent('download'), app.getByRole('button', { name: 'Make a backup' }).click()]);
  expect(saved.suggestedFilename()).toMatch(/^Infinexa-backup-\d{4}-\d\d-\d\d\.zip$/);
  expect(statSync(await saved.path()).size).toBeGreaterThan(2000);
});
