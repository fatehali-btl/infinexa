/** The program is lost while an answer is written, and is started again. In a file of its own, because the new server needs a new sign-in. */
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { Page } from '@playwright/test';
import { gate, SlowModel } from './model';
import { expect, test } from './server';

let model: SlowModel;
test.beforeAll(async () => { model = await SlowModel.start(); });
test.afterAll(async () => model.stop());

const say = async (app: Page, text: string) => { await app.getByLabel('Message', { exact: true }).fill(text); await app.keyboard.press('Enter'); };
const answers = (app: Page) => app.getByRole('main').locator('[data-message=assistant]');
const mine = (app: Page) => app.getByRole('main').locator('[data-message=user]');

test('the program ends in the middle of an answer, and what had come is there after the next start', async ({ app, studio }) => {
  await model.use(app);
  await app.goto(new URL('/chat', app.url()).href);
  model.plan = () => [{ text: 'This part was already written.' }, { hold: gate().wait, text: 'Never sent.' }];
  await say(app, 'Write until the program ends');
  await expect(answers(app)).toContainText('already written.');
  const chat = new URL(app.url()).pathname;
  // A copy is made every two seconds. The program is ended once there is one.
  const copies = join(studio.home, 'unfinished');
  await expect.poll(() => readdirSync(copies).map((f) => readFileSync(join(copies, f), 'utf8')).join('')).toContain('already written.');
  await studio.again();
  await app.goto(studio.address);
  await app.goto(new URL(chat, studio.address).href);
  await expect(answers(app)).toHaveCount(1);
  await expect(answers(app)).toContainText('already written.');
  await expect(app.getByText('The program ended while this was written.')).toBeVisible();
  await expect(mine(app)).toHaveCount(1);
  // It is free, and the same question can be asked again.
  model.plan = () => [{ text: 'All of it this time.' }];
  await app.getByRole('button', { name: 'Try again' }).click();
  await expect(answers(app)).toContainText('All of it this time.');
  await expect(app.getByRole('button', { name: 'Send', exact: true })).toBeVisible();
});
