import { createServer, type Server } from 'node:http';
import type { AddressInfo } from 'node:net';
import { approve, ask, run } from './build';
import { expect, test } from './server';

let web: Server;
test.beforeAll(async () => {
  web = createServer((q, a) => { setTimeout(() => a.end('ok'), q.url === '/slow' ? 900 : 0); });
  await new Promise<void>((done) => web.listen(0, '127.0.0.1', done));
});
test.afterAll(() => { web.close(); });

test('websites are measured, a slow one is reported and a chart is added by asking', async ({ app }) => {
  const at = `http://127.0.0.1:${(web.address() as AddressInfo).port}`;
  const draft = await ask(app, 'Monitor my APIs every five minutes and notify me if response time exceeds two seconds.');
  await draft.getByRole('textbox', { name: 'Name, row 1' }).fill('Fast');
  await draft.getByRole('textbox', { name: 'Address, row 1' }).fill(`${at}/fast`);
  await draft.getByRole('button', { name: 'Add row' }).click();
  await draft.getByRole('textbox', { name: 'Name, row 2' }).fill('Slow');
  await draft.getByRole('textbox', { name: 'Address, row 2' }).fill(`${at}/slow`);
  const limit = draft.getByRole('spinbutton', { name: /Slowest.*row 2/ });
  await limit.fill('300'); await limit.press('Tab');
  await approve(app, draft);
  await expect(app.getByText('Every 5 minutes').first()).toBeVisible();
  const results = await run(app);
  await expect(results.getByRole('row', { name: /Slow/ })).toContainText(/\d+ ms/);
  await expect(results.getByRole('row', { name: /Fast/ })).toContainText('Completed');
  // The app's own message arrives without looking for it.
  await expect(app.getByRole('status')).toContainText('Monitor');
  await app.getByRole('button', { name: 'Change with the assistant' }).click();
  await app.getByLabel('Message', { exact: true }).fill('Add a chart of execution duration.');
  await app.keyboard.press('Enter');
  await app.getByRole('button', { name: 'Apply changes' }).click();
  await expect(app.getByText('Version 2 is saved.')).toBeVisible();
  await app.getByRole('button', { name: 'Open app' }).click();
  await expect(app.getByRole('img', { name: /Duration, 1 runs/ })).toBeVisible();
  await app.getByRole('img', { name: /Duration, 1 runs/ }).hover();
  if (process.env.SHOTS) await app.screenshot({ path: `${process.env.SHOTS}/chart.png` });
  // Only the interface changed, so the approval still holds.
  await expect(app.getByRole('button', { name: 'Run now' })).toBeEnabled();
});
