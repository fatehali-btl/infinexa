import { type ChildProcess, execFileSync, spawn } from 'node:child_process';
import { join, resolve } from 'node:path';
import { approve, ask, run, type } from './build';
import { expect, python, test } from './server';

const project = resolve(import.meta.dirname, '../..');
let desk: ChildProcess; let address = '';
test.beforeAll(async () => {
  desk = spawn(python, ['-u', join(project, 'scripts/service_desk.py'), '0'], { stdio: ['ignore', 'pipe', 'inherit'], windowsHide: true });
  address = await new Promise<string>((done) => desk.stdout?.once('data', (d: Buffer) => done(/http:\/\/[\d.:]+/.exec(d.toString())?.[0] ?? '')));
});
test.afterAll(() => { desk.kill(); });

test('a package connects a REST service, and a bad package is refused', async ({ app, studio }) => {
  const source = join(project, 'src/autopilot_next/extensions/samples/service-desk');
  const made = execFileSync(python, ['-m', 'autopilot_next', '--extensions', 'pack', source], { windowsHide: true, cwd: studio.work, encoding: 'utf8', env: { ...process.env, PYTHONPATH: join(project, 'src'), AUTOPILOT_NEXT_HOME: studio.home } });
  const file = resolve(studio.work, made.trim());
  await app.goto(new URL('/extensions', app.url()).href);
  const choose = app.locator('input[type=file]');
  await choose.setInputFiles({ name: 'bad.apx', mimeType: 'application/zip', buffer: Buffer.from('this is not a package') });
  await expect(app.getByRole('status')).toContainText(/package/i);
  await choose.setInputFiles(file);
  await expect(app.getByRole('dialog')).toContainText('It asks for');
  await app.getByRole('button', { name: 'Allow and install' }).click();
  await type(app, 'Address of the service desk', address);
  await app.getByLabel('Access key').fill('demo-key');
  await app.getByRole('button', { name: 'Save settings' }).click();
  await expect(app.getByPlaceholder('Saved. Type to replace it.')).toBeVisible();

  const draft = await ask(app, 'Every Friday create a service desk ticket');
  // The questions in the chat come from the same definition as the form.
  await app.getByRole('group').or(app.locator('main')).getByLabel('Title').first().fill('Weekly report');
  await app.getByRole('button', { name: 'Use these answers' }).click();
  await draft.getByRole('tab', { name: 'Setup' }).click();
  await expect(draft.getByRole('textbox', { name: 'Title', exact: true })).toHaveValue('Weekly report');
  await approve(app, draft);
  await expect(await run(app)).toContainText('Completed');
  const tickets = await (await fetch(`${address}/tickets`, { headers: { Authorization: 'Bearer demo-key' } })).text();
  expect(tickets).toContain('Weekly report');
  expect(await app.content()).not.toContain('demo-key');
});
