import { fetchWithAuth } from './apiClient';
import type { GamePreview } from './gamePackage';
import { parseReview, type StoryReview } from './storyReview';

export interface ReviewRoute {
  id: string;
  choices: string[];
  initial?: { key: string; value: number }[];
  events?: string[];
  ending?: string;
  stop_scene?: string;
  stop?: 'played' | 'blocked' | 'missing' | 'event';
}

const labelGroups = ['counters', 'events', 'actions', 'marks'] as const;
export type ReviewLabels = Partial<Record<typeof labelGroups[number], Record<string, string>>>;

function readLabels(raw: unknown): ReviewLabels {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) throw new Error('invalid_labels');
  const labels: ReviewLabels = {};
  for (const group of labelGroups) {
    if (!Object.hasOwn(raw, group)) continue;
    const table = (raw as Record<string, unknown>)[group];
    if (!table || typeof table !== 'object' || Array.isArray(table)) throw new Error('invalid_labels');
    const pairs = Object.entries(table);
    if (pairs.length > 1024 || pairs.some(pair => pair.some(value =>
      typeof value !== 'string' || !value || value.trim() !== value || Array.from(value).length > 128))) {
      throw new Error('invalid_labels');
    }
    labels[group] = Object.fromEntries(pairs);
  }
  return labels;
}

export function reviewName(labels: ReviewLabels | undefined, group: keyof ReviewLabels, key: string) {
  const table = labels?.[group];
  return table && Object.hasOwn(table, key) ? table[key] : key;
}

export type ReaderFocus = {
  route:string; scene:string; step:number; line:number; choices:number; events:number;
};

function readerFocus(value:unknown,routes:ReviewRoute[]):ReaderFocus|undefined {
  if (!value || typeof value!=='object' || !('focus' in value)) return;
  const point=value.focus as ReaderFocus;
  const route=routes.find(item=>item.id===point?.route);
  if (!route || typeof point.scene!=='string' || !point.scene || point.scene.length>512 ||
      !Number.isSafeInteger(point.line) || point.line<1 ||
      !Number.isInteger(point.step) || point.step<0 || point.step>=4096 ||
      !Number.isInteger(point.choices) || point.choices<0 || point.choices>route.choices.length ||
      !Number.isInteger(point.events) || point.events<0 || point.events>(route.events?.length ?? 0))
    throw new Error('invalid_reader_focus');
  const {scene,step,line,choices,events}=point;
  return {route:route.id,scene,step,line,choices,events};
}

export interface ReviewDraft {
  readerFocus?:ReaderFocus;
  yarn?: import('./yarnBridge').YarnBridge;
  retestOnly?: boolean;
  unit?: string;
  title?: string;
  source: string;
  intent: string;
  routes: ReviewRoute[];
  labels?: ReviewLabels;
  review?: StoryReview;
}

export interface TrialPath {
  initial: Record<string, number>;
  choices: (number | string)[];
  events: string[];
}

export interface TrialLine {
  scene: string;
  speaker: string;
  text: string;
  choices: { label: string; to: number }[];
  actions: { name: string; args: string[] }[];
}

export interface GameTrial {
  edited_source?: string;
  renamed?: number[][];
  receipt: GamePreview['receipt'];
  package: {
    lines: TrialLine[];
    source_map: { locations: { line: number; choices?: number[] }[] };
    rules?: { entry: number; tests: { key: string; op: string; value: number }[] }[];
  };
  visits: { at: number; choices: number; events: number; counters?: Record<string, number>; mark?: string }[];
  status: 'choice' | 'end' | 'event' | 'played' | 'blocked' | 'missing' | 'unsupported' | 'limit';
  key: string;
  pending: number | null;
  suggested_initial?: number;
  counters: Record<string, number>;
}

function strings(value: unknown, limit: number) {
  return Array.isArray(value) && value.length <= limit && value.every(item => typeof item === 'string');
}

// 附带的小说、任务指令和路径不进入试演请求。原路线保留给作者重新交接和比对回执。
export function reviewDraft(value: unknown): ReviewDraft {
  if (typeof value === 'string') {
    if (!value.trim() || Array.from(value).length > 65536) throw new Error('invalid_source');
    return { source: value, intent: '', routes: [] };
  }
  if (!value || typeof value !== 'object' || !('format' in value) || value.format !== 'sparkarc.handoff.v1' ||
      !('files' in value) || !value.files || typeof value.files !== 'object' ||
      !('story.arc' in value.files) || typeof value.files['story.arc'] !== 'string' ||
      !('routes.json' in value.files)) throw new Error('invalid_handoff');
  const { source } = reviewDraft(value.files['story.arc']);
  const routes = value.files['routes.json'];
  const intent = 'intent' in value ? value.intent : '';
  if (typeof intent !== 'string' || intent.length > 2048 || !Array.isArray(routes) || !routes.length ||
      routes.length > 128 || new Set(routes.map(r => r?.id)).size !== routes.length) throw new Error('invalid_routes');
  for (const route of routes) {
    if (typeof route?.id !== 'string' || !route.id || !strings(route.choices, 4096) ||
        (route.events !== undefined && !strings(route.events, 128)) ||
        (route.ending !== undefined && typeof route.ending !== 'string') ||
        (route.stop_scene !== undefined && typeof route.stop_scene !== 'string') ||
        (route.stop != null && !['played', 'blocked', 'missing', 'event'].includes(route.stop))) throw new Error('invalid_route');
    const values = route.initial ?? [];
    const seen = new Set<string>();
    if (!Array.isArray(values) || values.length > 32) throw new Error('invalid_initial');
    for (const pair of values) {
      if (typeof pair?.key !== 'string' || !pair.key || seen.has(pair.key) ||
        !Number.isInteger(pair.value) || pair.value < -2147483648 || pair.value > 2147483647) throw new Error('invalid_counter');
      seen.add(pair.key);
    }
  }
  const unit = 'unit' in value ? value.unit : undefined;
  const title = 'title' in value ? value.title : undefined;
  if (unit !== undefined && (typeof unit !== 'string' || !/^[a-z0-9][a-z0-9_-]{0,47}$/.test(unit))) throw new Error('invalid_unit');
  if (title !== undefined && (typeof title !== 'string' || !title.trim() || Array.from(title).length > 128)) throw new Error('invalid_title');
  // 导回试读单时保留范围限制，不把外部读者原话带进下一次交付。
  return { source, intent, routes, unit, title, ...('reader_review' in value ? {retestOnly:true,readerFocus:readerFocus(value.reader_review,routes)} : {}), labels: 'review_labels' in value ? readLabels(value.review_labels) : undefined,
    review: 'review' in value ? parseReview(value.review, routes) : undefined };
}

