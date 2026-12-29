/** A backup with a password: refused with a wrong one, opened with the right one, and one that stays on this computer. */
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { backupOfAnother, followSystem, look, to } from './another';
import { expect, test } from './server';

test('a backup with a password is opened, kept on this computer and deleted', async ({ app, studio }) => {
  test.setTimeout(120_000);
  const file = join(studio.work, 'backup.sealed');
  backupOfAnother(studio.work, file, 'a very long secret');
  await followSystem(app);
  await app.goto(to('/settings?group=System', app.url()));
  await app.getByLabel('Backup file').setInputFiles(file);
  const opens = app.getByLabel('Password of this backup');
  await opens.fill('something else here');
  await app.getByRole('button', { name: 'Open', exact: true }).click();
  // Refused in words, and it can be tried again without choosing the file once more.
  await expect(app.getByText('The password is not right', { exact: false })).toBeVisible();
  await expect(opens).toBeVisible();
  await look(app, 'backup-locked');
  await opens.fill('a very long secret');
  await app.getByRole('button', { name: 'Open', exact: true }).click();
  const question = app.getByRole('dialog');
  await expect(question.getByText('2 apps, 1 chat, 1 other person', { exact: false })).toBeVisible();
  await expect(question.getByText('with a password', { exact: false })).toBeVisible();
  await expect(question.getByText('What to know')).toBeVisible();
  await look(app, 'backup-opened');
  await expect(app.getByText('The password is not right', { exact: false })).toHaveCount(0);
  await question.getByRole('button', { name: 'Cancel' }).click();
  await expect(question).toHaveCount(0);

  // One that stays here.
  const keep = app.getByRole('button', { name: 'Keep one on this computer' });
  await app.getByRole('switch', { name: 'Protect it with a password' }).click();
  await expect(keep).toBeDisabled();
  await app.getByLabel('Password of the backup').fill('another long secret');
  await app.getByLabel('The same password again').fill('another long secreT');
  await expect(app.getByText('The two are not the same.')).toBeVisible();
  await expect(keep).toBeDisabled();
  await app.getByLabel('The same password again').fill('another long secret');
  await keep.click();
  const list = app.getByRole('list', { name: 'Kept backups' });
  await expect(list.getByRole('listitem')).toHaveCount(1);
  await expect(app.getByLabel('Password of the backup')).toHaveValue('');
  await app.getByRole('button', { name: 'Close message' }).last().click();
  await look(app, 'backup-kept');
  const [saved] = await Promise.all([app.waitForEvent('download'), list.getByRole('link', { name: /^Download the backup/ }).click()]);
  expect(readFileSync(await saved.path()).subarray(0, 23).toString()).toBe('infinexa-sealed-backup/');
  await list.getByRole('button', { name: /^Delete the backup/ }).click();
  await app.getByRole('dialog').getByRole('button', { name: 'Delete' }).click();
  await expect(list).toHaveCount(0);
});
