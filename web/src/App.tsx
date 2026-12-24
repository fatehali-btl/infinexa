/** The frame of the application: theme, top bar, navigation and the page of the address. */
import {
  Avatar, Button, CounterBadge, FluentProvider, makeStyles, Menu, MenuDivider, MenuItem, MenuList, MenuPopover, MenuTrigger, mergeClasses,
  useArrowNavigationGroup, MessageBar, MessageBarActions, MessageBarBody, Spinner, Text, tokens, Tooltip,
} from '@fluentui/react-components';
import { AlertOffRegular, AlertRegular, ArrowLeftRegular, ArrowRightRegular, BuildingRegular, CheckmarkRegular, DismissRegular, QuestionCircleFilled, QuestionCircleRegular, SearchRegular, SettingsFilled, SettingsRegular } from '@fluentui/react-icons';
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react';
import { post } from './api';
import { COMMANDS, inText, keysOf, Running, shortcutOf, shown, useCommand } from './commands';
import { Dark } from './dark';
import { Login } from './pages/Login';
import { Palette } from './pages/Palette';
import { ago, Empty } from './parts';
import { ordered, type Place, PLACES } from './places';
import { StudioProvider, useData, useStudio } from './studio';
import { themeFor } from './theme';
import { silent, tone } from './times';
import type { RunCard } from './types';

const Home = lazy(() => import('./pages/Home'));
const Chat = lazy(() => import('./pages/Chat'));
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
  frame: { display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gridTemplateRows: '48px auto minmax(0, 1fr)', height: '100%', backgroundColor: tokens.colorNeutralBackground3 },
  top: { display: 'flex', alignItems: 'center', gap: '12px', padding: '0 12px', minWidth: 0 },
  brand: { display: 'flex', alignItems: 'center', gap: '8px', whiteSpace: 'nowrap', '@media (max-width: 760px)': { '& span': { display: 'none' } } },
  search: { flex: '1 1 auto', display: 'flex', justifyContent: 'center', minWidth: 0 },
  searchButton: { width: 'min(460px, 100%)', minWidth: 0, whiteSpace: 'nowrap', overflow: 'hidden', justifyContent: 'flex-start', fontWeight: tokens.fontWeightRegular, color: tokens.colorNeutralForeground3 },
  trail: { display: 'flex', '@media (max-width: 640px)': { display: 'none' } },
  space: { maxWidth: '190px', minWidth: 0, fontWeight: tokens.fontWeightRegular, '& span': { overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }, '@media (max-width: 900px)': { minWidth: '32px', padding: '0 6px', '& > span:last-child': { display: 'none' } } },
  bars: { display: 'flex', flexDirection: 'column', gap: '4px', padding: '0 12px' },
  body: { display: 'grid', gridTemplateColumns: 'auto minmax(0, 1fr)', minHeight: 0, '@media (max-width: 640px)': { gridTemplateColumns: 'minmax(0, 1fr)', gridTemplateRows: 'minmax(0, 1fr) auto' } },
  rail: { display: 'flex', flexDirection: 'column', width: '76px', padding: '4px', gap: '2px', overflowY: 'auto', scrollbarWidth: 'thin', '@media (max-width: 640px)': { flexDirection: 'row', width: 'auto', order: 2, overflowX: 'auto' } },
  narrow: { width: '48px' },
  item: { position: 'relative', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '2px', padding: '8px 2px 6px', border: 'none', background: 'none', borderRadius: tokens.borderRadiusLarge, color: tokens.colorNeutralForeground2, cursor: 'pointer', fontFamily: 'inherit', fontSize: '11px', lineHeight: '14px', '& svg': { width: '22px', height: '22px' }, ':hover': { backgroundColor: tokens.colorNeutralBackground3Hover, color: tokens.colorBrandForeground1 }, ':focus-visible': { outline: `2px solid ${tokens.colorStrokeFocus2}`, outlineOffset: '-2px' }, '@media (max-width: 640px)': { flex: '0 0 64px' } },
  on: { color: tokens.colorBrandForeground1, backgroundColor: tokens.colorNeutralBackground1, fontWeight: tokens.fontWeightSemibold },
  badge: { position: 'absolute', top: '4px', right: '12px' },
  gap: { flex: 1, minHeight: '8px' },
  main: { overflowY: 'auto', minWidth: 0, minHeight: 0, backgroundColor: tokens.colorNeutralBackground2, borderTopLeftRadius: tokens.borderRadiusXLarge, borderTop: `1px solid ${tokens.colorNeutralStroke2}`, borderLeft: `1px solid ${tokens.colorNeutralStroke2}`, '@media (max-width: 640px)': { borderTopLeftRadius: 0, borderLeft: 'none' } },
  toasts: { position: 'fixed', right: '16px', bottom: '16px', zIndex: 1000, display: 'flex', flexDirection: 'column', gap: '8px', width: 'min(400px, calc(100vw - 32px))', '@media (max-width: 640px)': { bottom: '72px' } },
});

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
      ...runs.filter((r) => r.finished).map((r) => ({ key: r.id, name: r.name, text: r.state, bad: r.group === 'bad', show: wanted === 'all' || (wanted === 'problems' && r.group === 'bad'), run: r.id, open: path === `/apps/${r.app}` || path === `/activity/${r.id}` })),
    ];
    // What was there when the page opened is not news.
    const before = told.current;
    told.current = new Set(all.map((x) => x.key));
    if (!before || silent(new Date(), dnd, quiet, from, to)) return;
    const fresh = all.filter((y) => y.show && !y.open && !before.has(y.key)).slice(0, 3);
    if (fresh.length && sound) tone();
    for (const x of fresh) {
      tell(`${x.name}: ${x.text}`, x.bad ? 'error' : 'info', `/activity/${x.run}`);
      if (system && 'Notification' in window && Notification.permission === 'granted') new Notification(x.name, { body: x.text, icon: '/mark.png' });
    }
  }, [state, runs, wanted, system, sound, dnd, quiet, from, to, tell, path]);
}