export function counterChanges(before: Record<string, number>, after: Record<string, number>) {
  const changes: { key: string; from: number | undefined; to: number | undefined }[] = [];
  for (const key of new Set([...Object.keys(before), ...Object.keys(after)])) {
    const from = Object.hasOwn(before, key) ? before[key] : undefined;
    const to = Object.hasOwn(after, key) ? after[key] : undefined;
    if (from !== to) changes.push({ key, from, to });
  }
  return changes;
}

/** 第 i 句的结算要在离开后才可见。末句之后即使停在门槛上也有最终快照。 */
export function trialMoments(trial: Pick<GameTrial, 'visits' | 'counters'>) {
  let current: Record<string, number> = {};
  return [...trial.visits.map(v => v.counters), trial.counters].map((snapshot, i) => {
    const before = current;
    if (snapshot) current = snapshot;
    const changes = i && snapshot ? counterChanges(before, current) : [];
    return { counters: current, changes, mark: trial.visits[i - 1]?.mark };
  });
}

export function trialPath(route?: ReviewRoute): TrialPath {
  return {
    initial: Object.fromEntries((route?.initial ?? []).map(item => [item.key, item.value])),
    choices: route?.choices ?? [], events: route?.events ?? [],
  };
}

// 回到已走过的岔口时，后续预演的选择和信号不得提前生效。
export function trialPrefix(path:TrialPath, visit?:GameTrial['visits'][number]):TrialPath {
  return {
    initial:path.initial,
    choices:path.choices.slice(0,visit?.choices),
    events:path.events.slice(0,visit?.events),
  };
}

export function trialChoice(trial:GameTrial,path:TrialPath,index:number) {
  const visit=trial.visits[index];
  const consumed=trial.visits[index+1]?.choices ?? path.choices.length;
  if (consumed===visit.choices) return null;
  const {choices}=trial.package.lines[visit.at];
  const choice=path.choices[visit.choices];
  const at=typeof choice==='number' ? choice : choices.findIndex(item=>item.label===choice);
  if (consumed!==visit.choices+1 || !choices[at]) return undefined;
  return {at,label:choices[at].label};
}

interface DialogueEdit { at: number; original: string; text: string }
export type TrialEdit = DialogueEdit | (DialogueEdit & { option: number; routes: TrialPath[] });

export async function playTrial(source: string, path: TrialPath, signal: AbortSignal, edit?: TrialEdit): Promise<GameTrial> {
  const res = await fetchWithAuth('/api/manuscript/game-trial', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ source, ...path, edit }), signal,
  });
  if (!res.ok) throw new Error(String(res.status));
  return res.json();
}

export async function findArrivals(source:string, routes:ReviewRoute[], at:number, scene:string, signal:AbortSignal) {
  const points:ReaderFocus[] = [];
  let invalid = 0;
  // 每批沿用试算的路线数上限。切换句子时停止后续请求。
  for (let offset=0; offset<routes.length; offset+=12) {
    signal.throwIfAborted();
    const batch = routes.slice(offset,offset+12);
    const res = await fetchWithAuth('/api/manuscript/game-trial/arrivals',{
      method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({ source, at, paths:batch.map(trialPath) }), signal,
    });
    if (!res.ok) throw new Error(String(res.status));
    const data:{ arrivals:(Omit<ReaderFocus,'route'|'scene'> & {route:number})[]; invalid:number[] } = await res.json();
    invalid += data.invalid.length;
    for (const point of data.arrivals) points.push({...point, scene, route:batch[point.route].id});
  }
  return { points, invalid };
}

type TrialOutcome = Pick<GameTrial,'status'|'key'|'counters'> & {
  pending_scene:string|null; text:string|null; actions:number;
};

export async function playCases(source:string, paths:TrialPath[], signal:AbortSignal):Promise<TrialOutcome[]> {
  const response = await fetchWithAuth('/api/manuscript/game-trial/cases',{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({source,paths}),signal,
  });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}
