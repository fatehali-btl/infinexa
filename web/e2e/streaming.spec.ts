/** An answer appears on the screen while the provider still writes it. The model is simulated and slow on purpose, the way from it to the screen is the real one.
 * Where a test says "before", the model waits at a gate that the test opens afterwards, so no lucky timing can make it pass. */
import type { Locator, Page } from '@playwright/test';
import { gate, numbered, type Piece, SlowModel } from './model';
import { pictures } from './pictures';
import { expect, test } from './server';

let model: SlowModel;
test.beforeAll(async () => { model = await SlowModel.start(); });
test.afterAll(async () => model.stop());
test.beforeEach(async ({ app }) => { await model.use(app); await app.goto(new URL('/chat', app.url()).href); });

const box = (app: Page) => app.getByLabel('Message', { exact: true });
const say = async (app: Page, text: string) => { await box(app).fill(text); await app.keyboard.press('Enter'); };
const answers = (app: Page) => app.getByRole('main').locator('[data-message=assistant]');
const mine = (app: Page) => app.getByRole('main').locator('[data-message=user]');
const over = (where: Locator | Page) => expect(where.getByRole('button', { name: 'Send', exact: true })).toBeVisible();
const scroller = (app: Page) => mine(app).first().locator('xpath=ancestor::div[contains(@style,"max-width")][1]/..');

test.describe('recorded', () => {
test.use({ film: 'streaming-recording' });
test('a long answer grows on the screen', async ({ app }) => {
  const words = 'Your branch and the main branch both went on since they parted. A reverse merge takes what is new on main into your branch, so you find a conflict early and on your own computer. '.split(/(?<= )/);
  model.plan = () => [{ wait: 1200 }, { text: 'A **reverse merge** keeps your work close to the others.\n\n' }, ...words.map((text) => ({ wait: 45, text })), { text: '\n\n```powershell\n' }, ...['git fetch origin\n', 'git switch feature\n', 'git merge origin/main\n'].map((text) => ({ wait: 350, text })), { text: '```\n\n' }, ...'After that, **test your branch** before you push it.'.split(/(?<= )/).map((text) => ({ wait: 60, text }))];
  await say(app, 'Explain a reverse merge to me');
  await expect(answers(app)).toContainText('since they parted');
  // The recording is proof only when the model was not finished here.
  expect(model.last.done).toBe(false);
  await over(app);
  await expect(answers(app)).toContainText('before you push it.');
  await app.waitForTimeout(700);
});
});

test('the first words are on the screen while the model still writes', async ({ app }) => {
  const [first, second, third] = [gate(), gate(), gate()];
  const shot = pictures(app, 'streaming');
  model.plan = () => [{ hold: first.wait, text: 'A **reverse merge** brings the newest work of `main` into your branch.\n\n' }, { hold: second.wait, text: '1. Fetch what is new.\n2. Merge it.\n\n```powershell\ngit fetch origin\ngit merge origin/main\n' }, { hold: third.wait, text: '```\n\n| Result | Meaning |\n|---|---|\n| Clean | Nothing to do |\n\nThat is **all**.' }];
  await say(app, 'What is a reverse merge?');
  // At once, before the model said anything.
  await expect(mine(app)).toContainText('What is a reverse merge?');
  await expect(app.getByRole('button', { name: 'Stop' })).toBeEnabled();
  await expect(answers(app).getByText(/Asking OpenAI/).first()).toBeVisible();
  await expect.poll(() => model.calls.at(-1)?.question).toBe('What is a reverse merge?');
  expect(model.last.sent).toHaveLength(0);
  await shot('1-asked');
  first.open();
  await expect(answers(app).locator('strong')).toHaveText('reverse merge');
  expect(model.last.done).toBe(false);
  expect(model.last.sent).toHaveLength(1);
  await expect(answers(app).getByText(/Writing the answer/).first()).toBeVisible();
  // The chat has its name in the list already now.
  await expect(app.getByRole('navigation', { name: 'Chats' }).getByText('What is a reverse merge?')).toBeVisible();
  await shot('2-first-words');
  second.open();
  // Code that is not closed yet is code already.
  await expect(answers(app).locator('pre')).toContainText('git merge origin/main');
  await expect(answers(app).locator('ol > li').first()).toHaveText('Fetch what is new.');
  expect(model.last.done).toBe(false);
  await shot('3-list-and-code');
  third.open();
  await expect(answers(app).getByRole('table')).toBeVisible();
  await over(app);
  await expect(answers(app)).toHaveCount(1);
  await expect(app.getByRole('button', { name: 'Copy code' })).toBeVisible();
  await answers(app).getByRole('button', { name: /^Took/ }).click();
  await expect(answers(app).getByText('Understanding your request')).toBeVisible();
  await shot('4-complete');
});

