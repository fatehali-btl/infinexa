/** How fast words travel from the provider to the screen, how even they come, and what a long chat costs. The numbers go to .work/checks/streaming.json. */
import { execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import type { Page } from '@playwright/test';
import { numbered, SlowModel } from './model';
import { expect, python, test } from './server';

const LONG = `
import sys
from pathlib import Path
from infinexa.kernel import places
from infinexa.persistence.conversations import Conversations
from infinexa.persistence.database import FILE, Database
kept = Conversations(Database(places.data_folder() / FILE))
for n in range(1, 201):
    kept.add(sys.argv[1], 'user', f'Question number {n}. ' + 'What does this step do with the files that it finds? ' * 2)
    code = '\\n'.join(f'Get-ChildItem -Path $folder | Where-Object Length -gt {k}' for k in range(8))
    kept.add(sys.argv[1], 'assistant', f'It **copies** them.\\n\\n1. Looks at the folder\\n2. Copies what is new\\n\\n\\x60\\x60\\x60powershell\\n{code}\\n\\x60\\x60\\x60\\n\\n| Step | Result |\\n|---|---|\\n| Copy | Good |\\n\\nAnswer number {n}', {'by': 'Test'})
`;
const out = resolve(import.meta.dirname, '../../.work/checks');
const found: Record<string, unknown> = {};
const middle = (x: number[]) => [...x].sort((a, b) => a - b)[Math.floor(x.length / 2)] ?? 0;
const high = (x: number[]) => [...x].sort((a, b) => a - b)[Math.floor(x.length * 0.95)] ?? 0;
/** Notes the moment at which each numbered word is painted. */
const watch = (app: Page) => app.evaluate(() => {
  const seen: Record<string, number> = {}; const paints: number[] = []; let last = 0; let longest = 0; let frames = 0; let before = performance.now();
  Object.assign(window, { seen, paints, slowest: () => longest, frames: () => frames });
  const look = (now: number) => {
    longest = Math.max(longest, now - before); before = now; frames += 1;
    const all = document.querySelector('main')?.textContent.match(/w\d{4}/g) ?? [];
    const top = Number(all.at(-1)?.slice(1) ?? 0);
    if (top > last) { paints.push(Date.now()); for (let n = last + 1; n <= top; n++) seen[`w${String(n).padStart(4, '0')}`] = Date.now(); last = top; }
    requestAnimationFrame(look);
  };
  requestAnimationFrame(look);
});
const send = async (app: Page, text: string) => { await app.getByLabel('Message', { exact: true }).fill(text); await app.keyboard.press('Enter'); return Date.now(); };

test.use({ trace: 'off' });
test('from the provider to the screen', async ({ app }) => {
  const model = await SlowModel.start();
  await model.use(app);
  for (const [name, count, wait, per] of [['steady', 200, 30, 1], ['fast', 1500, 5, 3]] as const) {
    model.plan = () => numbered(1, count, wait, per);
    await app.goto(new URL('/chat', app.url()).href);
    await expect(app.getByLabel('Who answers')).toHaveValue('openai');
    await app.waitForTimeout(1500); // A person writes at least this long. Meanwhile the program loads what it needs.
    await watch(app);
    const at = await send(app, `Please count, ${name}`);
    await expect(app.getByText(`w${String(count).padStart(4, '0')}`)).toBeVisible({ timeout: 60_000 });
    const got = await app.evaluate(() => { const w = window as unknown as { seen: Record<string, number>; paints: number[]; slowest: () => number }; return { seen: w.seen, paints: w.paints, slowest: w.slowest() }; });
    const delays = model.last.sent.map((s) => (got.seen[s.text.trim().split(' ')[0] ?? ''] ?? 0) - s.at);
    const gaps = got.paints.slice(1).map((t, n) => t - (got.paints[n] ?? t));
    const seconds = ((got.paints.at(-1) ?? 0) - (got.paints[0] ?? 0)) / 1000;
    found[name] = { 'request to provider, ms': model.last.asked - at, 'provider first piece, ms': (model.last.sent[0]?.at ?? 0) - model.last.asked, 'first words on screen after sending, ms': (got.paints[0] ?? 0) - at,
      'piece to screen, ms, median and 95 %': [middle(delays), high(delays)], 'updates per second': Math.round(got.paints.length / seconds * 10) / 10, 'gap between updates, ms, median and 95 %': [middle(gaps), high(gaps)], 'longest frame, ms': Math.round(got.slowest) };
  }
  // Stopping, before the first word and in the middle.
  const stops: number[] = []; const closes: number[] = [];
  for (const n of [0, 5, 0, 5, 0, 5]) {
    model.plan = () => [...numbered(1, n, 5), { hold: new Promise(() => undefined) }];
    await app.goto(new URL('/chat', app.url()).href);
    const calls = model.calls.length;
    await send(app, 'Stop me');
    await expect.poll(() => model.calls.length).toBe(calls + 1);
    if (n) await expect(app.getByText('w0005')).toBeVisible();
    const stop = app.getByRole('button', { name: 'Stop', exact: true });
    await expect(stop).toBeEnabled();
    const took = await stop.evaluate((x: HTMLElement) => new Promise<number>((done) => {
      const from = performance.now(); x.click();
      const look = () => { if (document.querySelector('main')?.textContent.includes('You stopped this answer')) done(performance.now() - from); else requestAnimationFrame(look); };
      look();
    }));
    stops.push(took);
    const at = Date.now() - took;
    await expect.poll(() => model.last.closed, { intervals: [5] }).toBeGreaterThan(0);
    closes.push(model.last.closed - at);
  }
  found.stop = { 'click to free chat, ms, median and worst': [Math.round(middle(stops)), Math.round(Math.max(...stops))], 'click to closed connection, ms, median and worst': [Math.round(middle(closes)), Math.round(Math.max(...closes))] };
  await model.stop();
  mkdirSync(out, { recursive: true });
  writeFileSync(join(out, `streaming${process.env.MEASURE ?? ''}.json`), JSON.stringify(found, null, 1));
});

/** A chat with 400 messages, made in the storage of the test, as a person would have it after weeks. */
test('a long chat', async ({ app, studio }) => {
  const model = await SlowModel.start();
  await model.use(app);
  const ident = (await app.evaluate(async () => (await (await fetch('/api/chats', { method: 'POST', headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: '{}' })).json()) as { id: string })).id;
  execFileSync(python, ['-c', LONG, ident], { env: { ...process.env, INFINEXA_HOME: studio.home, PYTHONPATH: resolve(import.meta.dirname, '../../src') }, windowsHide: true });
  const session = await app.context().newCDPSession(app);
  const memory = async () => { await session.send('HeapProfiler.collectGarbage'); const { metrics } = await session.send('Performance.getMetrics'); const of = (n: string) => metrics.find((m) => m.name === n)?.value ?? 0; return { mb: Math.round(of('JSHeapUsedSize') / 1e5) / 10, nodes: of('Nodes') }; };
  await session.send('Performance.enable');
  const empty = await memory();
  const from = Date.now();
  await app.goto(new URL(`/chat/${ident}`, app.url()).href);
  await expect(app.getByText('Answer number 200')).toBeInViewport();
  const opened = Date.now() - from;
  const full = await memory();
  await watch(app);
  model.plan = () => numbered(1, 600, 10, 2);
  const at = await send(app, 'And now a long one');
  await expect(app.getByText('w0600')).toBeInViewport({ timeout: 60_000 });
  const got = await app.evaluate(() => { const w = window as unknown as { seen: Record<string, number>; paints: number[]; slowest: () => number }; return { seen: w.seen, paints: w.paints, slowest: w.slowest() }; });
  const delays = model.last.sent.map((s) => (got.seen[s.text.trim().split(' ')[0] ?? ''] ?? 0) - s.at);
  writeFileSync(join(out, `long${process.env.MEASURE ?? ''}.json`), JSON.stringify({ messages: 400, 'open, ms': opened, 'memory of the page, MB, empty, full, after the answer': [empty.mb, full.mb, (await memory()).mb], 'elements': [empty.nodes, full.nodes],
    'first words after sending, ms': (got.paints[0] ?? 0) - at, 'piece to screen, ms, median and 95 %': [middle(delays), high(delays)], 'updates per second': Math.round(got.paints.length / (((got.paints.at(-1) ?? 0) - (got.paints[0] ?? 0)) / 1000)), 'longest frame, ms': Math.round(got.slowest) }, null, 1));
  await model.stop();
});
