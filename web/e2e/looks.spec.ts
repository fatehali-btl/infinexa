import AxeBuilder from '@axe-core/playwright';
import { picture, shots } from './pictures';
import { expect, test } from './server';

test.describe.configure({ mode: 'parallel' });
const PAGES = ['/', '/chat', '/apps', '/projects', '/automations', '/activity', '/approvals', '/templates', '/extensions', '/connections', '/devices', '/settings', '/settings?group=Appearance', '/settings?find=time', '/settings?group=Shortcuts', '/settings?group=People', '/settings?group=Assistant', '/settings?group=Privacy', '/settings?group=Notifications', '/settings?group=Records', '/settings?group=System', '/settings?group=About', '/help', '/components'];
for (const theme of ['light', 'dark', 'contrast'] as const) {
  // In halves, because each page is looked at closely.
  for (const half of [0, 1]) test(`every page is accessible, ${theme} ${half + 1}`, async ({ app }) => {
    test.skip(!!shots && theme !== 'contrast', 'sizes.spec.ts takes these pictures.');
    const call = (value: string) => app.evaluate(async (v) => (await fetch('/api/preferences/appearance.theme', { method: 'PUT', headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: JSON.stringify({ value: v }) })).status, value);
    expect(await call(theme)).toBe(200);
    const found: string[] = [];
    // An app with its steps, where most of the controls are.
    const made = await app.evaluate(async () => { const headers = { 'X-Infinexa': '1', 'Content-Type': 'application/json' }; const t = ((await (await fetch('/api/templates')).json()) as { id: string; definition: object; values: object }[]).find((x) => x.id === 'websites'); return ((await (await fetch('/api/apps', { method: 'POST', headers, body: JSON.stringify({ definition: t?.definition, values: t?.values, note: '' }) })).json()) as { id: string }).id; });
    for (const path of [...PAGES.filter((_, n) => n % 2 === half), ...(half ? [`/apps/${made}`] : [])]) {
      await app.goto(new URL(path, app.url()).href);
      await app.getByRole('main').getByRole('heading').first().waitFor();
      if (path.endsWith(made)) { await app.getByRole('button', { name: 'Technical view' }).click(); await app.locator('.react-flow__node').first().waitFor(); await app.getByLabel('Step', { exact: true }).selectOption({ index: 1 }); }
      await app.waitForLoadState('networkidle').catch(() => undefined);
      if (theme === 'contrast') await picture(app, 'interactions', `contrast${path.endsWith(made) ? '-app-steps' : path.replace(/\W+/g, '-').replace(/-$/, '-home')}`.toLowerCase());
      const result = await new AxeBuilder({ page: app })
        // Fluent UI puts these markers around groups. They pass the focus on and never keep it.
        .exclude('[data-tabster-dummy]').withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
      for (const v of result.violations) found.push(`${path} ${v.id}: ${v.nodes.slice(0, 3).map((n) => `${n.target.join(' ')} ${n.failureSummary?.split('\n')[1] ?? ''}`).join(' | ')}`);
    }
    expect(found).toEqual([]);
  });
}
for (const [name, width, height, theme] of [['phone', 375, 780, 'light'], ['phone-dark', 375, 780, 'dark'], ['tablet', 820, 1100, 'light'], ['zoomed', 680, 430, 'dark']] as const) {
  test(`nothing is cut off, ${name}`, async ({ app }) => {
    test.skip(!!shots, 'sizes.spec.ts takes these pictures.');
    // Named here, because the tests of one file share a server and with it the theme that another one chose.
    await app.evaluate(async (v) => fetch('/api/preferences/appearance.theme', { method: 'PUT', headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: JSON.stringify({ value: v }) }).then((r) => r.status), theme);
    await app.setViewportSize({ width, height });
    for (const path of PAGES) {
      await app.goto(new URL(path, app.url()).href);
      await app.getByRole('main').getByRole('heading').first().waitFor();
      const over = await app.evaluate(() => {
        const main = document.querySelector('main');
        const frame = [...document.querySelectorAll('main, header, header > *')].map((x) => x.getBoundingClientRect().right - innerWidth);
        return Math.max(main ? main.scrollWidth - main.clientWidth : 0, ...frame);
      });
      await app.waitForLoadState('networkidle').catch(() => undefined);
      expect(over, path).toBeLessThanOrEqual(1);
      // Labels of the navigation and states with their reasons are read in full.
      const cut = await app.evaluate(() => [...document.querySelectorAll('nav[aria-label="Main"] button, main .fui-Card span')].filter((x) => { const b = x.getBoundingClientRect(); if (!x.textContent || !b.width || b.right <= innerWidth + 1) return false; for (let up = x.parentElement; up; up = up.parentElement) if (up.scrollWidth > up.clientWidth + 1 && /auto|scroll/.test(getComputedStyle(up).overflowX)) return false; return true; }).map((x) => x.textContent));
      expect(cut, path).toEqual([]);
    }
  });
}