test('stopping before the first word is immediate, and the chat is free', async ({ app }) => {
  const never = gate();
  model.plan = () => [{ hold: never.wait, text: 'too late' }];
  await say(app, 'Take your time');
  await expect.poll(() => model.calls.at(-1)?.question).toBe('Take your time');
  const began = Date.now();
  await app.keyboard.press('Control+.');
  await over(app);
  expect(Date.now() - began).toBeLessThan(1500);
  await expect(app.getByText('You stopped this answer.')).toBeVisible();
  // The connection to the model is closed, so it does not go on in secret.
  await expect.poll(() => model.last.closed).toBeGreaterThan(0);
  model.plan = () => [{ text: 'Second answer.' }];
  await say(app, 'And now?');
  await expect(answers(app).last()).toContainText('Second answer.');
  never.open();
  await expect(answers(app)).toHaveCount(2);
  await expect(app.getByText('too late')).toHaveCount(0);
});

test('what had come before a stop stays, and can be asked for again', async ({ app }) => {
  model.plan = () => [...numbered(1, 20, 5), { hold: new Promise(() => undefined), text: 'never' }];
  await say(app, 'Count for me');
  await expect(app.getByText(/w0020/)).toBeVisible();
  await app.getByRole('button', { name: 'Stop' }).click();
  await expect(app.getByText('What had come is kept.')).toBeVisible();
  await expect(app.getByText(/w0020/)).toBeVisible();
  await app.reload();
  await expect(app.getByText('You stopped this answer.')).toBeVisible();
  model.plan = () => [{ text: 'Whole answer.' }];
  await app.getByRole('button', { name: 'Try again' }).click();
  await expect(answers(app)).toContainText('Whole answer.');
  await expect(answers(app)).toHaveCount(1);
  await expect(mine(app)).toHaveCount(1);
});

test('a broken connection and a limit are said, and nothing is lost', async ({ app }) => {
  model.plan = () => [{ text: 'The first half ' }, { wait: 60, cut: true }];
  await say(app, 'Break off');
  await expect(app.getByText(/This answer broke off\. OpenAI or compatible could not be reached/)).toBeVisible();
  await expect(answers(app)).toContainText('The first half');
  model.plan = () => [{ fail: 429 }];
  await app.getByRole('button', { name: 'Try again' }).click();
  await expect(app.getByText(/is limiting your requests/)).toBeVisible();
  await expect(mine(app)).toHaveCount(1);
  model.plan = () => [{ text: 'Now it works.' }];
  await app.getByRole('button', { name: 'Try again' }).click();
  await expect(answers(app)).toContainText('Now it works.');
  await expect(answers(app)).toHaveCount(1);
});

