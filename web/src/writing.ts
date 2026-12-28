/** Answers that are being written now, and messages that are on their way. They live outside the state of the pages: a new word draws only the
 * answer again that it belongs to, and never another chat. */
import { useSyncExternalStore } from 'react';
import type { Message } from './types';

export interface Step { text: string; at: number }
/** One answer. number tells it from an earlier one in the same chat. over: nothing more comes, the stored message takes its place. */
export interface Writing { id: string; number: number; text: string; problem: string; steps: Step[]; streams: boolean; by: string; over: boolean }
/** What the server sends: text goes to the place at, and what stood after that place is gone. */
export interface Part { id: string; number: number; at: number; text: string; problem: string; streams: boolean; by: string; steps?: Step[] }
/** What a person did a moment ago and the server does not show yet. */
export interface Sent { text: string; files: { name: string; text: string }[]; /** Messages that it replaces. */ hides: string[]; /** Messages that were there. */ seen: string[] }

let written: Record<string, Writing> = {};
let sent: Record<string, Sent> = {};
const listeners = new Set<() => void>();
const tell = () => { for (const f of listeners) f(); };
const listen = (f: () => void) => { listeners.add(f); return () => { listeners.delete(f); }; };

export function joined(old: Writing | undefined, p: Part): Writing | undefined {
  if (old && old.number > p.number) return old;
  const same = old?.number === p.number ? old : undefined;
  return { id: p.id, number: p.number, text: (same?.text ?? '').slice(0, p.at) + p.text, problem: p.problem, steps: p.steps ?? same?.steps ?? [], streams: p.streams, by: p.by, over: false };
}
export function receive(p: Part) { const made = joined(written[p.id], p); if (made && made !== written[p.id]) { written = { ...written, [p.id]: made }; tell(); } }
/** Without a number: every answer, because the connection was away and the end of one may have been missed. What goes on is sent again at once. */
export function ended(id?: string, number = Infinity) {
  let changed = false;
  for (const w of Object.values(written)) if (!w.over && !w.problem && (!id || w.id === id) && w.number <= number) { written = { ...written, [w.id]: { ...w, over: true } }; changed = true; }
  if (changed) tell();
}
export function send(id: string, what: Sent | null) { sent = { ...Object.fromEntries(Object.entries(sent).filter(([k]) => k !== id)), ...(what ? { [id]: what } : {}) }; tell(); }
/** A chat that was new has its address now. */
export function moved(from: string, to: string) { const what = sent[from]; if (what) { send(to, what); send(from, null); } }

export function useWriting<T extends string | number | boolean | undefined | Writing>(id: string, pick: (w: Writing | undefined) => T): T {
  return useSyncExternalStore(listen, () => pick(written[id]));
}
export const useSent = (id: string) => useSyncExternalStore(listen, () => sent[id]);

/** Numbers of messages are given again after one is deleted, so the time belongs to the name. */
export const nameOf = (m: Message) => `${m.id}:${m.at}`;
/** What is on the screen: the stored messages, without those that are being replaced, and the one that is on its way. */
export function shown(stored: Message[], way: Sent | undefined): { messages: Message[]; waiting: boolean } {
  if (!way) return { messages: stored, waiting: false };
  const left = stored.filter((m) => !way.hides.includes(nameOf(m)));
  const arrived = way.text ? stored.some((m) => m.role === 'user' && !way.seen.includes(nameOf(m))) : left.length === stored.length;
  if (arrived) return { messages: stored, waiting: false };
  return { messages: way.text ? [...left, { id: 0, role: 'user', text: way.text, at: Date.now() / 1000, extra: { files: way.files } }] : left, waiting: true };
}
