export type Kind =
  | 'text' | 'long_text' | 'code' | 'folder' | 'app' | 'program' | 'files' | 'pattern' | 'branch' | 'number' | 'flag' | 'choice' | 'url' | 'table' | 'schedule' | 'automation' | 'record';
export type Json = string | number | boolean | null | Json[] | { [key: string]: Json };
export type Values = Record<string, Json>;

export interface Column {
  name: string; label: string; kind: Kind; help: string; default: Json; required: boolean; options: string[]; low: number; high: number; advanced: boolean;
}
export interface ShowIf { input: string; equals: Json }
export interface Input extends Column { columns: Column[]; show_if?: ShowIf | null }
export interface Schedule { on: boolean; cron: string; zone: string; missed: string }

interface BlockBase { title: string; show_if: { input: string; equals: Json } | null }
export type Block = BlockBase &
  (
    | { component: 'form'; inputs: string[] }
    | { component: 'text'; text: string }
    | { component: 'results'; order: 'steps' | 'failed_first'; filter: boolean; values: string[] }
    | { component: 'summary' }
    | { component: 'chart'; value: string; kind: 'line' | 'bar' }
    | { component: 'files' }
    | { component: 'history'; only: 'all' | 'problems' }
  );
export interface AppStep {
  id: string; capability: string; version: number; title: string; params: Record<string, Json>; each: string; after: string[]; when: string;
  files_from: string; timeout: number; retries: number;
  /** The step before, or the trigger, whose found rows or files this one runs for, and for how many at most. */
  over: string; most: number;
}
/** What an app keeps that can start another one, with the values that a step can use of it. */
export interface RecordStart { app: string; name: string; entity: string; label: string; states: Named[]; balances: Named[];
  fields: (Named & { kind: string; options: string[] })[];
  /** What a step can use: always, when there is a value before, and when a balance is low. */
  values: { now: Named[]; compared: Named[]; low: Named[] } }
export interface Named { name: string; label: string }
export interface RecordChoice { app: string; entity: string; event?: string; state?: string; field?: string; condition?: string }
export interface AppStart { kind: string; schedule: string; folder: string; branch?: string; follows?: string; record?: string; pattern: string; event?: string; result?: string }
export interface Definition {
  format: string; name: string; description: string; icon: string; inputs: Input[]; trigger: AppStart;
  steps: AppStep[]; on_failure: string; parallel: number; view: { title: string; blocks: Block[] }[]; extensions: Record<string, string>;
  data?: DataModel | null;
}

/** The records of an app, as its definition describes them. */
export interface DataField {
  name: string; label: string; kind: 'text' | 'long_text' | 'number' | 'date' | 'flag' | 'choice' | 'link' | 'person'; help?: string; required?: boolean;
  default?: Json; options?: string[]; to?: string; formula?: string; calculated?: boolean;
}
export interface DataMove { name: string; label: string; start: string[]; end: string; roles?: string[] }
export interface DataEntity {
  name: string; label: string; plural: string; title: string; fields: DataField[]; flow?: { states: { name: string; label: string }[]; moves: DataMove[] } | null;
}
export interface DataModel {
  entities: (DataEntity & { access?: { role: string; may?: string[]; own?: boolean }[]; rules?: { message: string }[] })[];
  roles?: { name: string; label: string }[]; tallies?: { name: string; label: string }[]; reports?: { name: string; label: string }[];
}
export interface DataInfo {
  entities: (DataEntity & { can: { view: boolean; create: boolean; edit: boolean; delete: boolean }; count: number })[];
  roles: { name: string; label: string }[]; mine: string[]; manages: boolean; figures: { label: string; value: number }[];
  tallies: { name: string; label: string }[]; reports: { name: string; label: string }[]; people: { id: string; name: string }[];
}
export interface DataRow {
  id: string; revision: number; status: string; state: string; values: Values; texts: Record<string, string>;
  moves: { name: string; label: string }[]; edit: boolean; delete: boolean;
  /** How many files are attached. */
  files: number;
}
export interface DataRows { rows: DataRow[]; total: number; options: Record<string, { id: string; title: string }[]> }
export interface Gap { input: string; label: string; row: number | null; column: string }

export type Group = 'good' | 'bad' | 'busy' | 'waiting' | 'warning' | 'neutral';
export interface RunCard {
  id: string; workflow: string; name: string; state: string; group: Group; reason: string; started: number; finished: number | null; seconds: number;
  seen: boolean; app?: string;
}
export interface RunStep {
  id: string; title: string; capability: string; state: string; group: Group; detail: string; files: string[]; data: Record<string, Json>;
  started: number | null; finished: number | null;
  /** The run of another app that this step began. */
  other?: { run: string; name: string; state: string } | null;
  /** One result for each row or file that it ran for. */
  rows?: RunRow[];
}
export interface RunRow { n: number; title: string; state: string; group: Group; detail: string; data: Record<string, Json>; started: number | null; finished: number | null }
export interface Run extends RunCard { app: string; explanation: string; retry: boolean; correct?: boolean; changed: boolean; repeats: string[]; steps: RunStep[] }
export type Fate = 'keep' | 'rest' | 'run' | 'again' | 'new' | 'stop';
export interface GoingOn {
  run: string; app: string; name: string; changed: boolean; approved: boolean; possible: boolean; useful: boolean; token: string; reasons: string[]; notes: string[]; repeats: string[];
  steps: { id: string; title: string; fate: Fate; why: string; kept: number }[];
}

