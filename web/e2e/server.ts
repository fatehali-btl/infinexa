/** A real server with its background process and an empty data folder for one test file. */
import { type ChildProcess, execFileSync, spawn } from 'node:child_process';
import { chmodSync, mkdirSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { type Page, test as base } from '@playwright/test';

const project = resolve(import.meta.dirname, '../..');
export const python = join(project, process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python');

// The keys that a test saved are in the store of Windows, under a name that belongs to its data folder alone. Only those are removed.
const FORGET = `
import pywintypes, win32cred
from infinexa.kernel import places
from infinexa.kernel.vault import PREFIX
own = places.profile(places.data_folder())
assert own != 'default', 'Never the keys of a person.'
try:
    left = win32cred.CredEnumerate(f'{PREFIX}{own}/*', 0)
except pywintypes.error as error:
    if error.winerror != 1168:
        raise
    left = ()
for one in left:
    win32cred.CredDelete(one['TargetName'], one['Type'], 0)
`;

export interface Studio { address: string; home: string; work: string }
export const test = base.extend<{ app: Page }, { file: string; studio: Studio }>({
  // Another file is another worker, so that no file finds the settings or apps of the one before.
  file: ['', { scope: 'worker', option: true }],
  studio: [async ({ browser, file }, provide) => {
    if (!browser.isConnected() || !file) throw new Error('There is no browser, or the configuration does not name the file.');
    // Not in Temp, which a scheduled task of this computer empties, and not in the project: nobody can walk into a repository when choosing a folder.
    const folder = mkdtempSync(join(process.env.LOCALAPPDATA ?? tmpdir(), 'infinexa-e2e-'));
    const home = join(folder, 'home');
    const work = join(folder, 'work');
    mkdirSync(home); mkdirSync(work);
    const env = { ...process.env, INFINEXA_HOME: home, PYTHONPATH: join(project, 'src'), PYTHONUNBUFFERED: '1', INFINEXA_QUIET: '1' };
    const child: ChildProcess = spawn(python, ['-m', 'infinexa', '--no-window'], { env, stdio: ['ignore', 'pipe', 'inherit'], windowsHide: true });
    const ticket = await new Promise<string>((done, fail) => {
      let text = '';
      child.stdout?.on('data', (d: Buffer) => { text += d.toString(); const found = /http\S+/.exec(text); if (found) done(found[0]); });
      child.once('exit', () => fail(new Error('The server ended.')));
    });
    try {
      await provide({ address: ticket, home, work });
    } finally {
      execFileSync(python, ['-m', 'infinexa', '--quit'], { env, timeout: 60_000, windowsHide: true });
      await new Promise<void>((done) => { if (child.exitCode !== null) done(); else child.once('exit', () => done()); });
      if (process.platform === 'win32') execFileSync(python, ['-c', FORGET], { env, timeout: 60_000, windowsHide: true });
      // Git makes its objects read-only, and Windows does not delete those.
      for (const name of readdirSync(folder, { recursive: true, encoding: 'utf8' })) if (name.includes('objects')) chmodSync(join(folder, name), 0o666);
      // The background process lets go of its lock a moment before it is gone.
      for (let n = 0; ; n++) {
        try { rmSync(folder, { recursive: true, force: true }); break; } catch (e) { if (n === 50) throw e; await new Promise((done) => setTimeout(done, 100)); }
      }
    }
  }, { scope: 'worker' }],
  // One sign-in for all tests of a file: a ticket works once.
  app: async ({ studio, browser }, provide) => {
    const state = join(studio.home, 'e2e-session.json');
    const first = !signedIn.has(studio.address);
    const context = await browser.newContext(first ? {} : { storageState: state });
    const page = await context.newPage();
    const problems: string[] = [];
    page.on('pageerror', (e) => problems.push(e.message));
    page.on('console', (m) => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) problems.push(m.text()); });
    await page.goto(first ? studio.address : new URL('/', studio.address).href);
    await page.getByRole('navigation', { name: 'Main' }).waitFor();
    if (first) { await context.storageState({ path: state }); signedIn.add(studio.address); }
    await provide(page);
    await context.close();
    if (problems.length) throw new Error(`The page reported problems:\n${problems.join('\n')}`);
  },
});
const signedIn = new Set<string>();
export { expect } from '@playwright/test';

/** A repository with a remote whose main branch is ahead of the feature branch that is checked out. */
export function repository(root: string, name: string, how: 'ahead' | 'dirty' | 'conflict' | 'same' = 'ahead'): string {
  const origin = join(root, 'origins', `${name}.git`);
  const folder = join(root, name);
  const git = (...args: string[]) => execFileSync('git', ['-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', '-c', 'commit.gpgsign=false', '-c', 'core.autocrlf=false', ...args], { cwd: folder, stdio: 'pipe', windowsHide: true });
  mkdirSync(origin, { recursive: true }); mkdirSync(folder, { recursive: true });
  execFileSync('git', ['init', '--bare', '-b', 'main', origin], { stdio: 'pipe', windowsHide: true });
  git('init', '-b', 'main'); git('config', 'core.autocrlf', 'false'); git('config', 'user.name', 'Test'); git('config', 'user.email', 'test@example.invalid'); git('remote', 'add', 'origin', origin);
  const write = (file: string, text: string) => writeFileSync(join(folder, file), text);
  write('file.txt', 'one\n'); write('own.txt', 'own\n'); git('add', '.'); git('commit', '-m', 'one'); git('push', '-u', 'origin', 'main');
  git('checkout', '-b', 'feature');
  if (how === 'conflict') { write('file.txt', 'mine\n'); git('commit', '-am', 'mine'); }
  if (how !== 'same') { git('checkout', 'main'); write('file.txt', 'theirs\n'); git('commit', '-am', 'two'); git('push', 'origin', 'main'); git('checkout', 'feature'); }
  if (how === 'dirty') write('own.txt', 'not committed\n');
  return folder;
}
