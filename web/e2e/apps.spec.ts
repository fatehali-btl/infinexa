import { expect, test } from './server';

const to = (path: string, url: string) => new URL(path, url).href;
test('steps are added, connected, mapped, tried, undone and removed by hand', async ({ app }) => {
  await app.goto(to('/templates', app.url()));
  await app.getByLabel('Search templates').fill('websites');
  await app.getByRole('button', { name: /^Use / }).first().click();
  await app.getByRole('button', { name: 'Technical view' }).click();
  const nodes = app.locator('.react-flow__node');
  await expect(nodes.first()).toBeVisible();
  const count = await nodes.count();
  await app.getByRole('button', { name: 'Add a step' }).click();
  const dialog = app.getByRole('dialog');
  await dialog.getByLabel('Search steps').fill('notification');
  await dialog.getByRole('button').first().click();
  await expect(nodes).toHaveCount(count + 1);
  const step = app.getByLabel('Step', { exact: true });
  await step.selectOption({ index: count });
  await expect(app.getByLabel(/ comes from$/).first()).toBeVisible();
  await app.getByRole('button', { name: 'Try this step without its effect' }).click();
  await expect(app.getByText('Nothing was changed.').first()).toBeVisible();
  await app.getByRole('button', { name: /^Undo/ }).click();
  await expect(nodes).toHaveCount(count);
  await app.getByRole('button', { name: /^Redo/ }).click();
  await expect(nodes).toHaveCount(count + 1);
  await step.selectOption({ index: count });
  await app.getByRole('button', { name: 'Remove step' }).click();
  await expect(nodes).toHaveCount(count);
  await step.selectOption('');
  await app.getByLabel('How it starts').selectOption('hook');
  await expect(app.getByText('Only a program that knows the key can start it')).toBeVisible();
  await expect(app.getByRole('button', { name: 'Save', exact: true })).toBeEnabled();
  await app.keyboard.press('Control+S');
  await expect(app.getByRole('button', { name: 'Save', exact: true })).toBeDisabled();
});

test('the steps can be seen also before the browser has measured them', async ({ app }) => {
  // The picture depended on a measurement that could get lost, and then stayed empty.
  await app.addInitScript(() => { window.ResizeObserver = class { observe() { /* never answers */ } unobserve() { /* nothing */ } disconnect() { /* nothing */ } }; });
  await app.goto(to('/templates', app.url()));
  await app.getByRole('button', { name: /^Use / }).first().click();
  await app.getByRole('button', { name: 'Technical view' }).click();
  await expect(app.locator('.react-flow__node').first()).toBeVisible();
});

test('a step waits for files that were found, and only such steps can be asked', async ({ app }) => {
  await app.goto(to('/templates', app.url()));
  await app.getByLabel('Search templates').fill('large files');
  await app.getByRole('button', { name: /^Use / }).first().click();
  await app.getByRole('button', { name: 'Technical view' }).click();
  await expect(app.locator('.react-flow__node').first()).toBeVisible();
  const add = async () => { await app.getByRole('button', { name: /^Add a step/ }).click(); const d = app.getByRole('dialog'); await d.getByLabel('Search steps').fill('notification'); await d.getByRole('button').first().click(); await expect(d).toHaveCount(0); };
  const step = app.getByLabel('Step', { exact: true });
  await step.selectOption({ index: 1 });
  await add();
  await step.selectOption({ index: 2 });
  await app.getByLabel('Runs', { exact: true }).selectOption('found');
  await expect(app.getByText('if it found files')).toBeVisible();
  await add();
  await step.selectOption({ index: 3 });
  await expect(app.getByLabel('Runs', { exact: true }).getByRole('option')).toHaveCount(3);
});