function Frame() {
  const s = useStyles();
  const { me, state, path, go, pref, setPref, may, act, toasts, dismiss, reload, canGo } = useStudio();
  const [palette, setPalette] = useState<'' | 'all' | 'commands'>('');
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
    document.title = name ? `${name} – AutoPilot Studio Next` : 'AutoPilot Studio Next';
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
  const count = (id: string) => (id === 'approvals' ? state?.approvals : id === 'activity' ? state?.problems : 0) ?? 0;
  return (
    <Running.Provider value={running}>
      <Global open={setPalette} />
      <a className="skip" href="#content" onClick={(e) => { e.preventDefault(); document.getElementById('content')?.focus(); }}>Skip to content</a>
      <div className={s.frame}>
        <header className={s.top}>
          <div className={s.brand}><img src="/mark.png" alt="" width={44} height={22} /><Text weight="semibold">AutoPilot Studio Next</Text></div>
          <div className={s.trail}>
            <Tooltip content={hint('back', 'Back')} relationship="label"><Button appearance="subtle" icon={<ArrowLeftRegular />} disabled={!canGo.back} onClick={() => history.back()} /></Tooltip>
            <Tooltip content={hint('forward', 'Forward')} relationship="label"><Button appearance="subtle" icon={<ArrowRightRegular />} disabled={!canGo.forward} onClick={() => history.forward()} /></Tooltip>
          </div>
          <div className={s.search}><Button className={s.searchButton} icon={<SearchRegular />} onClick={() => setPalette('all')}>Search or run a command</Button></div>
          <Menu>
            <MenuTrigger disableButtonEnhancement><Button className={s.space} appearance="subtle" icon={<BuildingRegular />} aria-label={`Workspace ${space}. Switch`}><span>{space}</span></Button></MenuTrigger>
            <MenuPopover><MenuList>
              {me.workspaces.map((w) => <MenuItem key={w.id} icon={w.id === me.workspace ? <CheckmarkRegular /> : <span />} secondaryContent={w.role} onClick={() => { if (w.id !== me.workspace) void act(async () => { await post(`workspace/${w.id}`); await reload(); go('/'); }); }}>{w.name}</MenuItem>)}
              <MenuDivider /><MenuItem onClick={() => go('/settings?group=People')}>People and workspaces</MenuItem>
            </MenuList></MenuPopover>
          </Menu>
          <Menu>
            <MenuTrigger disableButtonEnhancement><Tooltip content="Notifications" relationship="label"><Button appearance="subtle" icon={dnd ? <AlertOffRegular /> : <AlertRegular />} /></Tooltip></MenuTrigger>
            <MenuPopover><MenuList>
              <MenuItem icon={dnd ? <CheckmarkRegular /> : <span />} onClick={() => void act(() => setPref('notifications.dnd', !dnd))}>Do not disturb</MenuItem>
              <MenuItem onClick={() => go('/settings?group=Notifications')}>Settings for notifications</MenuItem><MenuDivider />
              {state?.notices.length ? state.notices.slice(0, 8).map((n) => <MenuItem key={n.id} secondaryContent={ago(n.at)} onClick={() => go(`/activity/${n.run}`)}>{`${n.name}: ${n.text}`.slice(0, 90)}</MenuItem>) : <MenuItem disabled>No notifications yet</MenuItem>}
            </MenuList></MenuPopover>
          </Menu>
          <Menu>
            <MenuTrigger disableButtonEnhancement><Button appearance="subtle" aria-label={`Profile of ${me.name}`} icon={<Avatar name={me.name} size={28} color="brand" />} /></MenuTrigger>
            <MenuPopover><MenuList>
              <MenuItem disabled>{me.name}, {me.role}</MenuItem><MenuDivider />
              <MenuItem onClick={() => go('/settings')}>Settings</MenuItem>
              <MenuItem onClick={() => go('/settings?group=Privacy')}>Privacy and sign-ins</MenuItem>
              <MenuItem onClick={() => void act(async () => { await post('logout'); await reload(); })}>Sign out</MenuItem>
            </MenuList></MenuPopover>
          </Menu>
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
            {places.filter((p) => p.main).map((p) => <RailItem key={p.id} place={p} here={here === p.to} count={count(p.id)} labels={labels} />)}
            <span className={s.gap} />
            {places.filter((p) => !p.main).map((p) => <RailItem key={p.id} place={p} here={here === p.to} count={0} labels={labels} />)}
            <RailItem place={{ id: 'help', name: 'Help', to: '/help', icon: QuestionCircleRegular, on: QuestionCircleFilled, main: false }} here={here === '/help'} count={0} labels={labels} />
            <RailItem place={{ id: 'settings', name: 'Settings', to: '/settings', icon: SettingsRegular, on: SettingsFilled, main: false }} here={here === '/settings'} count={0} labels={labels} />
          </nav>
          <main id="content" className={s.main} tabIndex={-1}><Suspense fallback={<Spinner style={{ padding: 60 }} label="Loading" />}><Content /></Suspense></main>
        </div>
      </div>
      {palette && <Palette only={palette === 'commands'} onClose={() => setPalette('')} />}
      <div className={s.toasts} role="status">
        {toasts.map((t) => (
          <MessageBar key={t.id} intent={t.kind} layout="multiline"><MessageBarBody style={{ whiteSpace: 'pre-line' }}>{t.text}</MessageBarBody>
            <MessageBarActions containerAction={<Button appearance="transparent" size="small" icon={<DismissRegular />} aria-label="Close message" onClick={() => dismiss(t.id)} />}>
              {t.to && <Button size="small" onClick={() => { dismiss(t.id); go(t.to ?? '/'); }}>Open</Button>}
            </MessageBarActions>
          </MessageBar>
        ))}
      </div>
    </Running.Provider>
  );
}
/** Commands that work everywhere. */
function Global({ open }: { open: (what: 'all' | 'commands') => void }) {
  const { pref, setPref, act, canGo } = useStudio();
  useCommand('palette', () => open('all'));
  useCommand('commands', () => open('commands'));
  useCommand('back', canGo.back ? () => history.back() : null);
  useCommand('forward', canGo.forward ? () => history.forward() : null);
  useCommand('dnd', () => void act(() => setPref('notifications.dnd', !pref('notifications.dnd'))));
  useCommand('view.rail', () => void act(() => setPref('navigation.labels', !pref('navigation.labels'))));
  useCommand('theme', () => void act(() => setPref('appearance.theme', pref('appearance.theme') === 'dark' ? 'light' : 'dark')));
  return null;
}

const media = (query: string) => window.matchMedia(query);
function useMedia(query: string) {
  const [on, setOn] = useState(() => media(query).matches);
  useEffect(() => { const m = media(query); const change = () => setOn(m.matches); m.addEventListener('change', change); return () => m.removeEventListener('change', change); }, [query]);
  return on;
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
