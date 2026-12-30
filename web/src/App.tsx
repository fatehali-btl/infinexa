/** The frame of the application: theme, top bar, navigation and the page of the address. */
import {
  Avatar, Button, CounterBadge, FluentProvider, makeStyles, Menu, MenuDivider, MenuItem, MenuList, MenuPopover, MenuTrigger, mergeClasses,
  useArrowNavigationGroup, MessageBar, MessageBarActions, MessageBarBody, Spinner, Text, tokens, Tooltip,
} from '@fluentui/react-components';
import { AlertOffRegular, AlertRegular, HistoryRegular, BotSparkleFilled, BotSparkleRegular, ArrowLeftRegular, ArrowRightRegular, BuildingRegular, CheckmarkRegular, DismissRegular, MoreHorizontalRegular, QuestionCircleFilled, QuestionCircleRegular, SearchRegular, SettingsFilled, SettingsRegular, ShieldRegular, SignOutRegular } from '@fluentui/react-icons';
import { ASSISTANT, PRODUCT } from './brand';
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react';
import { post, seg } from './api';
import { type Asked, AskedAbout } from './asked';
import { type Command, COMMANDS, inText, keysOf, Running, shortcutOf, shown, useCommand } from './commands';
import { Dark } from './dark';
import { useMedia } from './media';
import { Login } from './pages/Login';
import { Palette } from './pages/Palette';
import { ago, Empty } from './parts';
import { ordered, type Place, PLACES } from './places';
import { StudioProvider, type Toast, useData, useStudio } from './studio';
import { themeFor } from './theme';
import { silent, tone } from './times';
import type { RunCard } from './types';

const Home = lazy(() => import('./pages/Home'));
const Chat = lazy(() => import('./pages/Chat'));
const Projects = lazy(() => import('./pages/Projects'));
const Assistant = lazy(() => import('./view/Assistant'));
const Apps = lazy(() => import('./pages/Apps'));
const AppPage = lazy(() => import('./pages/AppPage'));
const Automations = lazy(() => import('./pages/Automations'));
const Activity = lazy(() => import('./pages/Activity'));
const Approvals = lazy(() => import('./pages/Approvals'));
const Templates = lazy(() => import('./pages/Templates'));
const Extensions = lazy(() => import('./pages/Extensions'));
const Connections = lazy(() => import('./pages/Connections'));
const Devices = lazy(() => import('./pages/Devices'));
const Settings = lazy(() => import('./pages/Settings'));
const Help = lazy(() => import('./pages/Help'));
const Showcase = lazy(() => import('./pages/Showcase'));

