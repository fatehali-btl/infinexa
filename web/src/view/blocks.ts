/** Cuts Markdown into parts that can be drawn one by one. Only the last part of an answer still changes, so a long one stays as fast as a short one. */
const LIST = /^\s*(?:[-*+]|\d+[.)])\s/;
export function blocks(text: string): string[] {
  // A link that is explained elsewhere needs the whole text.
  if (/^\s{0,3}\[[^\]]+\]:\s/m.test(text)) return [text];
  const found: string[] = [];
  let part: string[] = [];
  let fence = '';
  let list = false;
  const lines = text.split('\n');
  lines.forEach((line, n) => {
    const mark = /^\s{0,3}(`{3,}|~{3,})/.exec(line)?.[1];
    if (fence) { if (mark && mark[0] === fence[0] && mark.length >= fence.length && /^\s*[`~]+\s*$/.test(line)) fence = ''; }
    else if (mark) fence = mark;
    if (!fence && !line.trim() && part.some((l) => l.trim())) {
      const next = lines.slice(n + 1).find((l) => l.trim());
      // A list goes on after an empty line. So does what is indented under it.
      if (next !== undefined && !(list && (LIST.test(next) || /^\s{2,}/.test(next)))) { found.push(part.join('\n')); part = []; list = false; return; }
    }
    if (!fence && LIST.test(line)) list = true;
    part.push(line);
  });
  if (part.some((l) => l.trim())) found.push(part.join('\n'));
  return found;
}