test('two chats write at the same time and never mix', async ({ app }) => {
  const [one, two] = [gate(), gate()];
  model.plan = (question): Piece[] => (question.startsWith('First') ? [{ text: 'Alpha begins. ' }, { hold: one.wait, text: 'Alpha ends.' }] : [{ text: 'Beta begins. ' }, { hold: two.wait, text: 'Beta ends.' }]);
  await say(app, 'First question');
  await expect(app.getByText('Alpha begins.')).toBeVisible();
  await expect(app).toHaveURL(/\/chat\/.+/);
  const first = app.url();
  await app.getByRole('button', { name: 'New chat', exact: true }).first().click();
  await expect(app.getByText('Alpha begins.')).toHaveCount(0);
  await say(app, 'Second question');
  await expect(app.getByText('Beta begins.')).toBeVisible();
  one.open();
  await app.goto(first);
  await expect(app.getByText('Alpha ends.')).toBeVisible();
  await expect(app.getByRole('main')).not.toContainText('Beta');
  // Back in the other one, which still writes. A page that is loaded anew finds all that had come.
  await app.getByRole('navigation', { name: 'Chats' }).getByRole('button', { name: 'Second question', exact: true }).click();
  await expect(app.getByText('Beta begins.')).toBeVisible();
  await expect(app.getByRole('button', { name: 'Stop' })).toBeVisible();
  two.open();
  await expect(app.getByText('Beta ends.')).toBeVisible();
});

test('the view follows until the person scrolls up, and marked text stays marked', async ({ app }) => {
  const more = gate();
  model.plan = () => [...numbered(1, 1200, 0, 20), { hold: more.wait }, ...numbered(1201, 1600, 15, 5)];
  await say(app, 'Write a lot');
  await expect(app.getByText(/w1200/)).toBeInViewport();
  const area = scroller(app);
  const at = () => area.evaluate((x) => x.scrollTop);
  await area.hover();
  await app.mouse.wheel(0, -900);
  await expect(app.getByRole('button', { name: 'Go to the newest message' })).toBeVisible();
  await expect.poll(async () => { const a = await at(); await app.waitForTimeout(80); return (await at()) - a; }).toBe(0);
  const stood = await at();
  // Marked in the last paragraph, which is the one that still changes.
  const marked = await app.evaluate(() => {
    const all = document.querySelectorAll('.writing > p'); const text = all[all.length - 1]?.firstChild as Text; getSelection()?.setBaseAndExtent(text, 0, text, 17); return getSelection()?.toString();
  });
  expect(marked).toMatch(/^w\d{4} w\d{4} w\d{4}/);
  more.open();
  await expect(app.getByText(/w1400/)).toBeAttached();
  expect(await app.evaluate(() => getSelection()?.toString())).toBe(marked);
  expect(await at()).toBe(stood);
  await expect(box(app)).toBeInViewport();
  await app.evaluate(() => getSelection()?.removeAllRanges());
  await app.getByRole('button', { name: 'Go to the newest message' }).click();
  await expect(app.getByText(/w1600/)).toBeInViewport();
  await over(app);
  await expect(app.getByText(/w1600/)).toBeInViewport();
});

test('an app is designed in the middle of an answer, and only a complete one is shown', async ({ app }) => {
  const [half, rest] = [gate(), gate()];
  const shot = pictures(app, 'designing');
  const block = JSON.stringify({ name: 'Evening copy', description: 'Copies a folder', trigger: { kind: 'schedule', cron: '0 20 * * *' }, steps: [{ id: 'back_up', capability: 'files.backup', params: {} }] });
  model.plan = () => [{ text: 'I prepared a copy for every evening.\n\n```autom' }, { hold: half.wait, text: `ation\n${block.slice(0, 90)}` }, { hold: rest.wait, text: `${block.slice(90)}\n\`\`\`\n\n\`\`\`next\n["Keep only 7 copies", "What happens when a folder is missing?"]\n\`\`\`` }];
  await say(app, 'Back up a folder each evening');
  await expect(answers(app)).toContainText('I prepared a copy for every evening.');
  half.open();
  await expect(answers(app).getByText(/Designing the app/).first()).toBeVisible();
  await expect(app.getByRole('region', { name: 'App from this chat' })).toHaveCount(0);
  await expect(answers(app)).not.toContainText('```');
  await expect(answers(app)).not.toContainText('files.backup');
  await shot('1-in-between');
  rest.open();
  await expect(app.getByRole('region', { name: 'App from this chat' })).toBeVisible();
  // What is missing is asked for with the editor that fits, here one that can look through the folders.
  await expect(answers(app).getByRole('button', { name: /^Browse for/ }).first()).toBeVisible();
  await shot('2-draft');
  model.plan = () => [{ text: 'Then the run says so and copies nothing.' }];
  await app.getByRole('group', { name: 'What you could say next' }).getByRole('button', { name: 'What happens when a folder is missing?' }).click();
  await expect(answers(app).last()).toContainText('Then the run says so');
  // A question changes nothing about the draft.
  await expect(app.getByRole('region', { name: 'App from this chat' })).toContainText('Evening copy');
});