const useStyles = makeStyles({
  frame: { display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gridTemplateRows: '48px auto minmax(0, 1fr)', height: '100%', backgroundColor: tokens.colorNeutralBackground4 },
  // Equal room on both sides keeps the search in the middle of the window.
  top: { display: 'grid', gridTemplateColumns: 'minmax(max-content, 1fr) minmax(0, clamp(280px, 34vw, 680px)) minmax(max-content, 1fr)', alignItems: 'center', gap: '16px', padding: '0 12px', minWidth: 0, '@media (max-width: 760px)': { gridTemplateColumns: 'auto minmax(0, 1fr) auto', gap: '8px' } },
  side: { display: 'flex', alignItems: 'center', gap: '12px', minWidth: 0 },
  end: { justifyContent: 'flex-end', gap: '4px' },
  brand: { display: 'flex', alignItems: 'center', gap: '8px', whiteSpace: 'nowrap', '@media (max-width: 760px)': { '& span': { display: 'none' } } },
  searchButton: { width: '100%', height: '32px', borderRadius: tokens.borderRadiusLarge, border: `1px solid ${tokens.colorNeutralStroke1}`, backgroundColor: tokens.colorNeutralBackground1, minWidth: 0, whiteSpace: 'nowrap', overflow: 'hidden', justifyContent: 'flex-start', fontWeight: tokens.fontWeightRegular, color: tokens.colorNeutralForeground3 },
  searchKeys: { marginLeft: 'auto', color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase200, '@media (max-width: 760px)': { display: 'none' } },
  long: { '@media (max-width: 760px)': { display: 'none' } },
  short: { display: 'none', '@media (max-width: 760px)': { display: 'inline' } },
  trail: { display: 'flex', '@media (max-width: 760px)': { display: 'none' } },
  space: { maxWidth: '190px', minWidth: 0, fontWeight: tokens.fontWeightRegular, '& span': { overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }, '@media (max-width: 900px)': { minWidth: '32px', padding: '0 6px', '& > span:last-child': { display: 'none' } } },
  bars: { display: 'flex', flexDirection: 'column', gap: '4px', padding: '0 12px' },
  // On a phone the places that do not fit the bottom bar go to More, so no label is cut off.
  fold: { display: 'contents', '@media (max-width: 760px)': { display: 'none' } },
  inline: { display: 'contents' },
  more: { display: 'none', '@media (max-width: 760px)': { display: 'flex', flex: '1 1 0', minWidth: 0 } },
  body: { display: 'grid', gridTemplateColumns: 'auto minmax(0, 1fr) auto', minHeight: 0, '@media (max-width: 760px)': { gridTemplateColumns: 'minmax(0, 1fr)', gridTemplateRows: 'minmax(0, 1fr) auto' } },
  rail: { display: 'flex', flexDirection: 'column', width: '84px', padding: '4px', gap: '2px', overflowY: 'auto', scrollbarWidth: 'thin', '@media (max-width: 760px)': { flexDirection: 'row', width: 'auto', order: 2, borderTop: `1px solid ${tokens.colorNeutralStroke2}` } },
  narrow: { width: '48px' },
  item: { position: 'relative', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '3px', padding: '9px 2px 7px', border: 'none', background: 'none', borderRadius: tokens.borderRadiusLarge, color: tokens.colorNeutralForeground2, cursor: 'pointer', fontFamily: 'inherit', fontSize: tokens.fontSizeBase200, fontWeight: tokens.fontWeightRegular, lineHeight: '16px', '& svg': { width: '24px', height: '24px' }, '@media (max-height: 840px)': { paddingTop: '6px', paddingBottom: '5px', '& svg': { width: '20px', height: '20px' } }, ':hover': { backgroundColor: tokens.colorNeutralBackground3Hover, color: tokens.colorBrandForeground1 }, ':focus-visible': { outline: `2px solid ${tokens.colorStrokeFocus2}`, outlineOffset: '-2px' }, '@media (max-width: 760px)': { flex: '1 1 0', minWidth: 0 } },
  // The selected place has a bar at its left edge, and a background that is lighter than the rail.
  on: { color: tokens.colorBrandForeground1, backgroundColor: tokens.colorNeutralBackground1, fontWeight: tokens.fontWeightSemibold, '::before': { content: '""', position: 'absolute', left: '-4px', top: '22%', bottom: '22%', width: '3px', borderRadius: '2px', backgroundColor: tokens.colorBrandBackground, '@media (max-width: 760px)': { left: '30%', right: '30%', top: 0, bottom: 'auto', width: 'auto', height: '3px' } } },
  badge: { position: 'absolute', top: '4px', right: '12px' },
  gap: { flex: 1, minHeight: '8px', '@media (max-width: 760px)': { display: 'none' } },
  main: { overflowY: 'auto', minWidth: 0, minHeight: 0, backgroundColor: tokens.colorNeutralBackground2, borderTopLeftRadius: tokens.borderRadiusXLarge, borderTop: `1px solid ${tokens.colorNeutralStroke2}`, borderLeft: `1px solid ${tokens.colorNeutralStroke2}`, '@media (max-width: 760px)': { borderTopLeftRadius: 0, borderLeft: 'none' } },
  toasts: { position: 'fixed', right: '16px', bottom: '16px', zIndex: 1000, display: 'flex', flexDirection: 'column', gap: '8px', width: 'min(400px, calc(100vw - 32px))', '@media (max-width: 760px)': { bottom: '72px' } },
});

const HELP: Place = { id: 'help', name: 'Help', to: '/help', icon: QuestionCircleRegular, on: QuestionCircleFilled, main: false };
const SETTINGS: Place = { id: 'settings', name: 'Settings', to: '/settings', icon: SettingsRegular, on: SettingsFilled, main: false };
/** Main places that a phone shows under More, because five fit. */
const FOLDED = new Set(['projects', 'activity', 'approvals']);
/** The places that do not fit on a phone, behind one button. */
function More({ places, count, here }: { places: Place[]; count: number; here: string }) {
  const s = useStyles();
  const { go } = useStudio();
  return (
    <Menu>
      <MenuTrigger disableButtonEnhancement>
        <button type="button" className={mergeClasses(s.item, s.more, places.some((p) => p.to === here) && s.on)} aria-label={count ? `More, ${count} waiting` : 'More'}>
          <MoreHorizontalRegular />
          <span>More</span>
          {count > 0 && <CounterBadge className={s.badge} size="small" count={count} color="danger" />}
        </button>
      </MenuTrigger>
      <MenuPopover>
        <MenuList>{places.map((p) => <MenuItem key={p.id} icon={<p.icon />} onClick={() => go(p.to)}>{p.name}</MenuItem>)}</MenuList>
      </MenuPopover>
    </Menu>
  );
}

