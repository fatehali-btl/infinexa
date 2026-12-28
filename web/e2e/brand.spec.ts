import { expect, test } from './server';

test('the tab, the icon and the installed app carry the name of the product', async ({ app }) => {
  await expect(app).toHaveTitle('Home – Infinexa');
  const icon = await app.request.get(new URL((await app.locator('link[rel=icon]').getAttribute('href')) ?? '', app.url()).href);
  expect(icon.headers()['content-type']).toBe('image/png');
  const manifest = await app.request.get(new URL((await app.locator('link[rel=manifest]').getAttribute('href')) ?? '', app.url()).href);
  const { name, icons } = await manifest.json() as { name: string; icons: { src: string }[] };
  expect(name).toBe('Infinexa');
  expect((await app.request.get(new URL(icons[0]?.src ?? '', app.url()).href)).headers()['content-type']).toBe('image/png');
});

test('signing in and About say what it is', async ({ app, browser, studio }) => {
  await app.goto(new URL('/settings?group=About', app.url()).href);
  const about = app.getByRole('main');
  await expect(about.getByRole('heading', { name: 'Infinexa' })).toBeVisible();
  await expect(about.getByText('Describe it. Build it. Automate it.')).toBeVisible();
  const stranger = await browser.newContext();
  const page = await stranger.newPage();
  await page.goto(new URL('/', studio.address).href);
  await expect(page.getByRole('heading', { name: 'Infinexa' })).toBeVisible();
  await expect(page.getByText('Describe it. Build it. Automate it.')).toBeVisible();
  await stranger.close();
});
