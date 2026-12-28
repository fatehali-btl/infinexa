import { expect, test } from './server';

const to = (path: string, url: string) => new URL(path, url).href;
test('back and forward, all commands and the kept width of a panel', async ({ app }) => {
  const main = app.getByRole('navigation', { name: 'Main' });
  await expect(app.getByRole('button', { name: /^Back/ })).toBeDisabled();
  await main.getByRole('button', { name: 'My Apps' }).click();
  await main.getByRole('button', { name: 'Activity' }).click();
  await app.getByRole('button', { name: /^Back/ }).click();
  await expect(app).toHaveURL(/\/apps$/);
  await app.getByRole('button', { name: /^Forward/ }).click();
  await expect(app).toHaveURL(/\/activity$/);
  await expect(app.getByRole('button', { name: /^Forward/ })).toBeDisabled();
  await app.keyboard.press('Control+Shift+P');
  await app.getByRole('combobox', { name: 'Search' }).fill('new chat');
  await expect(app.getByRole('option')).toHaveCount(1);
  await app.keyboard.press('Enter');
  await expect(app).toHaveURL(/\/chat$/);
  const line = app.getByRole('separator', { name: 'Width of the list of chats' });
  await line.focus(); await app.keyboard.press('ArrowRight'); await app.keyboard.press('ArrowRight');
  await expect(line).toHaveAttribute('aria-valuenow', '300');
  // Loaded again at once, while the change is still on its way. It must arrive, though this first page may still show the old value.
  await app.reload();
  await expect(async () => { await app.reload(); await expect(line).toHaveAttribute('aria-valuenow', '300', { timeout: 2000 }); }).toPass();
  await app.keyboard.press('Control+B');
  await expect(line).toHaveCount(0);
  await app.keyboard.press('Control+B');
  await expect(line).toBeVisible();
});

test('settings depend on each other, can be linked to and restored', async ({ app }) => {
  await app.goto(to('/settings?group=Notifications', app.url()));
  const from = app.getByLabel('Quiet from', { exact: true });
  await expect(from).toBeDisabled();
  await app.getByRole('switch', { name: 'Quiet hours' }).click();
  await expect(from).toBeEnabled();
  await from.fill('21:30');
  await app.reload();
  await expect(app.getByLabel('Quiet from', { exact: true })).toHaveValue('21:30');
  await app.getByRole('button', { name: 'Restore this group' }).click();
  await expect(app.getByLabel('Quiet from', { exact: true })).toHaveValue('20:00');
  await app.goto(to('/settings?find=accent', app.url()));
  await app.getByRole('radio', { name: 'Teal' }).click();
  await expect(app.getByText('Your choice')).toBeVisible();
  await app.getByLabel('Find in Settings').fill('retention history');
  await app.getByLabel('Keep the history of runs', { exact: true }).selectOption('90');
  await expect(app.getByText('Set for this computer')).toBeVisible();
});

test('memory is shown, changed and forgotten, and takes no secrets', async ({ app }) => {
  await app.goto(to('/settings?group=Privacy', app.url()));
  await app.getByLabel('Name', { exact: true }).fill('work folder');
  await app.getByLabel('Means').fill('C:\\Work');
  await app.getByRole('button', { name: 'Add', exact: true }).click();
  await expect(app.getByText('C:\\Work')).toBeVisible();
  await app.getByLabel('Name', { exact: true }).fill('my password');
  await app.getByLabel('Means').fill('hunter2-secret');
  await app.getByRole('button', { name: 'Add', exact: true }).click();
  await expect(app.getByRole('button', { name: 'Forget my password' })).toHaveCount(0);
  await app.getByRole('button', { name: 'Forget work folder' }).click();
  await expect(app.getByText('Nothing yet.')).toBeVisible();
  await expect(app.getByText('(this one)')).toBeVisible();
});
