/** Pictures of what a person really sees. They are written only when SHOTS names a folder, which scripts/gallery.py does.
 * The folders and names here are those of .work/screenshots, so a picture of the same place always replaces the earlier one. */
import { writeFileSync } from 'node:fs';
import { homedir, hostname, userInfo } from 'node:os';
import { join } from 'node:path';
import type { Page } from '@playwright/test';

export const shots = process.env.SHOTS ?? '';
/** Only these pages, when a change concerns only them. */
export const wanted = (page: string) => !process.env.SHOTS_PAGES || process.env.SHOTS_PAGES.split(',').some((x) => page === x || page.startsWith(`${x}-`));
type Theme = 'light' | 'dark';
export type Place = `desktop/${Theme}` | `tablet/${Theme}` | `mobile/${Theme}` | 'interactions';

const PRIVATE = [userInfo().username, hostname(), homedir()].filter((x) => x.length > 2).map((x) => x.toLowerCase());
/** Nothing of the person at this computer may be in a picture. Better no picture than one with a name. */
async function harmless(app: Page) {
  const text = (await app.evaluate(() => [document.title, document.body.innerText, ...[...document.querySelectorAll<HTMLInputElement>('input, textarea')].map((x) => x.value)].join('\n'))).toLowerCase();
  const found = [...PRIVATE.filter((x) => text.includes(x)).map(() => 'the name of the person, the computer or a home folder'), ...(text.match(/[\w.+-]+@[\w-]+\.[\w.]+/g) ?? []).filter((x) => !/@(example\.|.*\.invalid|.*\.test)/.test(x)).map(() => 'an e-mail address')];
  if (found.length) throw new Error(`This picture would show ${found[0]}. Page: ${new URL(app.url()).pathname}`);
}
export async function picture(app: Page, place: Place, name: string) {
  if (!shots) return;
  await harmless(app);
  // A menu that is still fading in says nothing about how it looks. What moves for ever is left alone.
  await app.evaluate(async () => { await Promise.race([Promise.allSettled(document.getAnimations().filter((x) => x.effect?.getComputedTiming().endTime !== Infinity).map((x) => x.finished)), new Promise((done) => setTimeout(done, 1500))]); });
  await app.screenshot({ path: join(shots, place, `${name}.png`), animations: 'allow' });
}
/** Records the page as it really was, with the times at which the browser drew it. The browser also makes the film, so nothing else is needed. */
export async function record(app: Page, name: string): Promise<() => Promise<void>> {
  const session = await app.context().newCDPSession(app);
  const frames: { at: number; data: string }[] = [];
  session.on('Page.screencastFrame', (f) => { frames.push({ at: (f.metadata.timestamp ?? 0) * 1000, data: f.data }); void session.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => undefined); });
  await session.send('Page.startScreencast', { format: 'jpeg', quality: 85, everyNthFrame: 2 });
  return async () => {
    await harmless(app);
    await session.send('Page.stopScreencast');
    const film = await app.context().newPage();
    const made = await film.evaluate(async (all) => {
      const images = await Promise.all(all.map(async (f) => ({ at: f.at, image: await createImageBitmap(await (await fetch(`data:image/jpeg;base64,${f.data}`)).blob()) })));
      const first = images[0];
      if (!first) return '';
      const canvas = document.createElement('canvas');
      canvas.width = first.image.width; canvas.height = first.image.height;
      const to = canvas.getContext('2d');
      const parts: Blob[] = [];
      const recorder = new MediaRecorder(canvas.captureStream(30), { mimeType: 'video/webm', videoBitsPerSecond: 3_000_000 });
      recorder.ondataavailable = (e) => parts.push(e.data);
      const over = new Promise((done) => { recorder.onstop = done; });
      to?.drawImage(first.image, 0, 0);
      recorder.start();
      const began = performance.now();
      for (const f of images) { await new Promise((done) => setTimeout(done, Math.max(0, f.at - first.at - (performance.now() - began)))); to?.drawImage(f.image, 0, 0); }
      await new Promise((done) => setTimeout(done, 1000));
      recorder.stop();
      await over;
      return new Promise<string>((done) => { const r = new FileReader(); r.onload = () => done((r.result as string).split(',')[1] ?? ''); r.readAsDataURL(new Blob(parts)); });
    }, frames);
    await film.close();
    if (frames.length < 20 || !made) throw new Error(`The recording has only ${frames.length} frames.`);
    writeFileSync(join(shots, 'interactions', `${name}.webm`), Buffer.from(made, 'base64'));
  };
}
/** A sequence of one interaction: interactions/<what>-<step>.png */
export const pictures = (app: Page, what: string) => (step: string) => picture(app, 'interactions', `${what}-${step}`);
