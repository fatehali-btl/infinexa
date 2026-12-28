/** Every command of the interface in one list. Pages only say what a command does while they are open.
 * No command here approves, deletes or confirms anything: that always needs the button that shows what will happen. */
import { createContext, useContext, useEffect, useRef } from 'react';

/** field: inside a field these keys belong to the text, so the command does not run there. */
export interface Command { id: string; title: string; group: string; keys: string; to?: string; words?: string; field?: boolean }
export const COMMANDS: Command[] = [
  { id: 'palette', title: 'Search and run a command', group: 'General', keys: 'Ctrl+K' },
  { id: 'commands', title: 'Show all commands', group: 'General', keys: 'Ctrl+Shift+P', words: 'palette menu' },
  { id: 'shortcuts', title: 'Show keyboard shortcuts', group: 'General', keys: 'Ctrl+/', to: '/settings?group=Shortcuts' },
  { id: 'find', title: 'Find on this page', group: 'General', keys: 'Ctrl+Shift+F', words: 'filter settings search' },
  { id: 'theme', title: 'Switch between light and dark', group: 'General', keys: 'Ctrl+Shift+L', words: 'colour night' },
  { id: 'dnd', title: 'Switch Do not disturb on or off', group: 'General', keys: '', words: 'silent mute notifications' },
  { id: 'back', title: 'Back', group: 'Go to', keys: 'Alt+ArrowLeft', words: 'previous page' },
  { id: 'forward', title: 'Forward', group: 'Go to', keys: 'Alt+ArrowRight', words: 'next page' },
  { id: 'go.home', title: 'Go to Home', group: 'Go to', keys: 'Alt+1', to: '/' },
  { id: 'go.chat', title: 'Go to Chat', group: 'Go to', keys: 'Alt+2', to: '/chat' },
  { id: 'go.apps', title: 'Go to My Apps', group: 'Go to', keys: 'Alt+3', to: '/apps' },
  { id: 'go.automations', title: 'Go to Automations', group: 'Go to', keys: 'Alt+4', to: '/automations' },
  { id: 'go.activity', title: 'Go to Activity', group: 'Go to', keys: 'Alt+5', to: '/activity' },
  { id: 'go.approvals', title: 'Go to Approvals', group: 'Go to', keys: 'Alt+6', to: '/approvals' },
  { id: 'go.projects', title: 'Go to Projects', group: 'Go to', keys: 'Alt+7', to: '/projects' },
  { id: 'go.templates', title: 'Go to Templates', group: 'Go to', keys: '', to: '/templates' },
  { id: 'go.extensions', title: 'Go to Extensions', group: 'Go to', keys: '', to: '/extensions' },
  { id: 'go.connections', title: 'Go to Connections', group: 'Go to', keys: '', to: '/connections' },
  { id: 'go.devices', title: 'Go to Devices', group: 'Go to', keys: '', to: '/devices' },
  { id: 'go.settings', title: 'Go to Settings', group: 'Go to', keys: 'Ctrl+,', to: '/settings' },
  { id: 'go.help', title: 'Go to Help', group: 'Go to', keys: 'F1', to: '/help' },
  { id: 'view.rail', title: 'Make the navigation narrow or wide', group: 'View', keys: 'Alt+B', words: 'rail sidebar collapse' },
  { id: 'view.list', title: 'Show or hide the list of chats', group: 'View', keys: 'Ctrl+B', words: 'sidebar collapse panel' },
  { id: 'view.details', title: 'Show or hide the draft beside the chat', group: 'View', keys: 'Ctrl+Shift+B', words: 'details collapse panel' },
  { id: 'assistant', title: 'Open or close the assistant beside the page', group: 'Chat', keys: 'Alt+A', words: 'ai ask help panel' },
  { id: 'chat.new', title: 'New chat', group: 'Chat', keys: 'Alt+N', to: '/chat' },
  { id: 'chat.write', title: 'Write a message', group: 'Chat', keys: 'Alt+M', words: 'type box focus' },
  { id: 'chat.stop', title: 'Stop the answer', group: 'Chat', keys: 'Ctrl+.', words: 'cancel interrupt' },
  { id: 'chat.again', title: 'Answer the last message again', group: 'Chat', keys: 'Alt+R', words: 'regenerate retry' },
  { id: 'chat.copy', title: 'Copy the last answer', group: 'Chat', keys: 'Alt+C', words: 'clipboard' },
  { id: 'app.save', title: 'Save the open app', group: 'App', keys: 'Ctrl+S' },
  { id: 'app.run', title: 'Run the open app', group: 'App', keys: 'Ctrl+Enter', words: 'start' },
  { id: 'app.view', title: 'Switch between Normal and Technical view', group: 'App', keys: 'Alt+T' },
  { id: 'app.undo', title: 'Undo the last change', group: 'App', keys: 'Ctrl+Z', field: true },
  { id: 'app.redo', title: 'Redo', group: 'App', keys: 'Ctrl+Shift+Z', field: true },
  { id: 'app.rename', title: 'Rename the open or marked item', group: 'App', keys: 'F2', words: 'name' },
  { id: 'app.duplicate', title: 'Duplicate the open or marked app', group: 'App', keys: 'Ctrl+D', words: 'copy' },
];
/** The browser keeps these for itself, so a command would never get them. */
const RESERVED = new Set(['Ctrl+N', 'Ctrl+T', 'Ctrl+W', 'Ctrl+Shift+N', 'Ctrl+Shift+T', 'Ctrl+Shift+W', 'Ctrl+Tab', 'Alt+F4', 'F11', 'F5', 'Ctrl+R']);