export interface FlowStep { id: string; capability: string; title: string; params: Record<string, Json>; after: string[]; when: string; files_from: string }
export interface Flow { name: string; owner: string; trigger: Record<string, Json>; steps: FlowStep[]; version?: number; active?: boolean; approved?: boolean }
export interface Review {
  version: number; when: string; risks: string[]; lines: { title: string; settings: string; access: string; inside: boolean }[]; problems: { text: string }[];
}
export interface AppCard {
  id: string; name: string; description: string; icon: string; version: number; pinned: boolean; archived: boolean; updated: number; state: string;
  text: string; last: RunCard | null; category: string; trigger: string; workflow_id: string; project: string;
}
export interface AppDetail extends AppCard { definition: Definition; values: Values; workflow: Flow | null; review: Review | null; gaps: Gap[]; preferences: Record<string, Json> }
export interface DraftSteps { workflow: Flow | null; gaps: Gap[]; problems: string[]; lines: { id: string; title: string; settings: string }[]; when?: string }

export interface PreferenceSpec {
  key: string; group: string; section: string; label: string; help: string; kind: 'choice' | 'flag' | 'number' | 'list' | 'time'; options: [string, string][]; low: number; high: number;
  scopes: string[]; words: string; default: Json; needs: [string, Json] | null; restart: string; may: boolean;
}
export interface Me {
  user: string; name: string; role: string; may: string[]; workspace: string; workspaces: { id: string; name: string; role: string }[]; version: string;
  preferences: Record<string, { value: Json; from: string; workspace: Json }>; shortcuts: Record<string, string>; local: boolean; schema: PreferenceSpec[];
}
export interface Notice { id: number; at: number; text: string; run: string; app: string; name: string }
export interface State { agent: { ready: boolean; starting?: boolean; paused: boolean; running: number }; approvals: number; problems: number; notices: Notice[] }

export interface Surface {
  version: string;
  createSurface: { surfaceId: string; catalogId: string; components: ({ id: string; component: string } & Record<string, Json>)[]; dataModel: Record<string, Json> };
}
export interface Message {
  id: number; role: string; text: string; at: number;
  extra: {
    by?: string; app?: Definition; changes?: string[]; questions?: Surface | null; extensions?: string[]; unclear?: string[]; stopped?: boolean;
    broken?: 'stopped' | 'broken' | 'ended'; why?: string; activity?: { text: string; seconds: number }[]; whole?: boolean; next?: string[];
    files?: { name: string; text: string; size?: number }[]; used?: Record<string, number>; known?: { source: string; name: string }[]; existing?: { id: string; name: string; text: string }[]; pinned?: boolean;
  };
}
export interface Chat {
  id: string; title: string; messages: Message[]; draft: { definition: Definition; values: Values; saved: string; pending: boolean; missing: number } | null; busy: boolean; text: string; problem: string; number: number;
  project: string; unanswered: boolean;
}
export interface ChatCard { id: string; title: string; updated: number; pinned: boolean; archived: boolean; project: string }
export interface Memory { id: number; name: string; value: string; created: number; enabled: boolean; until: number | null }
export interface ProjectCard { id: string; name: string; description: string; icon: string; private: boolean; archived: boolean; updated: number; apps: number; may: string[]; leads: boolean }
export interface ProjectItem { id: number; kind: string; name: string; value: string; more: Record<string, string> }
export interface Project extends ProjectCard { instructions: string; personal: boolean; items: ProjectItem[]; members: { id: string; name: string; role: string }[]; created: number; missing: Record<string, string>; preferences: Record<string, Json> }
export interface ProjectPlan { apps: AppCard[]; starts: { at: number; app: string; name: string }[]; days: number; paused: boolean }
export interface Capability {
  id: string; title: string; icon: string; category: string; summary: string; access: string; risk: string; needs_files: boolean; gives_files: boolean; gives_rows: boolean; runs_on: string; extension: string;
  params: { name: string; label: string; kind: Kind; options: string[]; required: boolean }[]; outputs: { name: string; label: string; kind: Kind }[];
}
export interface Idea { key: string; app: string; name: string; title: string; why: string; ask: string }
export interface Decision { run: string; step: string; text: string; asked: number; app: string; name: string }
