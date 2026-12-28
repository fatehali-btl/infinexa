import { copyFileSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { expect, test } from '@playwright/test';

// The gallery of scripts/gallery.py as a plain file, without the program: made-up pictures, real page.
const folder = mkdtempSync(join(tmpdir(), 'infinexa-gallery-'));
const dot = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==', 'base64');
const paths = ['desktop/light/chat.png', 'desktop/dark/chat.png', 'mobile/dark/chat.png', 'interactions/streaming-1-asked.png'];
const list = (updated: number) => writeFileSync(join(folder, 'gallery.js'), `window.gallery = ${JSON.stringify({
  updated, last: paths, removed: [], whole: updated, version: `0.0.${updated}`, commit: 'abc', changes: 0, build: 'xyz',
  files: Object.fromEntries(paths.map((p, n) => [p, { taken: 1, changed: n ? 1 : updated, new: false, width: 1366, height: 768, key: `${updated}`, size: 1 }])),
})};\n`);

test.beforeAll(() => {
  copyFileSync(resolve(import.meta.dirname, '../../scripts/gallery.html'), join(folder, 'index.html'));
  for (const p of paths) { mkdirSync(join(folder, p, '..'), { recursive: true }); writeFileSync(join(folder, p), dot); }
  list(2);
});
test.afterAll(() => { rmSync(folder, { recursive: true, force: true }); });

test('the gallery filters, enlarges, goes on, fills the screen and renews itself', async ({ page }) => {
  await page.goto(pathToFileURL(join(folder, 'index.html')).href);
  const cards = page.locator('.card');
  const press = (name: string) => page.getByRole('button', { name, exact: true }).click();
  await expect(cards).toHaveCount(4);
  await expect(page.getByRole('status')).toContainText('web build xyz');
  await press('Dark');
  await expect(cards).toHaveCount(2);
  await press('Mobile');
  await expect(cards).toHaveCount(1);
  await page.getByRole('group', { name: 'Theme' }).getByRole('button', { name: 'All' }).click();
  await page.getByRole('group', { name: 'Window' }).getByRole('button', { name: 'All' }).click();
  await page.getByLabel('Changed in the last capture').check();
  await expect(cards).toHaveCount(1);
  await page.getByLabel('Changed in the last capture').uncheck();
  await page.getByLabel('Search names').fill('streaming');
  await expect(cards).toHaveCount(1);
  await page.getByLabel('Search names').fill('');

  await cards.first().click();
  const facts = page.locator('#facts');
  await expect(facts).toContainText('1 of 4');
  await page.keyboard.press('ArrowRight');
  await expect(facts).toContainText('2 of 4');
  await press('Larger');
  await expect(page.locator('#size')).toHaveText('100 %');
  await press('Full screen');
  await expect.poll(() => page.evaluate(() => !!document.fullscreenElement)).toBe(true);
  await page.evaluate(() => document.exitFullscreen());
  await press('Close');

  // The command wrote a newer list while the page was open.
  list(3);
  await expect(page.getByRole('status')).toContainText('Version 0.0.3', { timeout: 10_000 });
});
