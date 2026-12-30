/** A model that answers slowly, piece by piece, on purpose. It speaks the real protocols of OpenAI and Ollama over HTTP, so the whole way from the
 * provider to the screen is the real one. Only the words are made up. It notes when each piece left and when the connection was closed. */
import { createServer, type IncomingMessage, type Server, type ServerResponse } from 'node:http';
import type { AddressInfo } from 'node:net';
import type { Page } from '@playwright/test';

/** wait: milliseconds before it. hold: it leaves only when this is done, so that a test decides and not a clock. */
export interface Piece { text?: string; wait?: number; hold?: Promise<void>; fail?: number; cut?: boolean }
export interface Call { question: string; asked: number; sent: { at: number; text: string }[]; closed: number; done: boolean }

export class SlowModel {
  readonly calls: Call[] = [];
  /** What it answers. */
  plan: (question: string, turns: { role: string; content: string }[]) => Piece[] = () => [{ text: 'Hello.' }];
  private constructor(private readonly server: Server) {}
  get address() { return `http://127.0.0.1:${(this.server.address() as AddressInfo).port}`; }
  get last(): Call { const c = this.calls.at(-1); if (!c) throw new Error('Nobody asked yet.'); return c; }

  static async start(): Promise<SlowModel> {
    const server = createServer();
    const made = new SlowModel(server);
    server.on('request', (q: IncomingMessage, a: ServerResponse) => void made.answer(q, a));
    await new Promise<void>((done) => server.listen(0, '127.0.0.1', done));
    return made;
  }
  async stop() { this.server.closeAllConnections(); await new Promise((done) => this.server.close(done)); }

  private async answer(q: IncomingMessage, a: ServerResponse) {
    if (q.url?.endsWith('/models')) { a.setHeader('Content-Type', 'application/json').end(JSON.stringify({ data: [{ id: 'slow' }] })); return; }
    if (q.url?.endsWith('/api/tags')) { a.setHeader('Content-Type', 'application/json').end(JSON.stringify({ models: [{ name: 'slow' }] })); return; }
    // The size of the window of the model, which the program asks before it sends a question.
    if (q.url?.endsWith('/api/show')) { a.setHeader('Content-Type', 'application/json').end(JSON.stringify({ model_info: { 'llama.context_length': 131072 } })); return; }
    let body = '';
    // A question that was stopped while it was on its way was never asked.
    try { for await (const part of q) body += String(part); } catch (e) { if (q.destroyed) return; throw e; }
    const { messages } = JSON.parse(body) as { messages: { role: string; content: string }[] };
    const ollama = q.url?.endsWith('/api/chat');
    const question = messages.at(-1)?.content ?? '';
    const call: Call = { question, asked: Date.now(), sent: [], closed: 0, done: false };
    this.calls.push(call);
    let closed = () => { /* set below */ };
    const over = new Promise<void>((done) => { closed = done; });
    a.on('close', () => { call.closed = Date.now(); closed(); });
    const wrap = (text: string) => ollama ? `${JSON.stringify({ message: { content: text }, done: false })}\n` : `data: ${JSON.stringify({ choices: [{ delta: { content: text } }] })}\n\n`;
    let begun = false;
    const begin = (status = 200) => { if (!begun) { begun = true; a.writeHead(status, { 'Content-Type': ollama ? 'application/x-ndjson' : 'text/event-stream' }); a.flushHeaders(); } };
    for (const piece of this.plan(question, messages)) {
      if (!piece.fail) begin();
      if (piece.hold) await Promise.race([piece.hold, over]);
      if (piece.wait) await Promise.race([new Promise((done) => setTimeout(done, piece.wait)), over]);
      if (call.closed) return;
      if (piece.fail) { begin(piece.fail); a.end('{}'); return; }
      if (piece.cut) { a.destroy(); return; }
      if (piece.text) { a.write(wrap(piece.text)); call.sent.push({ at: Date.now(), text: piece.text }); }
    }
    call.done = true;
    a.end(ollama ? `${JSON.stringify({ done: true, prompt_eval_count: 12, eval_count: 34 })}\n` : 'data: {"choices":[],"usage":{"prompt_tokens":12,"completion_tokens":34}}\n\ndata: [DONE]\n\n');
  }

  /** Make the program use it, over the route of the settings. */
  async use(app: Page, provider: 'openai' | 'ollama' = 'openai') {
    const status = await app.evaluate(async ([p, address]) => (await fetch('/api/models', { method: 'PUT', headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: JSON.stringify({ provider: p, model: 'slow', address }) })).status, [provider, provider === 'openai' ? `${this.address}/v1` : this.address] as const);
    if (status !== 200) throw new Error(`The model could not be chosen: ${status}`);
  }
}
/** Something that a test opens when it wants. */
export function gate() { let open = () => { /* set below */ }; const wait = new Promise<void>((done) => { open = done; }); return { wait, open: () => open() }; }
/** Numbered words, so that what is on the screen can be matched with what was sent. */
export const numbered = (from: number, to: number, wait: number, per = 1): Piece[] => {
  const pieces: Piece[] = [];
  for (let n = from; n <= to; n += per) pieces.push({ wait, text: Array.from({ length: Math.min(per, to - n + 1) }, (_, k) => `w${String(n + k).padStart(4, '0')} `).join('') + (Math.floor((n + per - 1) / 40) > Math.floor((n - 1) / 40) ? '\n\n' : '') });
  return pieces;
};
