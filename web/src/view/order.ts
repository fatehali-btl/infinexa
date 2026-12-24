import type { AppStep } from '../types';

/** All steps that have certainly ended before this one. Only their results can be used. */
export function before(steps: AppStep[], id: string): AppStep[] {
  const found = new Set<string>();
  const look = (at: string) => { for (const p of steps.find((x) => x.id === at)?.after ?? []) if (!found.has(p)) { found.add(p); look(p); } };
  look(id);
  return steps.filter((x) => found.has(x.id));
}
