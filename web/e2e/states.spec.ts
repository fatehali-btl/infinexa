/** What opens on top of the pages, and a chat with an answer, on a wide window and on a phone. Pages themselves are in looks.spec.ts. */
import AxeBuilder from '@axe-core/playwright';
import type { Page } from '@playwright/test';
import { picture } from './pictures';
import { expect, test } from './server';

async function look(app: Page, name: string) {
  await app.waitForTimeout(350);
  await picture(app, 'interactions', name);
  const result = await new AxeBuilder({ page: app }).exclude('[data-tabster-dummy]').withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
  expect(result.violations.map((v) => `${name} ${v.id} ${v.nodes[0]?.target.join(' ')} ${v.nodes[0]?.failureSummary ?? ''}`)).toEqual([]);
}
for (const theme of ['light', 'dark']) {
  test(`dialogs, menus and an answered chat, ${theme}`, async ({ app }) => {
    await app.evaluate(async (v) => fetch('/api/preferences/appearance.theme', { method: 'PUT', headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: JSON.stringify({ value: v }) }).then((r) => r.status), theme);
    await app.goto(new URL('/chat', app.url()).href);
    const box = app.getByRole('textbox', { name: 'Message' });
    await box.fill('Check my websites every 5 minutes and tell me when one is slow.');
    await expect(app.getByRole('button', { name: 'Send' })).toBeEnabled();
    await look(app, `ready-to-send-${theme}`);
    await app.getByRole('button', { name: 'Send' }).click();
    await expect(app.getByRole('button', { name: 'Save as app' }).or(app.getByRole('button', { name: /Save/ })).first()).toBeVisible();
    // Every column of the addresses, and the button to remove one, can be seen without moving the table, in the chat and in the panel.
    await app.getByRole('tab', { name: 'Setup' }).click();
    const tables = app.getByRole('table', { name: 'Addresses' });
    await expect(tables).toHaveCount(2);
    for (const t of await tables.all()) expect(await t.evaluate((x) => { const y = x.parentElement; return y ? y.scrollWidth - y.clientWidth : -1; })).toBe(0);
    await look(app, `answered-${theme}`);
    await app.keyboard.press('Control+K');
    await expect(app.getByRole('listbox', { name: 'Results' })).toBeVisible();
    await look(app, `search-${theme}`);
    await app.keyboard.press('Escape');
    await app.goto(new URL('/extensions', app.url()).href);
    await app.getByRole('button', { name: 'Connect MCP server' }).click();
    await look(app, `dialog-${theme}`);
    await app.keyboard.press('Escape');
    await app.goto(new URL('/apps', app.url()).href);
    await app.getByRole('button', { name: 'New app' }).click();
    await look(app, `menu-${theme}`);
    await app.keyboard.press('Escape');
    await app.getByRole('button', { name: /^Profile of/ }).click();
    await look(app, `profile-${theme}`);
    await app.keyboard.press('Escape');
    await app.getByRole('button', { name: 'Notifications' }).click();
    await look(app, `notifications-${theme}`);
    await app.keyboard.press('Escape');
    // On a phone every place is reachable: five at the bottom, the others behind More.
    await app.setViewportSize({ width: 375, height: 780 });
    await app.goto(new URL('/chat', app.url()).href);
    const nav = app.getByRole('navigation', { name: 'Main' });
    await expect(nav.getByRole('button')).toHaveCount(5);
    await nav.getByRole('button', { name: /^More/ }).click();
    await expect(app.getByRole('menuitem')).toHaveCount(9);
    await look(app, `phone-more-${theme}`);
    await app.getByRole('menuitem', { name: 'Approvals' }).click();
    await expect(app).toHaveURL(/\/approvals$/);
    await app.goto(new URL('/chat', app.url()).href);
    await box.fill('Hello');
    // Send stays in the line of the other controls, inside the box.
    const [send, attach] = [await app.getByRole('button', { name: 'Send' }).boundingBox(), await app.getByRole('button', { name: 'Attach text files' }).boundingBox()];
    expect(Math.abs((send?.y ?? 0) - (attach?.y ?? 99))).toBeLessThan(8);
    expect(send?.x).toBeGreaterThan(200);
    await look(app, `phone-ready-to-send-${theme}`);
  });
}
