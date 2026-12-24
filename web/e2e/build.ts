import type { Locator, Page } from '@playwright/test';
import { expect } from './server';

/** Asks for an app and waits for the draft. */
export async function ask(app: Page, words: string): Promise<Locator> {
  await app.goto(new URL('/chat', app.url()).href);
  await app.getByLabel('Message', { exact: true }).fill(words);
  await app.keyboard.press('Enter');
  const draft = app.getByRole('region', { name: 'App from this chat' });
  await expect(draft).toBeVisible();
  return draft;
}
export const type = (where: Page | Locator, name: string, value: string) => where.getByRole('textbox', { name, exact: true }).first().fill(value);
/** Saves the draft, looks at the approval and agrees to it. */
export async function approve(app: Page, draft: Locator) {
  await expect(draft.getByText('Still missing')).toHaveCount(0);
  await draft.getByRole('button', { name: 'Save as App' }).click();
  await app.getByRole('button', { name: 'Approve', exact: true }).click();
  await expect(app.getByRole('button', { name: 'Run now' })).toBeEnabled();
}
export async function run(app: Page): Promise<Locator> {
  await app.getByRole('button', { name: 'Run now' }).click();
  return app.getByRole('table').first();
}
