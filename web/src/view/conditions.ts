/** A condition as rules that a person can choose, and as the formula that is kept. */
export interface Rule { field: string; how: string; to: string }

/** The rules of a condition, or null when it is a formula that only fits into a text field. */
export function rulesOf(text: string): Rule[] | null {
  if (!text.trim()) return [];
  const one = /([a-z][a-z0-9_]*) ([=!<>]=|[<>]) ("(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?|[A-Za-z][A-Za-z0-9_]*)(?: and |$)/y;
  const found: Rule[] = [];
  while (one.lastIndex < text.length) {
    const m = one.exec(text);
    if (!m) return null;
    found.push({ field: m[1] ?? '', how: m[2] ?? '', to: m[3] ?? '' });
  }
  return text.endsWith(' and ') ? null : found;
}
export const conditionOf = (rules: Rule[]) => rules.filter((r) => r.field && r.to !== '').map((r) => `${r.field} ${r.how} ${r.to}`).join(' and ');
