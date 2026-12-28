/** A real server with its background process and an empty data folder for one test file. */
import { type ChildProcess, execFileSync, spawn } from 'node:child_process';
import { chmodSync, mkdirSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { hostname, tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { type Page, test as base } from '@playwright/test';
import { record, shots } from './pictures';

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

const ASK = `
import sys, time
from pathlib import Path
from check_install import ready, ticket
data = Path(sys.argv[1])
while not ready(data):
    time.sleep(0.05)
found = ticket(data)
print(f"{found['base']}/open?ticket={found['ticket']}")
`;

/** again: the server is lost in the middle of its work, as in a crash, and a person starts the program once more. */
export interface Studio { address: string; home: string; work: string; again: () => Promise<void> }
export const test = base.extend<{ app: Page; film: string }, { file: string; studio: Studio }>({
  // Another file is another worker, so that no file finds the settings or apps of the one before.
  file: ['', { scope: 'worker', option: true }],
  studio: [async ({ browser, file }, provide, workerInfo) => {
    if (!browser.isConnected() || !file) throw new Error('There is no browser, or the configuration does not name the file.');
    // Not in Temp, which a scheduled task of this computer empties, and not in the project: nobody can walk into a repository when choosing a folder.
    // For pictures it is one without the name of a person in it, and always the same one, so that a picture changes only when the program does.
    const folder = shots ? join(process.env.PUBLIC ?? tmpdir(), 'Example', `${file.split('.')[0]}-${workerInfo.parallelIndex}`) : mkdtempSync(join(process.env.LOCALAPPDATA ?? tmpdir(), 'infinexa-e2e-'));
    if (shots) { rmSync(folder, { recursive: true, force: true }); mkdirSync(folder, { recursive: true }); }
    const home = join(folder, 'home');
    const work = join(folder, 'work');
    mkdirSync(home); mkdirSync(work);
    const env = { ...process.env, INFINEXA_HOME: home, PYTHONPATH: join(project, 'src'), PYTHONUNBUFFERED: '1', INFINEXA_QUIET: '1' };
    // The built program instead of the source, when scripts/check.py or a person names it. It has no console, so its address is asked for.
    const built = process.env.INFINEXA_PROGRAM;
    const [program, before] = built ? [built, []] : [python, ['-m', 'infinexa']];
    const begin = async () => {
    const child: ChildProcess = spawn(program, [...before, '--no-window'], { env, stdio: ['ignore', 'pipe', 'inherit'], windowsHide: true });
    const ticket = built ? execFileSync(python, ['-c', ASK, home], { cwd: join(project, 'scripts'), env, encoding: 'utf8', timeout: 60_000, windowsHide: true }).trim() : await new Promise<string>((done, fail) => {
      let text = '';
      child.stdout?.on('data', (d: Buffer) => { text += d.toString(); const found = /http\S+/.exec(text); if (found) done(found[0]); });
      child.once('exit', () => fail(new Error('The server ended.')));
    });
    return { child, ticket };
    };
    const ended = (child: ChildProcess) => new Promise<void>((done) => { if (child.exitCode !== null || child.signalCode !== null) done(); else child.once('exit', () => done()); });
    let now = await begin();
    const studio: Studio = { address: now.ticket, home, work, again: async () => { now.child.kill(); await ended(now.child); now = await begin(); studio.address = now.ticket; } };
    try {
      await provide(studio);
    } finally {
      execFileSync(program, [...before, '--quit'], { env, timeout: 60_000, windowsHide: true });
      await ended(now.child);
      if (process.platform === 'win32') execFileSync(python, ['-c', FORGET], { env, timeout: 60_000, windowsHide: true });
      // Git makes its objects read-only, and Windows does not delete those.
      for (const name of readdirSync(folder, { recursive: true, encoding: 'utf8' })) if (name.includes('objects')) chmodSync(join(folder, name), 0o666);
      // The background process lets go of its lock a moment before it is gone.
      for (let n = 0; ; n++) {
        try { rmSync(folder, { recursive: true, force: true }); break; } catch (e) { if (n === 50) throw e; await new Promise((done) => setTimeout(done, 100)); }
      }
    }
  }, { scope: 'worker' }],
  /** The name of a recording of the whole test in interactions/. */
  film: ['', { option: true }],
  // One sign-in for all tests of a file: a ticket works once.
  app: async ({ studio, browser, film }, provide) => {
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
    // The real name of the computer is nobody's business in a picture.
    if (shots) await context.route('**/api/devices*', async (route) => { const answer = await route.fetch(); await route.fulfill({ response: answer, body: (await answer.text()).replaceAll(hostname(), 'EXAMPLE-PC') }); });
    const finish = shots && film ? await record(page, film) : null;
    await provide(page);
    await finish?.();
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
