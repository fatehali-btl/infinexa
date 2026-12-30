import { PRODUCT } from './brand';

/** Requests to the server. A refusal arrives as Refused with a text for people. */
export class Refused extends Error {
  constructor(message: string, readonly status: number, readonly body: Record<string, unknown>) {
    super(message);
  }
}

/**
 * One part of an address, for an id that came from the server or from a backup. It is encoded. A part that is only dots stays
 * as it is when encoded (a browser reads '..' and '%2e%2e' as a step up: '/api/apps/../quit' reaches '/api/quit'), and an empty one
 * joins two slashes. Both become a part that no record has, so the server answers: not found.
 */
export function seg(value: unknown): string {
  const text = String(value ?? '');
  return text === '' || /^\.{1,2}$/.test(text) ? '-' : encodeURIComponent(text);
}

export async function call<T>(method: string, path: string, body?: unknown, more: Record<string, string> = {}): Promise<T> {
  const raw = body instanceof Blob || typeof body === 'string';
  const sent = method === 'GET' ? undefined : raw ? body : JSON.stringify(body ?? {});
  let answer: Response;
  try {
    answer = await fetch(`/api/${path}`, {
      method,
      headers: { 'X-Infinexa': '1', ...(raw ? {} : { 'Content-Type': 'application/json' }), ...more },
      body: sent,
      // A change arrives also when the page is closed or loaded again right after it. Browsers allow this only for small requests.
      keepalive: typeof sent === 'string' && sent.length < 10_000,
    });
  } catch {
    throw new Refused(`${PRODUCT} is not running. Start it again.`, 0, {});
  }
  const found = (await answer.json().catch(() => ({}))) as Record<string, unknown>;
  if (!answer.ok) throw new Refused(String(found.message ?? found.detail ?? 'This did not work.'), answer.status, found);
  return found as T;
}

/** A file that the server makes from a request. The browser saves it as a download. */
export async function download(path: string, body: unknown): Promise<void> {
  const answer = await fetch(`/api/${path}`, { method: 'POST', headers: { 'X-Infinexa': '1', 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  if (!answer.ok) { const found = (await answer.json().catch(() => ({}))) as Record<string, unknown>; throw new Refused(String(found.message ?? found.detail ?? 'This did not work.'), answer.status, found); }
  const link = document.createElement('a');
  link.href = URL.createObjectURL(await answer.blob());
  link.download = /filename="([^"]+)"/.exec(answer.headers.get('Content-Disposition') ?? '')?.[1] ?? 'file';
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
}

export const get = <T>(path: string) => call<T>('GET', path);
export const post = <T = unknown>(path: string, body?: unknown) => call<T>('POST', path, body);
export const put = <T = unknown>(path: string, body?: unknown) => call<T>('PUT', path, body);
const page = `${Date.now()}-${Math.random()}`;
let turn = 0;
/** Changes a preference. The number lets the server see which of two changes was the later one, also when they arrive the other way round. */
export const prefer = <T = unknown>(key: string, body: { value: unknown; scope: string } | { reset: true; scope?: string }) =>
  put<T>(`preferences/${seg(key)}`, { ...body, page, turn: ++turn });
export const patch = <T = unknown>(path: string, body?: unknown) => call<T>('PATCH', path, body);
export const remove = (path: string) => call('DELETE', path);
