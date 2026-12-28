import { approve } from './build';
import { expect, repository, test } from './server';

const to = (path: string, url: string) => new URL(path, url).href;
test('a project from the first click: resources, a chat that knows them, an app and the way back', async ({ app, studio }) => {
  const [web, pay] = [repository(studio.work, 'web'), repository(studio.work, 'payments', 'dirty')];
  await app.getByRole('navigation', { name: 'Main' }).getByRole('button', { name: 'Projects' }).click();
  await app.getByRole('button', { name: 'New project' }).click();
  await app.getByRole('dialog').getByLabel('Name').fill('Web shop');
  await app.getByRole('dialog').getByRole('button', { name: 'Create' }).click();
  await expect(app.getByRole('heading', { name: 'Web shop' })).toBeVisible();
  const project = app.url();
  await app.getByLabel('Instructions', { exact: true }).last().fill('Answer briefly.');
  const side = app.getByRole('navigation', { name: 'Pages of the project' });
  await side.getByRole('button', { name: 'Resources' }).click();
  for (const folder of [web, pay]) {
    await app.getByRole('button', { name: 'Add', exact: true }).click();
    const dialog = app.getByRole('dialog');
    await dialog.getByLabel('Path').fill(folder);
    await dialog.getByLabel('Name').fill(folder.endsWith('web') ? 'web' : 'payments');
    await dialog.getByLabel('Merge from').fill('main');
    await dialog.getByLabel('Merge into').fill('feature');
    await dialog.getByRole('button', { name: 'Add' }).click();
    await expect(app.getByRole('dialog')).toHaveCount(0);
  }
  await expect(app.getByText('main into feature')).toHaveCount(2);
  // What was typed and not saved is still there.
  await side.getByRole('button', { name: 'Overview' }).click();
  await expect(app.getByLabel('Instructions', { exact: true }).last()).toHaveValue('Answer briefly.');
  await app.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(app.getByText('Not saved yet.')).toHaveCount(0);

  await app.getByRole('button', { name: 'New chat' }).click();
  await expect(app.getByRole('combobox', { name: 'Project' })).toHaveValue(new URL(project).pathname.split('/')[2] ?? '');
  await app.getByLabel('Message', { exact: true }).fill('Every morning at 9 AM reverse merge the project repositories and skip dirty ones');
  await app.keyboard.press('Enter');
  const draft = app.getByRole('region', { name: 'App from this chat' });
  await expect(draft).toBeVisible();
  await app.getByRole('button', { name: 'What the assistant knows here' }).click();
  await expect(app.getByRole('dialog').getByText('Nothing leaves it')).toBeVisible();
  await expect(app.getByRole('dialog').getByText('Answer briefly.')).toBeVisible();
  await app.getByRole('dialog').getByRole('button', { name: 'Close' }).click();
  await approve(app, draft);
  await app.goto(`${project}?tab=apps`);
  await expect(app.getByRole('main').getByText('Ready').or(app.getByRole('main').getByText('On', { exact: true })).or(app.getByRole('main').getByText('Off', { exact: true })).first()).toBeVisible();
  await side.getByRole('button', { name: 'History' }).click();
  await expect(app.getByText('App added')).toBeVisible();

  await side.getByRole('button', { name: 'Project settings' }).click();
  await expect(app.getByRole('button', { name: 'Delete', exact: true })).toBeDisabled();
  await app.getByRole('button', { name: 'Archive', exact: true }).click();
  await app.getByRole('dialog').getByRole('button', { name: 'Archive' }).click();
  await expect(app.getByText('This project is archived.')).toBeVisible();
  await app.getByRole('button', { name: 'Delete', exact: true }).click();
  const last = app.getByRole('dialog').getByRole('button', { name: 'Delete' });
  await expect(last).toBeDisabled();
  await app.getByRole('dialog').getByRole('textbox').fill('Web shop');
  await last.click();
  await expect(app).toHaveURL(/\/projects$/);
  await expect(app.getByText('You have no projects yet.')).toBeVisible();
});

