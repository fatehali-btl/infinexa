/** The layouts of all pages. A page chooses one of them and sets no width of its own. Which page uses which is in docs/engineering/10-design-system.md.
 * `Page` is one area with a head: workspace, dashboard, editor or form. `Split` puts a `Sidebar` beside the area: settings, list with detail, conversation. */
import {
  Button, Card, Input, type InputProps, makeStyles, mergeClasses, Table, TableBody, TableHeader, TableHeaderCell, TableRow, tokens, Tooltip,
} from '@fluentui/react-components';
import { ArrowLeftRegular, SearchRegular } from '@fluentui/react-icons';
import { Children, type ComponentType, type HTMLAttributes, type ReactNode, useRef } from 'react';
import { COMMANDS, shortcutOf, shown, useCommand } from './commands';
import { Soft } from './parts';
import { useStudio } from './studio';

/** workspace: lists, cards and tables over the whole width. dashboard: a main area with a narrower one beside it. editor: as high as the window. form: a few fields, no wider than people read. */
export type Layout = 'workspace' | 'dashboard' | 'editor' | 'form';
const LINE = `1px solid ${tokens.colorNeutralStroke2}`;
const useStyles = makeStyles({
  page: { display: 'flex', flexDirection: 'column', minHeight: '100%', minWidth: 0 },
  // The head stays while the content scrolls, so that title and main action are always there.
  head: { position: 'sticky', top: 0, zIndex: 4, display: 'flex', flexDirection: 'column', gap: '10px', padding: '14px 24px', backgroundColor: tokens.colorNeutralBackground2, borderBottom: LINE, '@media (max-width: 760px)': { position: 'static', padding: '12px 14px' }, '@media (max-height: 560px)': { position: 'static' } },
  line: { display: 'flex', alignItems: 'center', gap: '8px 12px', flexWrap: 'wrap', minHeight: '32px' },
  grow: { flex: '1 1 260px', minWidth: 0, '@media (max-width: 760px)': { flexBasis: '200px' } },
  title: { margin: 0, fontSize: tokens.fontSizeBase500, lineHeight: tokens.lineHeightBase500, fontWeight: tokens.fontWeightSemibold, overflowWrap: 'anywhere' },
  actions: { display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' },
  tools: { display: 'flex', gap: '8px 12px', flexWrap: 'wrap', alignItems: 'center' },
  body: { display: 'flex', flexDirection: 'column', gap: '20px', padding: '20px 24px 40px', flex: 1, minWidth: 0, '@media (max-width: 760px)': { padding: '14px 14px 28px', gap: '16px' } },
  form: { maxWidth: '880px' },
  dashboard: { display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) clamp(320px, 26%, 460px)', gap: '24px', alignItems: 'start', alignContent: 'start', '@media (max-width: 1100px)': { gridTemplateColumns: 'minmax(0, 1fr)' } },
  area: { display: 'flex', flexDirection: 'column', gap: '20px', minWidth: 0 },
  // Sidebar and area scroll each for themselves. On a phone they are one below the other, and the page shows one of them.
  split: { display: 'flex', height: '100%', minHeight: 0, minWidth: 0, '@media (max-width: 760px)': { flexDirection: 'column', height: 'auto', minHeight: '100%' } },
  detail: { flex: 1, minWidth: 0, minHeight: 0, overflowY: 'auto', '@media (max-width: 760px)': { overflowY: 'visible' } },
  sidebar: { display: 'flex', flexDirection: 'column', flexShrink: 0, minHeight: 0, boxSizing: 'border-box', backgroundColor: tokens.colorNeutralBackground3, borderRight: LINE },
  own: { width: '296px', '@media (max-width: 1100px)': { width: '232px' }, '@media (max-width: 760px)': { width: 'auto', borderRight: 'none' } },
  sideHead: { display: 'flex', flexDirection: 'column', gap: '12px', padding: '16px 16px 10px' },
  sideList: { flex: 1, minHeight: 0, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '2px', padding: '2px 8px 8px' },
  sideFoot: { display: 'flex', flexDirection: 'column', gap: '2px', padding: '8px', borderTop: LINE },
  item: { position: 'relative', display: 'flex', alignItems: 'center', gap: '12px', width: '100%', minHeight: '40px', boxSizing: 'border-box', padding: '6px 12px', '@media (max-height: 840px)': { minHeight: '36px' }, border: 'none', borderRadius: tokens.borderRadiusMedium, background: 'none', color: tokens.colorNeutralForeground1, fontFamily: 'inherit', fontSize: tokens.fontSizeBase300, lineHeight: tokens.lineHeightBase300, textAlign: 'start', cursor: 'pointer', '& > svg': { width: '20px', height: '20px', flexShrink: 0 }, ':hover': { backgroundColor: tokens.colorNeutralBackground3Hover }, ':active': { backgroundColor: tokens.colorNeutralBackground3Pressed }, ':focus-visible': { outline: `2px solid ${tokens.colorStrokeFocus2}`, outlineOffset: '-2px' } },
  itemOn: { backgroundColor: tokens.colorNeutralBackground1, fontWeight: tokens.fontWeightSemibold, boxShadow: `inset 0 0 0 1px ${tokens.colorNeutralStroke2}`, '& > svg': { color: tokens.colorBrandForeground1 }, ':hover': { backgroundColor: tokens.colorNeutralBackground1Hover }, '::before': { content: '""', position: 'absolute', left: 0, top: '10px', bottom: '10px', width: '3px', borderRadius: '2px', backgroundColor: tokens.colorCompoundBrandStroke } },
  itemText: { flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', overflow: 'hidden', '& > span': { overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' } },
  section: { gap: '12px', minWidth: 0 },
  sectionHead: { display: 'flex', alignItems: 'center', gap: '10px', minHeight: '32px' },
  sectionTop: { alignItems: 'flex-start' },
  sectionIcon: { display: 'grid', flexShrink: 0, fontSize: tokens.fontSizeBase500, color: tokens.colorNeutralForeground2 },
  h2: { margin: 0, fontSize: tokens.fontSizeBase400, lineHeight: tokens.lineHeightBase400, fontWeight: tokens.fontWeightSemibold, overflowWrap: 'anywhere' },
  scroll: { overflowX: 'auto' },
  table: { tableLayout: 'auto' },
  wide: { minWidth: '100%', width: 'max-content' },
  find: { width: '280px', maxWidth: '100%', borderRadius: tokens.borderRadiusLarge, border: `1px solid ${tokens.colorNeutralStroke1}`, backgroundColor: tokens.colorNeutralBackground1, '@media (max-width: 760px)': { width: '100%' } },
  keys: { padding: '0 6px', borderRadius: tokens.borderRadiusSmall, border: `1px solid ${tokens.colorNeutralStroke2}`, color: tokens.colorNeutralForeground3, fontSize: tokens.fontSizeBase200, lineHeight: '18px', whiteSpace: 'nowrap', '@media (max-width: 1100px)': { display: 'none' } },
  cards: { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 280px), 1fr))', gap: '12px' },
  // Sections differ in height. Columns fill from top to bottom, so that a short one leaves no hole.
  sections: { columnGap: '16px', '& > *': { breakInside: 'avoid', marginBottom: '16px' }, marginBottom: '-16px' },
});

