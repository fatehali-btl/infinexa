import { existsSync, mkdirSync, readdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { approve, ask, run, type } from './build';
import { expect, test } from './server';

test('a folder is copied', async ({ app, studio }) => {
  const from = join(studio.work, 'letters'); const to = join(studio.work, 'copies');
  mkdirSync(from); mkdirSync(to); writeFileSync(join(from, 'letter.txt'), 'hello');
  const draft = await ask(app, 'Copy my documents to a backup folder every day at 8 PM and show me a report');
  await type(draft, 'Folder', from); await type(draft, 'Where to keep copies', to);
  await approve(app, draft);
  await expect(app.getByText('Every day at 20:00').first()).toBeVisible();
  await expect(await run(app)).toContainText('Completed');
  expect(readdirSync(to, { recursive: true, encoding: 'utf8' }).length).toBeGreaterThan(0);
});

test('applications start', async ({ app }) => {
  test.skip(process.platform !== 'win32', 'The program is part of Windows.');
  const draft = await ask(app, 'Open my work applications every weekday at 9 AM.');
  await draft.getByRole('textbox', { name: 'Application, row 1' }).fill('C:\\Windows\\System32\\hostname.exe');
  await approve(app, draft);
  await expect(app.getByText('Every weekday at 09:00').first()).toBeVisible();
  await expect(await run(app)).toContainText('Completed');
});

test('a combination that no code names', async ({ app, studio }) => {
  const folder = join(studio.work, 'big'); mkdirSync(folder); writeFileSync(join(folder, 'large.bin'), Buffer.alloc(2_000_000)); writeFileSync(join(folder, 'small.txt'), 'x');
  const draft = await ask(app, 'Every Monday find files larger than 1 MB in a folder, write a list of the folder and notify me');
  const folders = draft.getByRole('textbox', { name: /^Folder/ });
  await expect(folders).toHaveCount(2);
  for (let n = 0; n < await folders.count(); n++) await folders.nth(n).fill(folder);
  await approve(app, draft);
  const results = await run(app);
  await expect(results.getByText('Completed')).toHaveCount(3);
  await results.getByRole('button', { name: /find/i }).first().click();
  await expect(results).toContainText('large.bin');
  await expect(results).not.toContainText('small.txt');
  expect(existsSync(folder)).toBe(true);
});

test('what is not possible is said', async ({ app }) => {
  await app.goto(new URL('/chat', app.url()).href);
  await app.getByLabel('Message', { exact: true }).fill('Book a flight to Paris');
  await app.keyboard.press('Enter');
  await expect(app.getByRole('button', { name: 'Answer again' })).toBeVisible();
  await expect(app.getByRole('region', { name: 'App from this chat' })).toHaveCount(0);
});
