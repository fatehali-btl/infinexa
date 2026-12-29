/** The data of another computer as a backup, and a look at a page in both themes. */
import { execFileSync } from 'node:child_process';
import { join, resolve } from 'node:path';
import AxeBuilder from '@axe-core/playwright';
import type { Page } from '@playwright/test';
import { picture } from './pictures';
import { expect, python } from './server';

export const to = (path: string, url: string) => new URL(path, url).href;
// Another computer, as far as this one can tell.
const OTHER = `
import sys
from pathlib import Path
from infinexa.app.services import Services
from infinexa.app.studio import Studio
from infinexa.domain.apps import App
from infinexa.domain.roles import Role
from infinexa.kernel.vault import MemoryVault
from infinexa.persistence import backups
from infinexa.persistence.people import People
root = Path(sys.argv[1])
services = Services(root, MemoryVault())
studio = Studio(services)
for name, text in (('Morning greeting', 'Good morning'), ('Evening greeting', 'Good night')):
    made = studio.save('personal', App.model_validate({'name': name, 'steps': [{'id': 'say', 'capability': 'notify.show', 'params': {'text': text}}]}), {}, 'You')
    services.approve(services.review(made.workflow))
services.conversations.create('Ideas for the office', 'owner')
People(services.database).add('Rita Example', 'a very long password', 'personal', Role.VIEWER)
backups.make(root, Path(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else None)
`;
export async function look(app: Page, name: string) {
  for (const theme of ['light', 'dark'] as const) {
    await app.emulateMedia({ colorScheme: theme });
    await app.waitForTimeout(350);
    await picture(app, 'interactions', `${name}-${theme}`);
    const result = await new AxeBuilder({ page: app }).exclude('[data-tabster-dummy]').withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
    expect(result.violations.map((v) => `${name} ${theme} ${v.id} ${v.nodes[0]?.target.join(' ')} ${v.nodes[0]?.failureSummary ?? ''}`)).toEqual([]);
  }
  await app.emulateMedia({ colorScheme: 'light' });
}
/** Makes the backup file. With a password it is encrypted. */
export function backupOfAnother(work: string, file: string, password?: string) {
  execFileSync(python, ['-c', OTHER, join(work, 'other'), file, ...(password ? [password] : [])], { env: { ...process.env, PYTHONPATH: resolve(import.meta.dirname, '../../src') }, windowsHide: true });
}
/** The colours follow what the test asks the browser for. */
export const followSystem = (app: Page) => app.evaluate(async () => fetch('/api/preferences/appearance.theme', { method: 'PUT', headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: JSON.stringify({ value: 'system' }) }));
