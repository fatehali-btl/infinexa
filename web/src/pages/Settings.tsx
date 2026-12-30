/** Settings come from the list of the server. Categories are in a sidebar of their own, and each value says when it is not the standard one. */
import { Button, Input, makeStyles, Menu, MenuItem, MenuList, MenuPopover, MenuTrigger, Select, SpinButton, Switch, Text, tokens } from '@fluentui/react-components';
import {
  AlertRegular, AlertSnoozeRegular, AppsRegular, BookOpenRegular, BotRegular, CalendarClockRegular, ChatRegular, ClipboardTextLtrRegular, CodeRegular, ColorRegular, DatabaseRegular, DesktopRegular, EditRegular, FlashRegular, HomeRegular, InfoRegular, KeyboardRegular,
  LayoutColumnTwoRegular, LightbulbRegular, MoreHorizontalRegular, OptionsRegular, PeopleRegular, PersonKeyRegular, PlayRegular, PuzzlePieceRegular, QuestionCircleRegular, ShieldRegular, TextFontSizeRegular,
} from '@fluentui/react-icons';
import { type ComponentType, Fragment, type ReactNode, useState } from 'react';
import { prefer } from '../api';
import { COMMANDS, shortcutOf } from '../commands';
import { useDark } from '../dark';
import { Columns, Find, Page, Section, Sidebar, SideItem, Split } from '../layout';
import { PHONE, useMedia } from '../media';
import { Empty, Soft } from '../parts';
import { useStudio } from '../studio';
import type { Json, PreferenceSpec } from '../types';
import { Choices, PICTURED, pictureOf } from '../view/Choices';
import { About, Assistant, Common, Memory, Navigation, People, Records, Shortcuts, SignIns, System } from './SettingsParts';
import { Backup } from '../view/Backup';

/** The categories in their order, each with its symbol and what is found there. A category of the server that is missing here comes after them. */
const GROUPS: Record<string, [ComponentType, string]> = {
  Appearance: [ColorRegular, 'Colours, layout and size of the interface'], General: [OptionsRegular, 'Start page, times and the navigation'], Chat: [ChatRegular, 'How you write and read'], Apps: [AppsRegular, 'How your apps are listed and opened'],
  Automation: [FlashRegular, 'What new steps start with, and suggestions'], Assistant: [BotRegular, 'Who answers in the chat'], Notifications: [AlertRegular, 'What you are told, and when it stays quiet'], Shortcuts: [KeyboardRegular, 'Keys for every command'],
  Privacy: [ShieldRegular, 'What is kept, remembered and signed in'], People: [PeopleRegular, 'Who works in this workspace'], Records: [ClipboardTextLtrRegular, 'What was changed and by whom'], Developer: [CodeRegular, 'Tools for making extensions'],
  System: [DesktopRegular, 'The programs on this computer'], About: [InfoRegular, 'Version and place of your data'],
};
const SECTIONS: Record<string, ComponentType> = {
  Colours: ColorRegular, Layout: LayoutColumnTwoRegular, 'Text and movement': TextFontSizeRegular, Start: HomeRegular, 'Date and time': CalendarClockRegular, Writing: EditRegular, Reading: BookOpenRegular, Memory: BotRegular, 'My apps': AppsRegular, Running: PlayRegular,
  'New steps': FlashRegular, Suggestions: LightbulbRegular, Messages: AlertRegular, 'Quiet times': AlertSnoozeRegular, 'What is kept': DatabaseRegular, 'Signing in': PersonKeyRegular, Extensions: PuzzlePieceRegular,
};
const ORIGIN: Record<string, string> = { user: 'Your choice', workspace: 'Set for this workspace', device: 'Set for this computer' };
const useStyles = makeStyles({
  row: { display: 'flex', gap: '8px 16px', alignItems: 'center', padding: '12px 0', ':first-child': { paddingTop: 0 }, ':last-child': { paddingBottom: 0 }, ':not(:first-child)': { borderTop: `1px solid ${tokens.colorNeutralStroke2}` } },
  tall: { flexWrap: 'wrap' },
  text: { flex: '1 1 0', minWidth: 0, display: 'flex', flexDirection: 'column', gap: '2px' },
  // Every control ends at the same line, whether it has a menu behind it or not.
  control: { width: '200px', flexShrink: 0, display: 'flex', justifyContent: 'flex-end', '& > .fui-Select, & > .fui-Input, & > .fui-SpinButton': { width: '100%', minWidth: 0 }, '@media (max-width: 760px)': { width: '168px' } },
  switch: { width: 'auto' },
  menu: { width: '32px', flexShrink: 0, '@media (max-width: 760px)': { ':empty': { display: 'none' } } },
  cards: { flex: '1 0 100%', minWidth: 0 },
  origin: { color: tokens.colorBrandForeground1, fontSize: tokens.fontSizeBase200, lineHeight: tokens.lineHeightBase200 },
});

