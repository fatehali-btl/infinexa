import { readdirSync } from 'node:fs';
import { join } from 'node:path';
import { defineConfig } from '@playwright/test';

// The files that take longest start first, so that no worker is left with one of them at the end. Measured on 2026-12-31 (sum of the seconds of all tests of the file).
const SLOWEST = ['sizes', 'looks', 'streaming', 'journey', 'projects'];
const rank = (f: string) => {
  const at = SLOWEST.indexOf(f.replace('.spec.ts', ''));
  return at < 0 ? SLOWEST.length : at;
};
const files = readdirSync(join(import.meta.dirname, 'e2e'))
  .filter((f) => f.endsWith('.spec.ts'))
  .sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));

/** Each test file starts its own server with its own empty data folder, so files can run at the same time. */
export default defineConfig<object, { file: string }>({
  testDir: 'e2e',
  outputDir: '../.work/e2e',
  timeout: 90_000,
  expect: { timeout: 15_000 },
  workers: 6,
  retries: 0,
  projects: files.map((file) => ({ name: file.replace('.spec.ts', ''), testMatch: file, use: { file } })),
  reporter: [['list']],
  // Never a visible browser, and never the profile of the person who works here: each context is new and empty.
  use: { actionTimeout: 15_000, channel: 'msedge', headless: true, viewport: { width: 1360, height: 860 }, screenshot: 'only-on-failure', trace: 'retain-on-failure' },
});
