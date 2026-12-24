/** Markdown and code. Without raw HTML and without loading pictures from elsewhere. */
import { Button, makeStyles, tokens, Tooltip } from '@fluentui/react-components';
import { CopyRegular } from '@fluentui/react-icons';
import { type ComponentProps, useRef } from 'react';
import Markdown from 'react-markdown';
import powershell from 'highlight.js/lib/languages/powershell';
import { common } from 'lowlight';
import rehypeHighlight from 'rehype-highlight';
import remarkGfm from 'remark-gfm';
import { useStudio } from '../studio';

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
export function Safe({ text }: { text: string }) {
  return <Markdown remarkPlugins={[remarkGfm]} rehypePlugins={[[rehypeHighlight, { detect: false, languages: LANGUAGES }]]} skipHtml components={PARTS}>{text}</Markdown>;
}
/** A script or a definition, only to read. */
export function Code({ text, language }: { text: string; language: string }) {
  const fence = '`'.repeat(Math.max(3, ...(text.match(/`+/g) ?? []).map((m) => m.length + 1)));
  return <Safe text={`${fence}${language}\n${text}\n${fence}`} />;
}