function One({ p }: { p: PreferenceSpec }) {
  const s = useStyles();
  const { me, act, setPref, reload, may, pref } = useStudio();
  const dark = useDark();
  const now = me.preferences[p.key];
  // A setting of the whole computer has one value for everybody.
  const scope = p.scopes.includes('device') ? 'device' : 'user';
  const waits = p.needs ? me.schema.find((x) => x.key === p.needs?.[0]) : undefined;
  const off = !p.may || (!!p.needs && me.preferences[p.needs[0]]?.value !== p.needs[1]);
  const set = (value: Json) => void act(async () => {
    if (p.key === 'notifications.browser' && value === true && (!('Notification' in window) || (await Notification.requestPermission()) !== 'granted')) throw new Error('The browser does not allow notifications. Allow them for this page first.');
    await setPref(p.key, value, scope);
  });
  const reset = now?.from === scope && p.may;
  const share = may('manage') && p.scopes.includes('workspace') && now?.from === 'user';
  const pictured = PICTURED.has(p.key);
  const help = [p.help, off && waits && p.may ? `Needs “${waits.label}”.` : '', p.may ? '' : 'An administrator changes this.'].filter(Boolean).join(' ');
  return (
    <div className={pictured ? `${s.row} ${s.tall}` : s.row}>
      <div className={s.text}><Text weight={pictured ? 'semibold' : 'regular'}>{p.label}</Text>{help && <Soft>{help}</Soft>}{now && ORIGIN[now.from] && <span className={s.origin}>{ORIGIN[now.from]}</span>}</div>
      {!pictured && <div className={p.kind === 'flag' ? `${s.control} ${s.switch}` : s.control}>
        {p.kind === 'flag' && <Switch checked={now?.value === true} disabled={off} aria-label={p.label} onChange={(_, d) => set(d.checked)} />}
        {p.kind === 'choice' && <Select value={String(now?.value)} disabled={off} aria-label={p.label} onChange={(_, d) => set(d.value)}>{p.options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</Select>}
        {p.kind === 'number' && <SpinButton value={Number(now?.value)} disabled={off} step={p.high - p.low > 60 ? 10 : 1} min={p.low} max={p.high} aria-label={p.label} onChange={(_, d) => { const n = d.value ?? Number(d.displayValue); if (Number.isInteger(n) && n >= p.low && n <= p.high) set(n); }} />}
        {p.kind === 'time' && <Input type="time" value={String(now?.value)} disabled={off} aria-label={p.label} onChange={(_, d) => { if (d.value) set(d.value); }} />}
      </div>}
      <div className={s.menu}>{(reset || share) && <Menu><MenuTrigger disableButtonEnhancement><Button appearance="subtle" icon={<MoreHorizontalRegular />} aria-label={`More for ${p.label}`} /></MenuTrigger><MenuPopover><MenuList>
        {reset && <MenuItem onClick={() => void act(async () => { await prefer(p.key, { reset: true, scope }); await reload(); })}>Back to the standard</MenuItem>}
        {share && now && <MenuItem onClick={() => void act(() => setPref(p.key, now.value, 'workspace'), 'This is now the standard for everybody in this workspace.')}>Use for everybody</MenuItem>}
      </MenuList></MenuPopover></Menu>}</div>
      {pictured && <div className={s.cards}><Choices label={p.label} small={p.key === 'appearance.accent'} disabled={off} value={String(now?.value)} options={p.kind === 'flag' ? [['true', 'Symbols with names'], ['false', 'Only symbols']] : p.options}
        picture={(v) => pictureOf(p.key, v, { dark, theme: pref('appearance.theme'), accent: pref('appearance.accent') })} onChange={(v) => set(p.kind === 'flag' ? v === 'true' : v)} /></div>}
    </div>
  );
}
/** Parts of the settings that are more than one value, with the words that find them. */
const MORE: { group: string; words: string; part: () => ReactNode; manage?: boolean }[] = [
  { group: 'General', words: 'navigation order hide places rail', part: () => <Navigation /> },
  { group: 'Privacy', words: 'memory remember forget personal names', part: () => <Memory /> },
  { group: 'Privacy', words: 'sessions signed in sign out browsers', part: () => <SignIns /> },
  { group: 'Assistant', words: 'assistant ai model provider claude openai ollama key cost billing', part: () => <Assistant /> },
  { group: 'People', words: 'people roles workspace password add person', part: () => <People /> },
  { group: 'People', words: 'memory remember workspace shared names', part: () => <Common /> },
  { group: 'Records', words: 'records audit log history', part: () => <Records />, manage: true },
  { group: 'System', words: 'background process end quit', part: () => <System /> },
  { group: 'System', words: 'backup restore copy export move computer data', part: () => <Backup />, manage: true },
  { group: 'About', words: 'version about data folder', part: () => <About /> },
];
/** These have sections of their own side by side, so they take the whole width. */
const WHOLE = new Set(['Assistant', 'People', 'Records']);
const sections = (list: PreferenceSpec[], by: (p: PreferenceSpec) => string, icon: (name: string) => ComponentType | undefined) =>
  [...new Set(list.map(by))].map((name) => <Section key={name} title={name} icon={icon(name)}><div>{list.filter((p) => by(p) === name).map((p) => <One key={p.key} p={p} />)}</div></Section>);

export default function Settings() {
  const { me, query, may, go, act, reload } = useStudio();
  const phone = useMedia(PHONE);
  const asked = query.get('find') ?? '';
  const [typed, setTyped] = useState<{ from: string; text: string }>({ from: '', text: '' });
  // A link to one setting fills the search. What is typed afterwards counts.
  const find = typed.from === asked ? typed.text || (typed.from ? '' : asked) : asked;
  const words = find.toLowerCase().split(/\s+/).filter(Boolean);
  const more = MORE.filter((m) => !m.manage || may('manage'));
  const known = new Set([...me.schema.map((p) => p.group), 'Shortcuts', ...more.map((m) => m.group)]);
  const groups = [...Object.keys(GROUPS).filter((g) => known.has(g)), ...[...known].filter((g) => !GROUPS[g])];
  const picked = query.get('group') ?? '';
  // A phone shows the categories first and then one of them.
  const group = groups.includes(picked) ? picked : phone ? '' : 'Appearance';
  const fits = (text: string) => words.every((w) => text.toLowerCase().includes(w));
  const hits = me.schema.filter((p) => fits(`${p.group} ${p.section} ${p.label} ${p.help} ${p.words}`));
  const parts = more.filter((m) => fits(`${m.group} ${m.words}`));
  const commands = COMMANDS.some((c) => fits(`${c.title} ${c.words ?? ''} ${c.group} ${shortcutOf(c, me.shortcuts)}`));
  const here = me.schema.filter((p) => p.group === group);
  const own = here.filter((p) => me.preferences[p.key]?.from === 'user');
  const open = (g: string) => { setTyped({ from: '', text: '' }); go(`/settings?group=${encodeURIComponent(g)}`); };
  const item = (g: string) => <SideItem key={g} icon={GROUPS[g]?.[0] ?? OptionsRegular} text={g} on={!words.length && g === group} onClick={() => open(g)} />;
  const side = phone && group && !words.length ? null : (
    <Sidebar title="Settings" label="Settings" tools={<Find main value={find} onFind={(text) => setTyped({ from: asked, text })} label="Find in Settings" style={{ width: '100%' }} />}
      foot={phone && words.length ? undefined : <>{groups.includes('About') && item('About')}<SideItem icon={QuestionCircleRegular} text="Help" onClick={() => go('/help')} /></>}>
      {phone && words.length ? undefined : groups.filter((g) => g !== 'About').map(item)}
    </Sidebar>
  );
  const extra = more.filter((m) => m.group === group);
  return (
    <Split side={side}>
      {words.length ? (
        <Page title={`Results for “${find.trim()}”`}>
          {hits.length + parts.length === 0 && !commands && <Empty text="No setting fits. Try another word." />}
          {hits.length > 0 && <Columns>{sections(hits, (p) => p.group, (g) => GROUPS[g]?.[0])}</Columns>}
          {parts.map((m) => <Fragment key={m.words}>{m.part()}</Fragment>)}{commands && <Shortcuts find={find} />}
        </Page>
      ) : group && (
        <Page title={group} text={GROUPS[group]?.[1]} back={phone ? { label: 'Back to all settings', go: () => go('/settings') } : undefined}
          actions={own.length > 0 && <Button onClick={() => void act(async () => { for (const p of own) await prefer(p.key, { reset: true }); await reload(); }, 'This group has its standard values again.')}>Restore this group</Button>}>
          {group === 'Shortcuts' ? <Shortcuts find="" /> : WHOLE.has(group) ? extra.map((m) => <Fragment key={m.words}>{m.part()}</Fragment>)
            : <Columns>{sections(here, (p) => p.section, (name) => SECTIONS[name])}{extra.map((m) => <Fragment key={m.words}>{m.part()}</Fragment>)}</Columns>}
        </Page>
      )}
    </Split>
  );
}