test('the assistant beside a page knows the app and its run, and keeps projects apart', async ({ app, studio }) => {
  const send = (path: string, body: object) => app.evaluate(async ([p, b]) => (await (await fetch(`/api/${p}`, { method: 'POST', headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(b) })).json()) as { id: string; version: number }, [path, body] as const);
  const merge = await app.evaluate(async () => ((await (await fetch('/api/templates')).json()) as { id: string; definition: object; values: object }[]).find((t) => t.id === 'merge'));
  const saved = await send('apps', { definition: merge?.definition, values: { ...merge?.values, folder: repository(studio.work, 'shop', 'conflict'), source: 'main', target: 'feature' } });
  await send(`apps/${saved.id}/approve`, { version: saved.version });
  await app.goto(to(`/apps/${saved.id}`, app.url()));
  const page = app.url();
  await app.getByRole('button', { name: 'Run now' }).click();
  await expect(app.getByText('Last run,')).toBeVisible();
  await app.keyboard.press('Alt+A');
  const panel = app.getByRole('complementary', { name: 'Infinexa AI' });
  await panel.getByRole('button', { name: 'Why did it fail?' }).click();
  await expect(panel.getByText('ended with:')).toBeVisible();
  // It goes along to another page, and in a project it is another chat.
  await app.getByRole('navigation', { name: 'Main' }).getByRole('button', { name: 'Activity' }).click();
  await expect(panel.getByText('ended with:')).toBeVisible();
  const made = await send('projects', { name: 'Other' });
  await app.goto(to(`/projects/${made.id}`, app.url()));
  await app.getByRole('button', { name: /^Infinexa AI/ }).click();
  await expect(panel.getByText('Ask about Projects')).toBeVisible();
  await expect(panel.getByText('ended with:')).toHaveCount(0);
  await panel.getByLabel('Message to Infinexa AI').fill('Remember that the release day is Thursday');
  await app.keyboard.press('Enter');
  await expect(panel.getByText('I will remember for the project')).toBeVisible();
  await app.getByRole('navigation', { name: 'Pages of the project' }).getByRole('button', { name: 'Memory' }).click();
  await expect(app.getByRole('main').getByText('Thursday')).toBeVisible();
  await app.keyboard.press('Alt+A');
  await expect(panel).toHaveCount(0);
  await app.goto(page);
  await expect(app.getByRole('button', { name: 'Run now' })).toBeVisible();
  await app.keyboard.press('Alt+A');
  await expect(panel.getByText('ended with:')).toBeVisible();
});

test('what is there already is found before anything new is made', async ({ app }) => {
  await app.goto(to('/extensions?tab=actions', app.url()));
  await app.getByRole('button', { name: 'Details of Reverse merge' }).click();
  await expect(app.getByText('Can be tried first without changing anything').first()).toBeVisible();
  await app.getByLabel('Say what you need').fill('tell me when a website is slow');
  await expect(app.getByText('Template', { exact: true }).first()).toBeVisible();
});

test('memory of a workspace, an app and a chat stands where it belongs', async ({ app }) => {
  const add = async (value: string) => {
    await app.getByLabel('Means').last().fill(value);
    await app.getByRole('textbox', { name: 'Name', exact: true }).last().fill('stage');
    await app.getByRole('button', { name: 'Add', exact: true }).last().click();
    await expect(app.getByText(value)).toBeVisible();
  };
  await app.goto(to('/settings?group=People', app.url()));
  await expect(app.getByText('What the assistant remembers for the workspace')).toBeVisible();
  await add('common value');
  await app.goto(to('/chat', app.url()));
  await app.getByLabel('Message', { exact: true }).fill('Hello');
  await app.keyboard.press('Enter');
  await app.getByRole('button', { name: 'What the assistant knows here' }).click();
  await expect(app.getByRole('dialog').getByText('common value')).toBeVisible();
  await add('only this chat');
  await app.getByRole('switch', { name: 'Use stage' }).click();
  await expect(app.getByRole('switch', { name: 'Use stage' })).not.toBeChecked();
  await app.goto(to('/settings?group=People', app.url()));
  await expect(app.getByText('common value')).toBeVisible();
  await expect(app.getByText('only this chat')).toHaveCount(0);
});

test('an app is saved as a template, used and the template is deleted', async ({ app }) => {
  await app.goto(to('/templates', app.url()));
  await app.getByRole('button', { name: /^Use / }).first().click();
  await expect(app).toHaveURL(/\/apps\/\w+/);
  await app.goto(to('/apps', app.url()));
  await app.getByRole('button', { name: /^More for / }).first().click();
  await app.getByRole('menuitem', { name: 'Save as a template' }).click();
  await expect(app.getByText('Saved under Templates.', { exact: false })).toBeVisible();
  await app.goto(to('/templates', app.url()));
  await expect(app.getByRole('heading', { name: 'Your own' })).toBeVisible();
  await app.getByRole('button', { name: /^Delete / }).click();
  await app.getByRole('dialog').getByRole('button', { name: 'Delete' }).click();
  await expect(app.getByRole('heading', { name: 'Your own' })).toHaveCount(0);
});