function RailItem({ place, here, count, labels }: { place: Place; here: boolean; count: number; labels: boolean }) {
  const s = useStyles();
  const { go } = useStudio();
  const Shown = here ? place.on : place.icon;
  const button = (
    <button type="button" className={mergeClasses(s.item, here && s.on)} aria-current={here ? 'page' : undefined} aria-label={count ? `${place.name}, ${count} waiting` : place.name} onClick={() => go(place.to)}>
      <Shown />{labels && <span>{place.name}</span>}
      {count > 0 && <CounterBadge className={s.badge} size="small" count={count} color="danger" />}
    </button>
  );
  return labels ? button : <Tooltip content={place.name} relationship="label" positioning="after">{button}</Tooltip>;
}

function Content() {
  const { path, go } = useStudio();
  const [, first = '', id = ''] = path.split('/');
  switch (first) {
    case '': return <Home />;
    case 'chat': return <Chat id={id} />;
    case 'apps': return id ? <AppPage key={id} id={id} /> : <Apps />;
    case 'projects': return <Projects id={id} />;
    case 'automations': return <Automations />;
    case 'activity': return <Activity id={id} />;
    case 'approvals': return <Approvals />;
    case 'templates': return <Templates />;
    case 'extensions': return <Extensions />;
    case 'connections': return <Connections />;
    case 'devices': return <Devices />;
    case 'settings': return <Settings />;
    case 'help': return <Help />;
    case 'components': return <Showcase />;
    default: return <Empty text="There is nothing at this address."><Button onClick={() => go('/')}>Go to Home</Button></Empty>;
  }
}

/** Tells about finished runs, and what an app itself wants to say, in the corner and if wanted through the system. */
function useNotices() {
  const { state, pref, tell, path } = useStudio();
  const { data: runs } = useData<RunCard[]>('runs');
  const told = useRef<Set<string> | null>(null);
  const wanted = pref<string>('notifications.results');
  const system = pref<boolean>('notifications.browser');
  const sound = pref<boolean>('notifications.sound');
  const [dnd, quiet, from, to] = [pref<boolean>('notifications.dnd'), pref<boolean>('notifications.quiet'), pref<string>('notifications.quiet_from'), pref<string>('notifications.quiet_to')];
  useEffect(() => {
    if (!state || !runs) return;
    const all = [
      ...state.notices.map((n) => ({ key: `n${n.id}`, name: n.name, text: n.text, bad: false, show: wanted !== 'none', run: n.run, open: false })),
      ...runs.filter((r) => r.finished).map((r) => ({ key: r.id, name: r.name, text: r.state, bad: r.group === 'bad', show: wanted === 'all' || (wanted === 'problems' && r.group === 'bad'), run: r.id, open: path === `/apps/${seg(r.app)}` || path === `/activity/${seg(r.id)}` })),
    ];
    // What was there when the page opened is not news.
    const before = told.current;
    told.current = new Set(all.map((x) => x.key));
    if (!before || silent(new Date(), dnd, quiet, from, to)) return;
    const fresh = all.filter((y) => y.show && !y.open && !before.has(y.key)).slice(0, 3);
    if (fresh.length && sound) tone();
    for (const x of fresh) {
      tell(`${x.name}: ${x.text}`, x.bad ? 'error' : 'info', `/activity/${seg(x.run)}`);
      if (system && 'Notification' in window && Notification.permission === 'granted') new Notification(x.name, { body: x.text, icon: '/mark.png' });
    }
  }, [state, runs, wanted, system, sound, dnd, quiet, from, to, tell, path]);
}

