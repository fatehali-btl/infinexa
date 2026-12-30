/** Pieces that all pages use, so that the same thing looks and behaves the same everywhere. */
import {
  Badge, Button, Dialog, DialogActions, DialogBody, DialogContent, DialogSurface, DialogTitle, makeStyles, MessageBar, MessageBarActions, MessageBarBody, Spinner, Text, ToggleButton, tokens,
} from '@fluentui/react-components';
import {
  AlertRegular, AppsListRegular, ArrowMoveRegular, BotRegular, BranchForkRegular, BranchRegular, CheckmarkCircleFilled, ChatRegular, ClockRegular, CodeRegular,
  CopyRegular, DataTrendingRegular, DesktopRegular, DocumentMultipleRegular, DocumentRegular, ErrorCircleFilled, FilterRegular, FlashRegular, FolderRegular,
  GlobeRegular, GridRegular, HardDriveRegular, SearchRegular, SendRegular, ShieldRegular, SubtractCircleRegular, WarningFilled,
} from '@fluentui/react-icons';
import { type ComponentType, type ReactNode } from 'react';
import { useTroubles } from './troubles';
import type { Group } from './types';

export { ago } from './times';

const ICONS: Record<string, ComponentType> = {
  bolt: FlashRegular, bell: AlertRegular, branch: BranchRegular, git: BranchRegular, merge: BranchForkRegular, chart: DataTrendingRegular, chat: ChatRegular,
  code: CodeRegular, computer: DesktopRegular, copy: CopyRegular, drive: HardDriveRegular, export: ArrowMoveRegular, files: DocumentMultipleRegular,
  filter: FilterRegular, globe: GlobeRegular, grid: GridRegular, list: AppsListRegular, search: SearchRegular, send: SendRegular, shield: ShieldRegular,
  template: DocumentRegular, folder: FolderRegular, assistant: BotRegular,
};
const useStyles = makeStyles({
  soft: { color: tokens.colorNeutralForeground3 },
  empty: { display: 'flex', flexDirection: 'column', alignItems: 'center', textAlign: 'center', gap: '10px', padding: '48px 16px', color: tokens.colorNeutralForeground3 },
  tile: { width: '36px', height: '36px', borderRadius: tokens.borderRadiusLarge, display: 'grid', placeItems: 'center', fontSize: tokens.fontSizeBase500, flexShrink: 0, color: tokens.colorBrandForeground1, backgroundColor: tokens.colorBrandBackground2 },
  // A long reason goes on in the next line instead of being cut off. The symbol stays beside the first one.
  state: { display: 'inline-flex', alignItems: 'flex-start', gap: '6px', '& > :first-child': { flexShrink: 0, marginTop: '2px' } },
  // One box holds the text and what belongs to it, as in a chat app people already know.
  prompt: { display: 'flex', flexDirection: 'column', gap: '4px', padding: '8px 10px', borderRadius: '16px', border: `1px solid ${tokens.colorNeutralStroke1}`, backgroundColor: tokens.colorNeutralBackground1, boxShadow: tokens.shadow4, ':focus-within': { border: `1px solid ${tokens.colorBrandStroke1}`, boxShadow: `0 0 0 1px ${tokens.colorBrandStroke1}, ${tokens.shadow4}` }, '& .fui-Textarea.fui-Textarea.fui-Textarea': { border: 'none', outline: 'none', backgroundColor: 'transparent', '::after': { display: 'none' } } },
  views: { display: 'inline-flex', gap: '2px', padding: '2px', borderRadius: tokens.borderRadiusMedium, border: `1px solid ${tokens.colorNeutralStroke1}`, backgroundColor: tokens.colorNeutralBackground1 },
  danger: {
    backgroundColor: tokens.colorStatusDangerBackground3,
    ':hover': { backgroundColor: tokens.colorStatusDangerBackground3Hover }, ':hover:active': { backgroundColor: tokens.colorStatusDangerBackground3Pressed },
  },
  good: { color: tokens.colorPaletteGreenForeground1 }, bad: { color: tokens.colorPaletteRedForeground1 }, warning: { color: tokens.colorPaletteMarigoldForeground1 },
});

