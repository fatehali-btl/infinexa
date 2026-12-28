import { expect, test } from './server';

test('places, search and commands work from the keyboard', async ({ app }) => {
  await app.keyboard.press('Alt+3');
  await expect(app.getByRole('heading', { name: 'My Apps' })).toBeVisible();
  await app.keyboard.press('Control+K');
  await app.getByRole('combobox', { name: 'Search' }).fill('devices');
  await expect(app.getByRole('option', { name: /Go to Devices/ })).toBeVisible();
  await app.keyboard.press('Enter');
  await expect(app).toHaveURL(/\/devices$/);
  await expect(app.getByText('Ready')).toBeVisible();
});

test('a shortcut can be changed, but not to one that is taken', async ({ app }) => {
  await app.keyboard.press('Control+/');
  const key = app.getByRole('button', { name: /^Shortcut for Go to Templates/ });
  await key.click(); await app.keyboard.press('Alt+3');
  await expect(app.getByText('already belongs to “Go to My Apps”')).toBeVisible();
  await app.keyboard.press('Alt+9');
  await expect(app.getByRole('button', { name: 'Shortcut for Go to Templates: Alt+9' })).toBeVisible();
  await app.reload();
  await app.getByRole('navigation', { name: 'Main' }).waitFor();
  await app.keyboard.press('Alt+9');
  await expect(app).toHaveURL(/\/templates$/);
});

test('settings are found, take effect and stay', async ({ app }) => {
  await app.goto(new URL('/settings', app.url()).href);
  await app.getByLabel('Find in Settings').fill('night');
  await app.getByRole('radio', { name: 'Dark' }).click();
  await expect(app.locator('html')).toHaveCSS('color-scheme', 'dark');
  await app.getByLabel('Find in Settings').fill('zoom');
  const zoom = app.getByLabel('Text and control size', { exact: true }); await zoom.fill('150'); await zoom.press('Tab');
  await expect(app.locator('html')).toHaveCSS('zoom', '1.5');
  await app.getByLabel('Find in Settings').fill('rail icons');
  await app.getByRole('radio', { name: 'Only symbols' }).click();
  await expect(app.getByRole('navigation', { name: 'Main' }).getByText('My Apps')).toHaveCount(0);
  await app.reload();
  await expect(app.locator('html')).toHaveCSS('color-scheme', 'dark');
  await expect(app.locator('html')).toHaveCSS('zoom', '1.5');
  await expect(app.getByRole('navigation', { name: 'Main' }).getByText('My Apps')).toHaveCount(0);
  await app.getByRole('navigation', { name: 'Settings' }).getByRole('button', { name: 'General' }).click();
  await app.getByRole('switch', { name: 'Templates' }).click();
  await expect(app.getByRole('navigation', { name: 'Main' }).getByRole('button', { name: 'Templates' })).toHaveCount(0);
  await expect(app.getByRole('switch', { name: 'Approvals' })).toBeDisabled();
});

test('a message that was not sent is still there later', async ({ app }) => {
  await app.goto(new URL('/chat', app.url()).href);
  await app.getByLabel('Message', { exact: true }).fill('Every day at noon');
  await app.goto(new URL('/apps', app.url()).href);
  await app.goto(new URL('/chat', app.url()).href);
  await expect(app.getByLabel('Message', { exact: true })).toHaveValue('Every day at noon');
});

test('changes that are not saved are not lost by leaving', async ({ app }) => {
  await app.goto(new URL('/templates', app.url()).href);
  await app.getByRole('button', { name: 'Use' }).first().click();
  await app.getByRole('button', { name: 'Technical view' }).click();
  await app.getByRole('tab', { name: 'Behaviour' }).click();
  await app.getByRole('textbox', { name: 'Name' }).fill('Changed');
  app.once('dialog', (d) => void d.dismiss());
  await app.getByRole('navigation').getByRole('button', { name: 'Home' }).click();
  await expect(app.getByRole('textbox', { name: 'Name' })).toHaveValue('Changed');
  await app.keyboard.press('Control+S');
  await expect(app.getByRole('heading', { level: 1, name: 'Changed' })).toBeVisible();
  // A definition by hand is checked like one of the assistant.
  await app.getByRole('tab', { name: 'Definition' }).click();
  const code = app.getByRole('textbox', { name: 'Definition' });
  const text = await code.inputValue();
  await code.fill(text.replace('"autopilot-app/1"', '"autopilot-app/9"'));
  await app.getByRole('button', { name: 'Check and use' }).click();
  await expect(app.getByRole('group').filter({ hasText: /format/i }).first()).toBeVisible();
});
