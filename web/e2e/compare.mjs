/** Looks at new pictures and compares them with the ones they replace: node e2e/compare.mjs <new folder> <old folder>
 * The hidden browser reads the files, so no other program is needed. It writes one line of JSON. */
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { chromium } from '@playwright/test';

const [, , fresh, kept] = process.argv;
const files = readdirSync(fresh, { recursive: true, encoding: 'utf8' }).filter((f) => f.endsWith('.png'));
const browser = await chromium.launch({ channel: 'msedge', headless: true });
const found = {};
const inPage = async ([now, before]) => {
  const read = async (data) => {
    const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob());
    const canvas = new OffscreenCanvas(image.width, image.height);
    const to = canvas.getContext('2d', { willReadFrequently: true });
    to.drawImage(image, 0, 0);
    return { width: image.width, height: image.height, data: to.getImageData(0, 0, image.width, image.height).data };
  };
  const a = await read(now);
  const colours = new Set();
  for (let i = 0; i < a.data.length && colours.size < 12; i += 4 * 97) colours.add((a.data[i] << 16) | (a.data[i + 1] << 8) | a.data[i + 2]);
  let changed = 1;
  if (before) {
    const b = await read(before);
    if (a.width === b.width && a.height === b.height) {
      let n = 0;
      for (let i = 0; i < a.data.length; i += 4) if (Math.abs(a.data[i] - b.data[i]) + Math.abs(a.data[i + 1] - b.data[i + 1]) + Math.abs(a.data[i + 2] - b.data[i + 2]) > 48) n++;
      changed = n / (a.width * a.height);
    }
  }
  return { width: a.width, height: a.height, colours: colours.size, changed };
};
const rest = [...files];
await Promise.all([0, 1, 2, 3].map(async () => {
  const page = await browser.newPage();
  for (let file = rest.pop(); file; file = rest.pop()) {
    const old = join(kept, file);
    try {
      found[file.replaceAll('\\', '/')] = await page.evaluate(inPage, [readFileSync(join(fresh, file)).toString('base64'), existsSync(old) ? readFileSync(old).toString('base64') : null]);
    } catch (e) { found[file.replaceAll('\\', '/')] = { problem: String(e).slice(0, 200) }; }
  }
}));
await browser.close();
console.log(JSON.stringify(found));