/** more: the menu “…” with what does not fit on a phone. It stands beside the title. */
export function Page({ title, text, more, actions, tools, layout = 'workspace', back, aside, children }: {
  title: string; text?: ReactNode; more?: ReactNode; actions?: ReactNode; tools?: ReactNode; layout?: Layout; back?: { label: string; go: () => void }; aside?: ReactNode; children: ReactNode;
}) {
  const s = useStyles();
  return (
    <div className={s.page} data-layout={layout}>
      <header className={s.head}>
        <div className={s.line}>
          {back && <Tooltip content={back.label} relationship="label"><Button appearance="subtle" icon={<ArrowLeftRegular />} onClick={back.go} /></Tooltip>}
          <div className={s.grow}><h1 className={s.title}>{title}</h1>{text && <Soft>{text}</Soft>}</div>
          {more}
          {actions && <div className={s.actions}>{actions}</div>}
        </div>
        {tools && <div className={s.tools}>{tools}</div>}
      </header>
      {layout === 'dashboard' ? <div className={mergeClasses(s.body, s.dashboard)}><div className={s.area}>{children}</div><div className={s.area}>{aside}</div></div>
        : <div className={mergeClasses(s.body, layout === 'form' && s.form)}>{children}</div>}
    </div>
  );
}

/** A sidebar and what is chosen in it, beside each other over the whole room. */
export function Split({ side, children }: { side: ReactNode; children?: ReactNode }) {
  const s = useStyles();
  return <div className={s.split} data-layout="split">{side}{children && <div className={s.detail}>{children}</div>}</div>;
}
/** The second column. `width` is for one that a person makes wider; without it the width is the common one. */
export function Sidebar({ title, label, actions, tools, foot, width, listProps, children }: {
  title: string; label: string; actions?: ReactNode; tools?: ReactNode; foot?: ReactNode; width?: string; listProps?: object; children?: ReactNode;
}) {
  const s = useStyles();
  return (
    <nav className={mergeClasses(s.sidebar, !width && s.own)} style={width ? { width, flex: 1 } : undefined} aria-label={label}>
      <div className={s.sideHead}><div className={s.line}><h2 className={mergeClasses(s.title, s.grow)} style={{ flex: '1 1 0' }}>{title}</h2>{actions}</div>{tools}</div>
      {children && <div className={s.sideList} {...listProps}>{children}</div>}
      {foot && <div className={s.sideFoot}>{foot}</div>}
    </nav>
  );
}
export function SideItem({ icon: Shown, text, more, on, onClick, ...rest }: { icon?: ComponentType; text: string; more?: ReactNode; on?: boolean; onClick: () => void; title?: string; onFocus?: () => void }) {
  const s = useStyles();
  return <button type="button" {...rest} className={mergeClasses(s.item, on && s.itemOn)} aria-current={on ? 'true' : undefined} onClick={onClick}>{Shown && <Shown />}<span className={s.itemText}><span>{text}</span>{more}</span></button>;
}