export function keysOf(e: Pick<KeyboardEvent, 'key' | 'ctrlKey' | 'metaKey' | 'altKey' | 'shiftKey' | 'code'>): string {
  if (['Control', 'Shift', 'Alt', 'Meta'].includes(e.key)) return '';
  // With Alt or Shift the key may produce another sign, so the place of the key counts.
  const place = /^(?:Key|Digit)(.)$/.exec(e.code ?? '')?.[1];
  const key = place ?? (e.key.length === 1 ? e.key.toUpperCase() : e.key);
  return [(e.ctrlKey || e.metaKey) && 'Ctrl', e.altKey && 'Alt', e.shiftKey && 'Shift', key].filter(Boolean).join('+');
}

const APPLE = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform);
/** Keys as this computer names them. */
export function shown(keys: string, apple = APPLE): string {
  const arrows = keys.replace('ArrowLeft', '←').replace('ArrowRight', '→').replace('ArrowUp', '↑').replace('ArrowDown', '↓');
  return apple ? arrows.replace('Ctrl+', '⌘').replace('Alt+', '⌥').replace('Shift+', '⇧') : arrows;
}
/** A place where keys such as Ctrl+Z belong to the text. */
export const inText = (target: EventTarget | null) =>
  target instanceof HTMLElement && (target.isContentEditable || target instanceof HTMLTextAreaElement || (target instanceof HTMLInputElement && !['checkbox', 'radio', 'button'].includes(target.type)));

export const shortcutOf = (command: Command, own: Record<string, string>) => own[command.id] ?? command.keys;

/** Why a shortcut cannot be used, or ''. */
export function problemWith(id: string, keys: string, own: Record<string, string>): string {
  if (!keys) return '';
  if (RESERVED.has(keys)) return `The browser uses ${keys} itself.`;
  if (!/^(Ctrl|Alt)\+/.test(keys) && !/^F\d+$/.test(keys)) return 'Use Ctrl, Alt or a function key, so that typing does not start a command.';
  const other = COMMANDS.find((c) => c.id !== id && shortcutOf(c, own) === keys);
  return other ? `${keys} already belongs to “${other.title}”.` : '';
}

type Handlers = Map<string, () => void>;
export const Running = createContext<Handlers>(new Map());
/** What a command does while this page is open. null: not possible now. */
export function useCommand(id: string, work: (() => void) | null) {
  const all = useContext(Running);
  const latest = useRef(work);
  useEffect(() => { latest.current = work; });
  const possible = work !== null;
  useEffect(() => {
    if (!possible) return;
    const run = () => latest.current?.();
    all.set(id, run);
    return () => { if (all.get(id) === run) all.delete(id); };
  }, [all, id, possible]);
}
