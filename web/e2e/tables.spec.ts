import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readdirSync, renameSync } from 'node:fs';
import { join } from 'node:path';
import { approve, ask, type } from './build';
import { expect, python, test } from './server';

test('an extension is offered, installed and used, and a workbook that arrives is split', async ({ app, studio }) => {
  const inbox = join(studio.work, 'inbox'); const out = join(studio.work, 'out');
  mkdirSync(inbox); mkdirSync(out);
  const words = 'When an Excel file arrives, remove duplicates and split the records by department.';
  await app.goto(new URL('/chat', app.url()).href);
  await app.getByLabel('Message', { exact: true }).fill(words);
  await app.keyboard.press('Enter');
  await app.getByRole('button', { name: 'Look at the extension' }).click();
  await app.getByRole('group', { name: 'Excel and CSV tools' }).or(app.getByLabel(/table|excel|csv/i)).first().getByRole('button', { name: 'Install' }).click();
  await expect(app.getByRole('dialog')).toContainText('It asks for');
  await app.getByRole('button', { name: 'Allow and install' }).click();
  await expect(app.getByRole('tab', { name: 'Installed (1)' })).toBeVisible();

  const draft = await ask(app, words);
  await type(draft, 'Folder to watch', inbox);
  await type(draft, 'Folder for the results', out);
  await approve(app, draft);
  const address = app.url();
  execFileSync(python, ['-c', `
import sys, openpyxl
b = openpyxl.Workbook(); s = b.active
for r in [['Name', 'Department'], ['Ann', 'Sales'], ['Ann', 'Sales'], ['Bo', 'Support'], ['Cy', 'Sales']]: s.append(r)
b.save(sys.argv[1])`, join(studio.work, 'people.xlsx')], { windowsHide: true });
  renameSync(join(studio.work, 'people.xlsx'), join(inbox, 'people.xlsx'));
  // Nobody presses a button: the file starts the run.
  await expect.poll(() => readdirSync(out, { recursive: true, encoding: 'utf8' }).filter((f) => /sales|support/i.test(f)).length, { timeout: 40_000 }).toBeGreaterThanOrEqual(2);
  await expect(app.getByRole('table', { name: 'Results' })).toContainText('Completed');
  expect(existsSync(join(inbox, 'people.xlsx'))).toBe(true);

  await app.goto(new URL('/extensions', address).href);
  await app.getByRole('switch', { name: /is on$/ }).click();
  await app.goto(address);
  await expect(app.getByText('Extension missing')).toBeVisible();
  await expect(app.getByRole('button', { name: 'Run now' })).toBeDisabled();
  await app.goto(new URL('/extensions', address).href);
  await app.getByRole('switch', { name: /is on$/ }).click();
  await app.goto(address);
  await expect(app.getByRole('button', { name: 'Run now' })).toBeEnabled();
});