function Frame() {
  const s = useStyles();
  const { me, state, path, go, pref, setPref, may, act, toasts, reload, canGo } = useStudio();
  const [palette, setPalette] = useState<'' | 'all' | 'commands'>('');
  const [asking, setAsking] = useState(false);
  const [record, setRecord] = useState<Asked | null>(null);
  const asked = useMemo(() => ({ record, ask: (one: Asked | null) => { setRecord(one); if (one) setAsking(true); } }), [record]);
  const dnd = pref<boolean>('notifications.dnd');
  const space = me.workspaces.find((w) => w.id === me.workspace)?.name ?? '';
  const hint = (id: string, text: string) => { const c = COMMANDS.find((x) => x.id === id); const keys = c && shortcutOf(c, me.shortcuts); return keys ? `${text} (${shown(keys)})` : text; };
  const running = useMemo(() => new Map<string, () => void>(), []);
  const labels = pref<boolean>('navigation.labels');
  const arrows = useArrowNavigationGroup({ axis: 'both', circular: true, memorizeCurrent: true });
  const places = ordered(pref<string[]>('navigation.order'), pref<string[]>('navigation.hidden'));
  const here = `/${path.split('/')[1] ?? ''}`;
  useNotices();
  // The server opens the page before it has started everything else.
  const [early, setEarly] = useState(true);
  useEffect(() => { const timer = setTimeout(() => setEarly(false), 3000); return () => clearTimeout(timer); }, []);
  const started = useRef(false);
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const page = pref<string>('start.page');
    if (path === '/' && page !== 'home') go(`/${page}`);
  }, [pref, path, go]);
  useEffect(() => {
    const name = PLACES.find((p) => p.to === here)?.name ?? (here === '/settings' ? 'Settings' : here === '/help' ? 'Help' : '');
    document.title = name ? `${name} – ${PRODUCT}` : PRODUCT;
  }, [here]);
  useEffect(() => {
    const press = (e: KeyboardEvent) => {
      const keys = keysOf(e);
      if (!keys || e.repeat) return;
      const command = COMMANDS.find((c) => shortcutOf(c, me.shortcuts) === keys);
      if (!command || (command.field && inText(e.target))) return;
      // A dialog is a question that must be answered first.
      if (document.querySelector('[role=dialog],[role=alertdialog]') && command.id !== 'palette') return;
      const work = running.get(command.id) ?? (command.to ? () => go(command.to ?? '/') : undefined);
      if (!work) return;
      e.preventDefault();
      work();
    };
    addEventListener('keydown', press);
    return () => removeEventListener('keydown', press);
  }, [me.shortcuts, running, go]);
  const others = [...places.filter((p) => !p.main), HELP, SETTINGS];
  const count = (id: string) => (id === 'approvals' ? state?.approvals : id === 'activity' ? state?.problems : 0) ?? 0;
  return (
    <Running.Provider value={running}><AskedAbout.Provider value={asked}>
      <Global open={setPalette} assistant={here === '/chat' ? null : () => setAsking(!asking)} />
      <a className="skip" href="#content" onClick={(e) => { e.preventDefault(); document.getElementById('content')?.focus(); }}>Skip to content</a>
      <div className={s.frame}>
        <header className={s.top}>
          <div className={s.side}><div className={s.brand}><img src="/mark.png" alt="" width={44} height={22} /><Text weight="semibold">{PRODUCT}</Text></div>
          <div className={s.trail}>
            <Tooltip content={hint('back', 'Back')} relationship="label"><Button appearance="subtle" icon={<ArrowLeftRegular />} disabled={!canGo.back} onClick={() => history.back()} /></Tooltip>
            <Tooltip content={hint('forward', 'Forward')} relationship="label"><Button appearance="subtle" icon={<ArrowRightRegular />} disabled={!canGo.forward} onClick={() => history.forward()} /></Tooltip>
          </div></div>
          <Button className={s.searchButton} icon={<SearchRegular />} aria-label="Search or run a command" onClick={() => setPalette('all')}><span className={s.long}>Search or run a command</span><span className={s.short}>Search</span><span className={s.searchKeys} aria-hidden>{shown(shortcutOf(COMMANDS[0] as Command, me.shortcuts))}</span></Button>
          <div className={mergeClasses(s.side, s.end)}>
          {here !== '/chat' && <Tooltip content={hint('assistant', ASSISTANT)} relationship="label"><Button appearance="subtle" aria-pressed={asking} icon={asking ? <BotSparkleFilled /> : <BotSparkleRegular />} onClick={() => setAsking(!asking)} /></Tooltip>}
          <Menu>
            <MenuTrigger disableButtonEnhancement><Button className={s.space} appearance="subtle" icon={<BuildingRegular />} aria-label={`Workspace ${space}. Switch`}><span>{space}</span></Button></MenuTrigger>
            <MenuPopover><MenuList>
              {me.workspaces.map((w) => <MenuItem key={w.id} icon={w.id === me.workspace ? <CheckmarkRegular /> : <span />} secondaryContent={w.role} onClick={() => { if (w.id !== me.workspace) void act(async () => { await post(`workspace/${seg(w.id)}`); await reload(); go('/'); }); }}>{w.name}</MenuItem>)}
              <MenuDivider /><MenuItem onClick={() => go('/settings?group=People')}>People and workspaces</MenuItem>
            </MenuList></MenuPopover>
          </Menu>
          <Menu>
            <MenuTrigger disableButtonEnhancement><Tooltip content="Notifications" relationship="label"><Button appearance="subtle" icon={dnd ? <AlertOffRegular /> : <AlertRegular />} /></Tooltip></MenuTrigger>
            <MenuPopover><MenuList>
              <MenuItem icon={dnd ? <CheckmarkRegular /> : <span />} onClick={() => void act(() => setPref('notifications.dnd', !dnd))}>Do not disturb</MenuItem>
              <MenuItem icon={<SettingsRegular />} onClick={() => go('/settings?group=Notifications')}>Settings for notifications</MenuItem><MenuDivider />
              {state?.notices.length ? state.notices.slice(0, 8).map((n) => <MenuItem key={n.id} icon={<HistoryRegular />} secondaryContent={ago(n.at)} onClick={() => go(`/activity/${seg(n.run)}`)}>{`${n.name}: ${n.text}`.slice(0, 90)}</MenuItem>) : <MenuItem disabled icon={<span />}>No notifications yet</MenuItem>}
            </MenuList></MenuPopover>
          </Menu>
          <Menu>
            <MenuTrigger disableButtonEnhancement><Button appearance="subtle" aria-label={`Profile of ${me.name}`} icon={<Avatar name={me.name} size={28} color="brand" />} /></MenuTrigger>
            <MenuPopover><MenuList>
              <MenuItem disabled>{me.name}, {me.role}</MenuItem><MenuDivider />
              <MenuItem icon={<SettingsRegular />} onClick={() => go('/settings')}>Settings</MenuItem>
              <MenuItem icon={<ShieldRegular />} onClick={() => go('/settings?group=Privacy')}>Privacy and sign-ins</MenuItem>
              <MenuItem icon={<SignOutRegular />} onClick={() => void act(async () => { await post('logout'); await reload(); })}>Sign out</MenuItem>
            </MenuList></MenuPopover>
          </Menu></div>
        </header>
        <div className={s.bars}>
          {state && !state.agent.ready && (state.agent.starting || early) && <MessageBar layout="multiline"><MessageBarBody>The background process is starting.</MessageBarBody></MessageBar>}
          {state && !state.agent.ready && !state.agent.starting && !early && (
            <MessageBar intent="error" layout="multiline"><MessageBarBody>Automations do not run now: the background process has stopped.</MessageBarBody>
              {may('manage') && <MessageBarActions><Button size="small" onClick={() => void act(() => post('devices/this/restart'), 'It runs again.')}>Start it</Button></MessageBarActions>}
            </MessageBar>
          )}
          {state?.agent.paused && (
            <MessageBar intent="warning" layout="multiline"><MessageBarBody>Automations are paused. Nothing starts by itself.</MessageBarBody>
              {may('run') && <MessageBarActions><Button size="small" onClick={() => void act(() => post('pause', { on: false }))}>Continue</Button></MessageBarActions>}
            </MessageBar>
          )}
        </div>
        <div className={s.body}>
          <nav className={mergeClasses(s.rail, !labels && s.narrow)} aria-label="Main" {...arrows}>
            {places.filter((p) => p.main).map((p) => <span key={p.id} className={FOLDED.has(p.id) ? s.fold : s.inline}><RailItem place={p} here={here === p.to} count={count(p.id)} labels={labels} /></span>)}
            <span className={s.gap} />
            {others.map((p) => <span key={p.id} className={s.fold}><RailItem place={p} here={here === p.to} count={0} labels={labels} /></span>)}
            <More places={[...places.filter((p) => FOLDED.has(p.id)), ...others]} count={count('approvals') + count('activity')} here={here} />
          </nav>
          <main id="content" className={s.main} tabIndex={-1}><Suspense fallback={<Spinner style={{ padding: 60 }} label="Loading" />}><Content /></Suspense></main>
          {asking && here !== '/chat' && <Suspense fallback={null}><Assistant key={me.workspace} onClose={() => setAsking(false)} /></Suspense>}
        </div>
      </div>
      {palette && <Palette only={palette === 'commands'} onClose={() => setPalette('')} />}
      <div className={s.toasts} role="status">
        {toasts.map((t) => <Notice key={t.id} t={t} />)}
      </div>
    </AskedAbout.Provider></Running.Provider>
  );
}
/** A notice goes by itself, later when it leads somewhere, and never while somebody points at it or is in it. An error stays until it is closed. */
function Notice({ t }: { t: Toast }) {
  const { dismiss, go } = useStudio();
  const [under, setUnder] = useState(false);
  const [inside, setInside] = useState(false);
  const held = under || inside;
  useEffect(() => {
    if (held || t.kind === 'error') return;
    const timer = setTimeout(() => dismiss(t.id), t.to ? 12_000 : 6_000);
    return () => clearTimeout(timer);
  }, [held, t, dismiss]);
  return (
    <MessageBar intent={t.kind} layout="multiline" onMouseEnter={() => setUnder(true)} onMouseLeave={() => setUnder(false)} onFocus={() => setInside(true)} onBlur={(e) => setInside(e.currentTarget.contains(e.relatedTarget))}><MessageBarBody style={{ whiteSpace: 'pre-line' }}>{t.text}</MessageBarBody>
      <MessageBarActions containerAction={<Button appearance="transparent" size="small" icon={<DismissRegular />} aria-label="Close message" onClick={() => dismiss(t.id)} />}>
        {t.to && <Button size="small" onClick={() => { dismiss(t.id); go(t.to ?? '/'); }}>Open</Button>}
      </MessageBarActions>
    </MessageBar>
  );
}
/** Commands that work everywhere. */
function Global({ open, assistant }: { open: (what: 'all' | 'commands') => void; assistant: (() => void) | null }) {
  const { pref, setPref, act, canGo } = useStudio();
  useCommand('palette', () => open('all'));
  useCommand('commands', () => open('commands'));
  useCommand('assistant', assistant);
  useCommand('back', canGo.back ? () => history.back() : null);
  useCommand('forward', canGo.forward ? () => history.forward() : null);
  useCommand('dnd', () => void act(() => setPref('notifications.dnd', !pref('notifications.dnd'))));
  useCommand('view.rail', () => void act(() => setPref('navigation.labels', !pref('navigation.labels'))));
  useCommand('theme', () => void act(() => setPref('appearance.theme', pref('appearance.theme') === 'dark' ? 'light' : 'dark')));
  return null;
}