test('an earlier message is changed, and a message that was not sent comes back', async ({ app }) => {
  model.plan = (q) => [{ text: `You said: ${q}` }];
  await say(app, 'The colour is red');
  await expect(answers(app)).toContainText('You said: The colour is red');
  // While an answer is written, Enter sends nothing and the text stays.
  await over(app);
  await say(app, 'Thanks');
  await expect(answers(app)).toHaveCount(2);
  await over(app);
  await mine(app).first().getByRole('button', { name: 'Edit and send again' }).click();
  await box(app).fill('The colour is blue');
  await app.keyboard.press('Enter');
  await expect(answers(app)).toHaveCount(1);
  await expect(answers(app)).toContainText('You said: The colour is blue');
  await expect(mine(app)).toHaveCount(1);
  // The server is not there for a moment.
  await app.route('**/api/chats/*/messages', (r) => r.abort());
  await say(app, 'Do not lose this');
  await expect(box(app)).toHaveValue('Do not lose this');
  await expect(mine(app)).toHaveCount(1);
  await app.unroute('**/api/chats/*/messages');
  // What was typed is there after the page was closed.
  const again = await app.context().newPage();
  await app.close();
  await again.goto(app.url());
  await expect(box(again)).toHaveValue('Do not lose this');
});

test('beside a page the same answer streams too', async ({ app }) => {
  const rest = gate();
  model.plan = () => [{ text: 'You are looking at your apps. ' }, { hold: rest.wait, text: 'There is none yet.' }];
  await app.goto(new URL('/apps', app.url()).href);
  await app.getByRole('button', { name: 'Start a chat' }).waitFor();
  await app.keyboard.press('Alt+A');
  const panel = app.getByRole('complementary');
  await panel.getByRole('textbox').fill('What is this?');
  await app.keyboard.press('Enter');
  await expect(panel).toContainText('You are looking at your apps.');
  expect(model.last.done).toBe(false);
  rest.open();
  await expect(panel).toContainText('There is none yet.');
  await over(panel);
});

test('the connection to the page is lost for a while, and nothing is missing afterwards', async ({ app }) => {
  const rest = gate();
  model.plan = () => [{ text: 'Before the gap. ' }, { hold: rest.wait, text: 'Within the gap.' }];
  await say(app, 'Go on without me');
  await expect(answers(app)).toContainText('Before the gap.');
  await app.context().setOffline(true);
  rest.open();
  await expect.poll(() => model.last.done).toBe(true);
  await app.context().setOffline(false);
  await expect(answers(app)).toContainText('Within the gap.', { timeout: 20_000 });
  await over(app);
  await expect(answers(app)).toHaveCount(1);
});

test('an assistant that cannot write in parts is named as such, and nothing is played', async ({ app }) => {
  await app.evaluate(async () => fetch('/api/models', { method: 'PUT', headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: JSON.stringify({ provider: 'guide' }) }));
  await app.reload();
  await expect(app.getByTitle(/Answers come in one piece/)).toBeVisible();
  await say(app, 'Show me a message');
  await expect(app.getByRole('region', { name: 'App from this chat' })).toBeVisible();
});