/** What belongs together, with its own heading. */
export function Section({ title, icon: Shown, text, actions, children }: { title: string; icon?: ComponentType; text?: ReactNode; actions?: ReactNode; children?: ReactNode }) {
  const s = useStyles();
  return (
    <Card className={s.section} aria-label={title}>
      <div className={mergeClasses(s.sectionHead, !!text && s.sectionTop)}>{Shown && <span className={s.sectionIcon} aria-hidden><Shown /></span>}<div className={s.grow} style={{ flex: '1 1 0' }}><h2 className={s.h2}>{title}</h2>{text && <Soft>{text}</Soft>}</div>{actions}</div>
      {children}
    </Card>
  );
}
/** A heading between groups of cards. */
export function Heading({ children }: { children: ReactNode }) { return <h2 className={useStyles().h2}>{children}</h2>; }
/** Cards of one size, or sections side by side, as many as fit. */
export function Columns({ of = 'sections', children, ...rest }: { of?: 'cards' | 'sections'; children: ReactNode } & HTMLAttributes<HTMLDivElement>) {
  const s = useStyles();
  return <div {...rest} className={of === 'cards' ? s.cards : s.sections} style={of === 'cards' ? undefined : { columns: `560px ${Math.min(3, Math.max(1, Children.toArray(children).length))}` }}>{children}</div>;
}
/** A column that sorts says so, in the way that Fluent UI shows it. */
export type Head = string | { label: string; sorted?: 'ascending' | 'descending'; onSort: () => void };
/** Every table of a page. Texts go on in the next line when there is little room. wide is for many columns: they keep their width, and the table scrolls in itself. */
export function Grid({ label, head, wide, children }: { label: string; head: Head[]; wide?: boolean; children: ReactNode }) {
  const s = useStyles();
  return (
    <div className={s.scroll} tabIndex={0} role="region" aria-label={label}>
      <Table size={wide ? 'small' : 'medium'} aria-label={label} className={mergeClasses(s.table, wide && s.wide)}>
        <TableHeader><TableRow>{head.map((h, n) => (typeof h === 'string' ? <TableHeaderCell key={n}>{h}</TableHeaderCell>
          : <TableHeaderCell key={n} sortable sortDirection={h.sorted} onClick={h.onSort}>{h.label}</TableHeaderCell>))}</TableRow></TableHeader>
        <TableBody>{children}</TableBody>
      </Table>
    </div>
  );
}
/** The search field of a page. With `main` it is the one that the command “Find on this page” goes to, and it shows the keys. */
export function Find({ value, onFind, label, className, main, ...more }: { value: string; onFind: (text: string) => void; label: string; main?: boolean } & Omit<InputProps, 'value' | 'onChange'>) {
  const s = useStyles();
  const field = useRef<HTMLInputElement>(null);
  const { me } = useStudio();
  useCommand('find', main ? () => field.current?.focus() : null);
  const command = COMMANDS.find((c) => c.id === 'find');
  const keys = main && command ? shown(shortcutOf(command, me.shortcuts)) : '';
  return <Input {...more} ref={field} type="search" className={mergeClasses(s.find, className)} value={value} onChange={(_, d) => onFind(d.value)} contentBefore={<SearchRegular />} contentAfter={keys && !value ? <span className={s.keys} aria-hidden>{keys}</span> : undefined} placeholder={more.placeholder ?? label} aria-label={label} />;
}
