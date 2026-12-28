/** Markdown and code. Without raw HTML and without loading pictures from elsewhere. */
import { Button, makeStyles, tokens, Tooltip } from '@fluentui/react-components';
import { CopyRegular } from '@fluentui/react-icons';
import { Component, type ComponentProps, createRef, memo, type ReactNode, useRef } from 'react';
import Markdown from 'react-markdown';
import powershell from 'highlight.js/lib/languages/powershell';
import { common } from 'lowlight';
import rehypeHighlight from 'rehype-highlight';
import remarkGfm from 'remark-gfm';
import { useStudio } from '../studio';
import { blocks } from './blocks';

const LANGUAGES = { ...common, powershell };
const useStyles = makeStyles({
  block: { position: 'relative', margin: '0 0 8px', '& pre': { margin: 0, overflowX: 'auto', padding: '10px 44px 10px 12px', backgroundColor: tokens.colorNeutralBackground3, borderRadius: tokens.borderRadiusMedium } },
  copy: { position: 'absolute', top: '4px', right: '4px' },
});
export function useCopy(): (text: string) => void {
  const { tell } = useStudio();
  return (text) => void navigator.clipboard.writeText(text).then(() => tell('Copied.', 'success'), () => tell('The browser did not allow copying.', 'error'));
}
function Block({ children, ...more }: ComponentProps<'pre'> & { node?: unknown }) {
  const s = useStyles();
  const copy = useCopy();
  const box = useRef<HTMLPreElement>(null);
  delete more.node;
  return (
    <div className={s.block}><pre {...more} ref={box} tabIndex={0}>{children}</pre>
      <Tooltip content="Copy code" relationship="label"><Button className={s.copy} size="small" appearance="subtle" icon={<CopyRegular />} onClick={() => copy(box.current?.textContent ?? '')} /></Tooltip>
    </div>
  );
}
const PARTS: ComponentProps<typeof Markdown>['components'] = {
  img: ({ alt }) => <em>{alt}</em>, a: ({ href, children }) => <a href={href} target="_blank" rel="noreferrer noopener">{children}</a>, pre: Block,
};
const Part = memo(function Part({ text }: { text: string }) {
  return <Markdown remarkPlugins={[remarkGfm]} rehypePlugins={[[rehypeHighlight, { detect: false, languages: LANGUAGES }]]} skipHtml components={PARTS}>{text}</Markdown>;
});
/** Keeps what a person has marked while the text around it goes on. Changing a text makes the browser forget it otherwise. */
class Steady extends Component<{ children: ReactNode; className?: string }> {
  private readonly box = createRef<HTMLDivElement>();
  private place(node: Node | null, offset: number): number {
    const range = document.createRange();
    if (!node || !this.box.current) return -1;
    range.setStart(this.box.current, 0);
    range.setEnd(node, offset);
    return range.toString().length;
  }
  private find(at: number, start: boolean): [Node, number] | null {
    if (!this.box.current) return null;
    const walk = document.createTreeWalker(this.box.current, NodeFilter.SHOW_TEXT);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) { const size = n.nodeValue?.length ?? 0; if (start ? at < size : at <= size) return [n, at]; at -= size; }
    return null;
  }
  override getSnapshotBeforeUpdate(): [number, number] | null {
    const marked = getSelection();
    const box = this.box.current;
    if (!marked || marked.isCollapsed || !box?.contains(marked.anchorNode) || !box.contains(marked.focusNode)) return null;
    return [this.place(marked.anchorNode, marked.anchorOffset), this.place(marked.focusNode, marked.focusOffset)];
  }
  override componentDidUpdate(_: unknown, __: unknown, was: [number, number] | null) {
    if (!was) return;
    // Between two paragraphs the beginning belongs to the later one, the end to the earlier one.
    const [from, to] = [this.find(was[0], was[0] < was[1]), this.find(was[1], was[1] < was[0])];
    if (from && to) getSelection()?.setBaseAndExtent(...from, ...to);
  }
  override render() { return <div ref={this.box} className={this.props.className}>{this.props.children}</div>; }
}
/** open: more of it is still being written. */
export function Safe({ text, open = false }: { text: string; open?: boolean }) {
  return <Steady className={open ? 'writing' : undefined}>{blocks(text).map((b, n) => <Part key={n} text={b} />)}</Steady>;
}
/** A script or a definition, only to read. */
export function Code({ text, language }: { text: string; language: string }) {
  const fence = '`'.repeat(Math.max(3, ...(text.match(/`+/g) ?? []).map((m) => m.length + 1)));
  return <Safe text={`${fence}${language}\n${text}\n${fence}`} />;
}