test('the chat shows the approval, the progress and the result of its app', async ({ app }) => {
  const shot = pictures(app, 'run-in-chat');
  await app.evaluate(async () => fetch('/api/models', { method: 'PUT', headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: JSON.stringify({ provider: 'guide' }) }));
  await app.reload();
  await say(app, 'Show me a message');
  const draft = app.getByRole('region', { name: 'App from this chat' });
  await expect(draft).toBeVisible();
  const chat = app.url();
  await draft.getByRole('tab', { name: 'Setup' }).click();
  await draft.getByRole('textbox').first().fill('Good morning');
  await draft.getByRole('button', { name: 'Save as App' }).click();
  await expect(app).toHaveURL(/\/apps\//);
  await app.goto(chat);
  const main = app.getByRole('main');
  await expect(main.getByRole('group', { name: /^Approval of/ })).toBeVisible();
  await shot('1-approval');
  await main.getByRole('button', { name: 'Approve', exact: true }).click();
  await main.getByRole('group', { name: /^State of/ }).getByRole('button', { name: 'Run now' }).click();
  await expect(main.getByText(/^The last run, .*: Completed/)).toBeVisible();
  // The app beside the chat tells the same.
  await expect(draft).toContainText('Completed');
  await shot('2-result');
  // Going on in the same chat.
  await expect(box(app)).toBeEnabled();
});

test('on a phone the chat has the whole window, and the app lies over it when asked for', async ({ app }) => {
  await app.setViewportSize({ width: 390, height: 844 });
  await say(app, 'Design something');
  model.plan = () => [{ text: `Here it is.\n\n\`\`\`automation\n${JSON.stringify({ name: 'Evening copy', description: 'Copies a folder', trigger: { kind: 'schedule', cron: '0 20 * * *' }, steps: [{ id: 'back_up', capability: 'files.backup', params: {} }] })}\n\`\`\`` }];
  await over(app);
  await say(app, 'Back up a folder each evening');
  await expect(app.getByRole('button', { name: 'Look at Evening copy' })).toBeVisible();
  expect((await scroller(app).boundingBox())?.height).toBeGreaterThan(380);
  await expect(box(app)).toBeInViewport();
  const panel = app.getByRole('region', { name: 'App from this chat' });
  await expect(panel).toBeHidden();
  await app.getByRole('button', { name: 'Look at Evening copy' }).click();
  await expect(panel).toBeVisible();
  expect((await panel.boundingBox())?.width).toBeGreaterThan(380);
  await pictures(app, 'phone-app')('over-the-chat');
  await panel.getByRole('button', { name: 'Hide the draft' }).click();
  await expect(panel).toBeHidden();
});

test('Stop works before the server even knows the chat', async ({ app }) => {
  const [known, never] = [gate(), gate()];
  model.plan = () => [{ hold: never.wait, text: 'too late' }];
  await app.route('**/api/chats', async (r) => { if (r.request().method() === 'POST') await known.wait; await r.continue(); });
  await say(app, 'Changed my mind');
  await app.getByRole('button', { name: 'Stop', exact: true }).click();
  known.open();
  await expect(app.getByText('You stopped this answer.')).toBeVisible();
  await over(app);
  never.open();
});

test('Stop is never lost while a message is handed over, neither before the server has it nor after', async ({ app }) => {
  model.plan = () => [{ text: 'Ready.' }];
  await say(app, 'Hello');
  await expect(answers(app)).toContainText('Ready.');
  await over(app);
  for (const [n, received] of [false, true].entries()) {
    const known = gate();
    model.plan = () => [{ hold: new Promise(() => undefined), text: 'too late' }];
    // The page hears nothing back until the gate opens. With received, the server has the message and asks the model meanwhile.
    await app.route('**/api/chats/*/messages', async (r) => {
      if (!received) { await known.wait; await r.continue(); return; }
      const answer = await r.fetch();
      await known.wait;
      await r.fulfill({ response: answer });
    });
    await say(app, `Changed my mind ${n}`);
    if (received) await expect.poll(() => model.last.question).toBe(`Changed my mind ${n}`);
    await app.keyboard.press('Control+.');
    known.open();
    await expect(app.getByText('You stopped this answer.')).toHaveCount(n + 1);
    await over(app);
    await app.unroute('**/api/chats/*/messages');
  }
  await expect(app.getByText('too late')).toHaveCount(0);
});
