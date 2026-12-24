/** Connecting an MCP server like a person does. The server is a small one written for this test, not a real product. */
import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';
import { expect, test } from './server';

const notes = createServer((request, answer) => {
  let body = '';
  request.on('data', (part) => { body += part; });
  request.on('end', () => {
    const { id } = JSON.parse(body) as { id: number };
    const tool = { name: 'search_notes', title: 'Search notes', description: 'Finds notes.', inputSchema: { type: 'object', required: ['query'], properties: { query: { type: 'string' } } } };
    answer.writeHead(200, { 'Content-Type': 'application/json' });
    answer.end(JSON.stringify({ jsonrpc: '2.0', id, result: { resultType: 'complete', tools: [tool] } }));
  });
});
test.beforeAll(() => new Promise<void>((done) => { notes.listen(0, '127.0.0.1', done); }));
test.afterAll(() => { notes.closeAllConnections(); notes.close(); });

test('the tools are shown for agreement before they are added', async ({ app }) => {
  await app.goto(new URL('/extensions', app.url()).href);
  await app.getByRole('button', { name: 'Connect MCP server' }).click();
  const form = app.getByRole('dialog');
  await form.getByLabel('Name').fill('Team notes');
  await form.getByLabel('Address').fill(`http://127.0.0.1:${(notes.address() as AddressInfo).port}/mcp`);
  await form.getByRole('button', { name: 'Show its tools' }).click();
  await expect(app.getByRole('dialog', { name: 'Allow Team notes 1.0.0?' })).toContainText('Run the tool “search_notes”');
  await app.getByRole('button', { name: 'Allow and install' }).click();
  const card = app.getByRole('group', { name: 'Team notes' });
  await expect(card).toContainText('Search notes');
  await expect(card).toContainText('Sends to other services');
  await expect(card.getByRole('button', { name: 'Update' })).toHaveCount(0);
});