function Themed() {
  const { pref } = useStudio();
  const system = useMedia('(prefers-color-scheme: dark)');
  const still = useMedia('(prefers-reduced-motion: reduce)');
  const { theme, dark } = themeFor(pref('appearance.theme'), system, pref('appearance.accent'));
  const zoom = pref<number>('appearance.zoom');
  const code = pref<number>('appearance.code_size');
  const looks = `${dark ? 'dark ' : ''}${still || pref('appearance.motion') === 'reduced' ? 'quiet ' : ''}${pref('appearance.density') === 'compact' ? 'compact' : ''}`;
  useEffect(() => {
    // Also dialogs and menus, which live outside of the frame.
    document.documentElement.style.setProperty('zoom', String(zoom / 100));
    document.documentElement.style.setProperty('--code-size', `${code}px`);
    document.body.className = looks;
    document.documentElement.style.colorScheme = dark ? 'dark' : 'light';
  }, [zoom, looks, dark, code]);
  return <Dark.Provider value={dark}><FluentProvider theme={theme} style={{ height: '100%' }}><Frame /></FluentProvider></Dark.Provider>;
}
export function App() {
  const system = useMedia('(prefers-color-scheme: dark)');
  return <StudioProvider out={(off) => <FluentProvider theme={themeFor('system', system).theme} style={{ height: '100%' }}><Login off={off} /></FluentProvider>}><Themed /></StudioProvider>;
}
