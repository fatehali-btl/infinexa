/** A long chat: a rule that was said once at the start still reaches the model, and the answer says that older messages were sent in short. */
import type { Page } from '@playwright/test';
import { SlowModel } from './model';
import { pictures } from './pictures';
import { expect, test } from './server';

let model: SlowModel;
test.beforeAll(async () => { model = await SlowModel.start(); });
test.afterAll(async () => model.stop());
const answers = (app: Page) => app.getByRole('main').locator('[data-message=assistant]');

test('what was said at the start of a long chat is not forgotten', async ({ app }) => {
  test.setTimeout(90_000);
  await model.use(app);
  await app.goto(new URL('/chat', app.url()).href);
  let sent = '';
  model.plan = (_, turns) => { sent = turns.filter((t) => t.role === 'user').map((t) => t.content).join('\n'); return [{ text: `Answer number ${model.calls.length}.` }]; };
  const say = async (text: string, n: number) => {
    await app.getByLabel('Message', { exact: true }).fill(text);
    await app.keyboard.press('Enter');
    await expect(answers(app)).toHaveCount(n);
    // The place of the answer is there before the model was asked.
    await expect(answers(app).last()).toContainText(`Answer number ${n}.`);
    await expect(app.getByRole('button', { name: 'Send', exact: true })).toBeVisible();
  };
  await say('Every report of mine goes to the folder Reports', 1);
  const pin = app.locator('[data-message=user]').first().getByRole('button', { name: 'Always keep in mind in this chat' });
  await expect(pin).toHaveAttribute('aria-pressed', 'false');
  await pin.click();
  await expect(pin).toHaveAttribute('aria-pressed', 'true');
  await expect(app.getByText('kept in mind', { exact: false })).toBeVisible();
  await pictures(app, 'long-chat')('pinned');
  await app.reload();
  await expect(pin).toHaveAttribute('aria-pressed', 'true');
  for (let n = 2; n <= 10; n++) await say(`Question number ${n}`, n);
  await expect(app.getByText('your earlier messages, shortened')).toHaveCount(0);
  for (let n = 11; n <= 13; n++) await say(`Question number ${n}`, n);
  expect(sent).toContain('- Every report of mine goes to the folder Reports');
  expect(sent).toContain('Question number 13');
  await expect(answers(app).last()).toContainText('It knew: your earlier messages, shortened');
  await pictures(app, 'long-chat')('told');
});
