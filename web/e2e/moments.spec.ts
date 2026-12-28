/** What a page looks like while it loads, when there is nothing, when something fails, and under the pointer or the keyboard. */
import type { Page } from '@playwright/test';
import { picture } from './pictures';
import { expect, test } from './server';

const THEMES = ['light', 'dark'] as const;
const call = (app: Page, method: string, path: string, body: object) => app.evaluate(async ([m, p, b]) => (await fetch(`/api/${p}`, { method: m as string, headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(b) })).json() as Promise<{ id: string }>, [method, path, body] as const);
const dress = async (app: Page, theme: string) => { await call(app, 'PUT', 'preferences/appearance.theme', { value: theme }); };
const visit = async (app: Page, path: string) => { await app.goto(new URL(path, app.url()).href); await app.getByRole('main').getByRole('heading').first().waitFor(); await app.waitForLoadState('networkidle').catch(() => undefined); };

test('pages without anything say what to do, and how far they are', async ({ app }) => {
  for (const theme of THEMES) {
    await dress(app, theme);
    for (const [name, path] of [['home', '/'], ['apps', '/apps'], ['projects', '/projects'], ['automations', '/automations'], ['activity', '/activity'], ['approvals', '/approvals']] as const) {
      await visit(app, path);
      expect((await app.getByRole('main').innerText()).length, name).toBeGreaterThan(40);
      await picture(app, `desktop/${theme}`, `${name}-empty`);
    }
    // An answer that takes long.
    let go = () => { /* set below */ };
    const later = new Promise<void>((done) => { go = done; });
    await app.route('**/api/templates*', async (r) => { await later; await r.continue().catch(() => undefined); });
    await app.goto(new URL('/templates', app.url()).href);
    await expect(app.getByRole('progressbar').first()).toBeVisible();
    await picture(app, 'interactions', `loading-${theme}`);
    go();
    await expect(app.getByRole('progressbar')).toHaveCount(0);
    await app.unrouteAll({ behavior: 'wait' });
    // An answer that says no.
    await app.route('**/api/templates*', (r) => r.fulfill({ status: 500, contentType: 'application/json', body: '{"message":"The templates could not be read."}' }));
    await app.goto(new URL('/templates', app.url()).href);
    await expect(app.getByRole('main').getByText('The templates could not be read.')).toBeVisible();
    await picture(app, 'interactions', `error-${theme}`);
    await app.unrouteAll({ behavior: 'wait' });
    // Also by itself, as soon as anything changes on the server.
    await app.getByRole('button', { name: 'Try again' }).click({ timeout: 3000 }).catch(() => undefined);
    await expect(app.getByRole('main').getByRole('heading').first()).toBeVisible();
  }
});

test('hover, focus, open lists, tabs, switches and a failed run are shown as such', async ({ app }) => {
  const found = await app.evaluate(async () => (await (await fetch('/api/templates')).json()) as { id: string; definition: { name: string }; values: object }[]);
  const first = found[0];
  if (!first) throw new Error('There are no templates.');
  const made = (await call(app, 'POST', 'apps', { definition: first.definition, values: first.values })).id;
  // A real failure: a website at an address where nothing listens.
  const broken = { format: 'infinexa-app/1', name: 'Check the shop', description: 'Looks whether the shop answers', icon: 'globe', inputs: [], trigger: { kind: 'manual' }, steps: [{ id: 'look', capability: 'web.check', params: { url: 'http://127.0.0.1:9/' } }], view: [{ title: 'Overview', blocks: [{ component: 'summary' }, { component: 'results', title: 'Results' }] }] };
  const failing = await call(app, 'POST', 'apps', { definition: broken, values: {} });
  for (const theme of THEMES) {
    await dress(app, theme);
    await visit(app, '/apps');
    await app.getByRole('button', { name: 'New app' }).hover();
    await picture(app, 'interactions', `hover-button-${theme}`);
    await app.getByRole('button', { name: 'Search or run a command' }).or(app.getByRole('banner').getByRole('button').first()).first().focus();
    await app.keyboard.press('Tab');
    await expect(app.locator(':focus')).toBeVisible();
    await picture(app, 'interactions', `focus-${theme}`);
    await app.getByRole('banner').getByRole('button').nth(3).hover();
    await expect(app.getByRole('tooltip').first()).toBeVisible();
    await picture(app, 'interactions', `tooltip-${theme}`);
    await app.getByRole('button', { name: /^More for/ }).first().click();
    await expect(app.getByRole('menu')).toBeVisible();
    await picture(app, 'interactions', `app-menu-${theme}`);
    await app.keyboard.press('Escape');
    await visit(app, '/settings?group=Notifications');
    await app.getByRole('switch').first().focus();
    await picture(app, 'interactions', `switches-${theme}`);
    await visit(app, `/apps/${made}`);
    await app.getByRole('tab').nth(1).click();
    await picture(app, 'interactions', `app-setup-${theme}`);
    expect(failing).toHaveProperty('id');
    await visit(app, `/apps/${failing.id}`);
    const approve = app.getByRole('button', { name: 'Approve', exact: true });
    if (await approve.isVisible()) {
      await approve.click();
      await app.getByRole('button', { name: 'Run now' }).click();
    }
    await expect(app.getByText('Failed').first()).toBeVisible();
    await expect(app.getByText(/could not be reached\. Check the address/).first()).toBeVisible();
    await picture(app, 'interactions', `run-failed-${theme}`);
  }
});