test('apps are grouped, renamed with F2, duplicated and found by group', async ({ app }) => {
  await app.goto(to('/templates', app.url()));
  await app.getByRole('button', { name: /^Use / }).first().click();
  await expect(app).toHaveURL(/\/apps\/.+/);
  await expect(app.getByRole('button', { name: 'Normal view' })).toHaveAttribute('aria-pressed', 'true');
  const name = await app.getByRole('heading', { level: 1 }).innerText();
  await app.goto(to('/apps', app.url()));
  await app.getByRole('button', { name, exact: true }).first().click({ button: 'right' });
  await app.getByRole('menuitem', { name: 'Put in a group' }).click();
  await app.getByRole('dialog').getByLabel('Group').fill('Mornings');
  await app.getByRole('dialog').getByRole('button', { name: 'Save' }).click();
  await app.getByRole('main').getByRole('combobox', { name: 'Group' }).selectOption('Mornings');
  await expect(app.getByRole('button', { name: /^More for/ })).toHaveCount(1);
  await app.getByRole('button', { name, exact: true }).focus();
  await app.keyboard.press('F2');
  await app.getByRole('dialog').getByLabel('Name').fill('First thing');
  await app.getByRole('dialog').getByRole('button', { name: 'Rename' }).click();
  await expect(app.getByRole('button', { name: 'First thing', exact: true })).toBeVisible();
  await app.getByRole('button', { name: 'First thing', exact: true }).focus();
  await app.keyboard.press('Control+D');
  await expect(app.getByRole('button', { name: /^More for/ })).not.toHaveCount(1);
});

test('developer mode checks and packs an extension', async ({ app }) => {
  await app.goto(to('/extensions', app.url()));
  await expect(app.getByRole('tab', { name: 'Make one' })).toHaveCount(0);
  await app.goto(to('/settings?group=Developer', app.url()));
  await app.getByRole('switch', { name: 'Developer mode' }).click();
  await expect(app.getByText('Your choice')).toBeVisible();
  await app.goto(to('/extensions', app.url()));
  await app.getByRole('tab', { name: 'Make one' }).click();
  await app.getByRole('button', { name: 'Check', exact: true }).click();
  await expect(app.getByText('is correct.')).toBeVisible();
  const download = app.waitForEvent('download');
  await app.getByRole('button', { name: 'Download package' }).click();
  expect((await download).suggestedFilename()).toMatch(/\.apx$/);
  await app.getByRole('textbox', { name: 'Description' }).fill('{"id": "x"}');
  await app.getByRole('button', { name: 'Check', exact: true }).click();
  await expect(app.getByRole('button', { name: 'Download package' })).toBeDisabled();
});

test('a notice waits while somebody points at it, and goes afterwards', async ({ app }) => {
  await app.clock.install();
  let load = () => {};
  const later = new Promise<void>((go) => { load = go; });
  await app.route(/\/api\/apps\/[0-9a-f]+$/, async (r) => { await later; await r.continue(); });
  await app.goto(to('/templates', app.url()));
  await app.getByRole('button', { name: /^Use / }).first().click();
  await expect(app).toHaveURL(/\/apps\/.+/);
  // Before the app is there, nobody can give it a name.
  await expect(app.getByRole('heading', { level: 1, name: 'App', exact: true })).toBeVisible();
  await app.keyboard.press('F2');
  await expect(app.getByRole('dialog')).toHaveCount(0);
  load();
  await app.getByRole('button', { name: 'Run now' }).waitFor();
  await app.keyboard.press('F2');
  await app.getByRole('dialog').getByRole('button', { name: 'Rename' }).click();
  const notice = app.getByText('Renamed.');
  await notice.hover();
  await app.clock.runFor(20_000);
  await expect(notice).toBeVisible();
  // Also while the focus is in it, wherever the mouse goes.
  await app.getByRole('button', { name: 'Close message' }).focus();
  await app.mouse.move(5, 5);
  await app.clock.runFor(20_000);
  await expect(notice).toBeVisible();
  await app.getByRole('heading', { level: 1 }).click();
  await app.evaluate(() => { if (document.activeElement instanceof HTMLElement) document.activeElement.blur(); });
  await app.clock.runFor(5_000);
  await expect(notice).toBeVisible();
  await app.clock.runFor(2_000);
  await expect(notice).toHaveCount(0);
});