export function Icon({ name }: { name: string }) {
  const Found = ICONS[name] ?? FlashRegular;
  return <span className={useStyles().tile} aria-hidden><Found /></span>;
}
export function Empty({ text, children }: { text: string; children?: ReactNode }) {
  return <div className={useStyles().empty}><img src="/mark.png" alt="" width={72} height={36} /><Text>{text}</Text>{children}</div>;
}
export function Loading() {
  const troubles = useTroubles();
  if (!troubles.length) return <Spinner label="Loading" style={{ padding: 40 }} />;
  return <div><MessageBar intent="error" layout="multiline"><MessageBarBody>{[...new Set(troubles.map((x) => x.text))].join(' ')}</MessageBarBody><MessageBarActions><Button size="small" onClick={() => troubles.forEach((x) => x.again())}>Try again</Button></MessageBarActions></MessageBar></div>;
}
/** The box in which a person writes to the assistant. */
export function Prompt({ children }: { children: ReactNode }) { return <div className={useStyles().prompt}>{children}</div>; }
/** Soft for less important text. */
export function Soft({ children }: { children: ReactNode }) { return <Text size={200} className={useStyles().soft}>{children}</Text>; }

/** What an app is for. One that only repeats its name says nothing. */
export const about = (app: { name: string; description: string }) => (app.description.trim() === app.name.trim() ? '' : app.description);
/** The two views of an app. Both names always stand there, so nobody has to guess whether a name is the present view or the other one. */
export function Views({ technical, onChange }: { technical: boolean; onChange: (technical: boolean) => void }) {
  return (
    <div role="group" aria-label="View" className={useStyles().views}>
      {[false, true].map((x) => <ToggleButton key={String(x)} size="small" appearance="subtle" checked={technical === x} onClick={() => onChange(x)}>{x ? 'Technical view' : 'Normal view'}</ToggleButton>)}
    </div>
  );
}

/** A state as symbol and word, so that colour never says it alone. */
export function StateMark({ group, text }: { group: Group; text: string }) {
  const s = useStyles();
  const mark = {
    good: <CheckmarkCircleFilled className={s.good} />, bad: <ErrorCircleFilled className={s.bad} />, warning: <WarningFilled className={s.warning} />,
    busy: <span aria-hidden><Spinner size="extra-tiny" /></span>, waiting: <ClockRegular />, neutral: <SubtractCircleRegular />,
  }[group];
  return <span className={s.state}>{mark}<span>{text}</span></span>;
}
const APP_STATES: Record<string, [string, 'success' | 'warning' | 'danger' | 'informative' | 'brand']> = {
  on: ['On', 'success'], ready: ['Ready', 'success'], off: ['Off', 'informative'], review: ['Needs approval', 'warning'], incomplete: ['Incomplete', 'warning'],
  rejected: ['Not approved', 'danger'], blocked: ['Extension missing', 'danger'], problem: ['Problem', 'danger'], archived: ['Archived', 'informative'],
};
export function AppState({ state }: { state: string }) {
  const [text, color] = APP_STATES[state] ?? [state, 'informative'];
  return <Badge appearance="tint" color={color}>{text}</Badge>;
}

export function Ask({ open, title, text, yes, danger, onYes, onNo, children, blocked }: {
  open: boolean; title: string; text?: string; yes: string; danger?: boolean; onYes: () => void; onNo: () => void; children?: ReactNode; blocked?: boolean;
}) {
  const s = useStyles();
  return (
    <Dialog open={open} onOpenChange={(_, d) => { if (!d.open) onNo(); }}>
      <DialogSurface>
        <DialogBody>
          <DialogTitle>{title}</DialogTitle>
          <DialogContent>{text && <p style={{ marginTop: 0 }}>{text}</p>}{children}</DialogContent>
          <DialogActions>
            <Button onClick={onNo}>Cancel</Button>
            <Button appearance="primary" disabled={blocked} onClick={onYes} className={danger && !blocked ? s.danger : undefined}>{yes}</Button>
          </DialogActions>
        </DialogBody>
      </DialogSurface>
    </Dialog>
  );
}

/** How large a file is. */
export const fileSize = (n: number) => (n < 1024 * 1024 ? `${Math.max(1, Math.round(n / 1024)).toLocaleString()} KB` : `${(n / 1024 / 1024).toFixed(n < 100 * 1024 * 1024 ? 1 : 0)} MB`);

export const lasted = (seconds: number) => (seconds < 60 ? `${seconds.toFixed(1)} s` : `${Math.floor(seconds / 60)} min ${Math.round(seconds % 60)} s`);
