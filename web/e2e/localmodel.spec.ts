/** The four states of Ollama in Settings, as a person sees them. The program answers each state itself in tests/test_ollama_setup.py; here the answer is
 * made up, so that every state can be seen on any computer, whatever is installed on it. Nothing is downloaded. */
import AxeBuilder from '@axe-core/playwright';
import { picture } from './pictures';
import { expect, test } from './server';

const BASE = { download: 'https://ollama.com/download', library: 'https://ollama.com/library', problem: '' };
const STATES = {
  missing: { ...BASE, state: 'missing', title: 'Ollama is not installed', models: [], steps: ['Download Ollama from its own website. It is free and runs on this computer only.', 'Install it, then open it once.', 'Come back here and choose Check again.'] },
  stopped: { ...BASE, state: 'stopped', title: 'Ollama is installed but not running', models: [], steps: ['Open Ollama from the Start menu. A small llama appears beside the clock when it runs.', 'If you start it from a terminal instead, type: ollama serve', 'Come back here and choose Check again.'] },
  empty: { ...BASE, state: 'empty', title: 'Ollama is running, but it has no model yet', models: [], steps: ['Choose a model in the Ollama library. A small one is enough to start, and it needs no graphics card. Its page says how big the download is.', 'Download it in the Ollama window, or type in a terminal: ollama pull and the name of the model.', 'Come back here and choose Check again.'] },
  ready: { ...BASE, state: 'ready', title: 'Ollama is ready', models: [{ name: 'small-model:1b', size: 1_300_000_000 }, { name: 'tiny-model:latest', size: 640_000_000 }], steps: ['Choose Use for Ollama, then pick a model.'] },
} as const;

for (const theme of ['light', 'dark']) for (const [name, answer] of Object.entries(STATES)) {
  test(`Settings says: ${answer.title}, ${theme}`, async ({ app }) => {
    await app.evaluate(async (v) => fetch('/api/preferences/appearance.theme', { method: 'PUT', headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: JSON.stringify({ value: v }) }).then((r) => r.status), theme);
    await app.route('**/api/local-model', (route) => route.fulfill({ json: answer }));
    await app.goto(new URL('/settings?group=Assistant', app.url()).href);
    const box = app.getByRole('group', { name: 'Models on this computer' });
    await expect(box.getByText(answer.title)).toBeVisible();
    for (const step of answer.steps) await expect(box.getByText(step)).toBeVisible();
    await expect(box.getByRole('button', { name: 'Check again' })).toBeVisible();
    await expect(box.getByRole('link', { name: 'Get Ollama' })).toHaveCount(name === 'missing' ? 1 : 0);
    await expect(box.getByRole('link', { name: /Ollama library/ })).toHaveCount(name === 'empty' ? 1 : 0);
    await expect(box.getByRole('list', { name: 'Models found' }).getByRole('listitem')).toHaveCount(answer.models.length);
    if (name === 'ready') { await expect(box.getByText('1.3 GB')).toBeVisible(); await expect(box.getByText('640 MB')).toBeVisible(); }
    await box.scrollIntoViewIfNeeded();
    await app.waitForTimeout(350);
    await picture(app, 'interactions', `local-model-${name}-${theme}`);
    const result = await new AxeBuilder({ page: app }).exclude('[data-tabster-dummy]').withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
    expect(result.violations.map((v) => `${v.id} ${v.nodes[0]?.target.join(' ')}`)).toEqual([]);
  });
}
test('Check again asks once more', async ({ app }) => {
  let now: typeof STATES.stopped | typeof STATES.ready = STATES.stopped;
  await app.route('**/api/local-model', (route) => route.fulfill({ json: now }));
  await app.goto(new URL('/settings?group=Assistant', app.url()).href);
  const box = app.getByRole('group', { name: 'Models on this computer' });
  await expect(box.getByText('Ollama is installed but not running')).toBeVisible();
  now = STATES.ready;
  await box.getByRole('button', { name: 'Check again' }).click();
  await expect(box.getByText('Ollama is ready')).toBeVisible();
});
