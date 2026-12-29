import { fetchWithAuth } from './apiClient';
import { buildCreativeCacheKey, loadCreativeCache } from '@/utils/creativeLocalCache';
import type { ReplayCursor, ReplayRecord, ReplayStep } from './arcReplay';

export const kinds = ['requires', 'learns', 'denied', 'unknown', 'exception'] as const;
export const perspectives = ['belief', 'canon', 'player', 'narrator', 'hypothesis'] as const;
export type Perspective = typeof perspectives[number];

export type KnowledgeNote = {
  perspective?: Perspective;
  address: number[];
  character: string;
  fact: string;
  kind: typeof kinds[number];
  basis: string;
  prefix?: ReplayStep[];
};

export function noteCache(identity: string, revision: string) {
  return buildCreativeCacheKey('route-notes', encodeURIComponent(identity), revision);
}

export function readNotes(identity: string, revision: string): KnowledgeNote[] {
  const saved = loadCreativeCache<KnowledgeNote[]>(noteCache(identity, revision));
  return Array.isArray(saved) ? saved.filter(note =>
    note && kinds.includes(note.kind) && perspectives.includes(note.perspective ?? 'belief') &&
    Array.isArray(note.address) && typeof note.character === 'string' &&
    typeof note.fact === 'string' && typeof note.basis === 'string') : [];
}

export type Evidence = {
  perspective?: Perspective;
  first_step?: number | null;
  character: string;
  fact: string;
  result: 'valid' | 'conflict' | 'unknown' | 'exception';
  evidence_step: number | null;
  basis: string;
  exception: string;
};

type Trail = {
  known: boolean | null;
  first_step: number | null;
  evidence_step: number | null;
  basis: string;
  uses: number;
  conflicts: number;
  unknowns: number;
};

export type Impact = {
  character: string;
  fact: string;
  perspective: Perspective;
  group: 'conflict' | 'review' | 'unknown' | 'unchanged';
  baseline: Trail | null;
  current: Trail | null;
  baseline_step: number | null;
  current_step: number | null;
  shared: boolean;
  affected_steps: number[];
  affected_count: number;
  removed_uses: number;
};

export type RouteSample = ReplayRecord & { notes: KnowledgeNote[] };
export type WritingScope = 'current' | 'common';
export type WritingFact = {
  perspective: Perspective;
  character: string;
  fact: string;
  source_step: number | null;
  basis: string;
  known: boolean | null;
};
export type WritingFacts = {
  scope: WritingScope;
  revision: string;
  through_step: number;
  shared: WritingFact[];
  current: WritingFact[];
  uncertain: WritingFact[];
  needs_route: boolean;
};

type Variables = Record<string, string | number | boolean | null>;
export type SandboxFrame = {
  before: Variables;
  after: Variables;
  status: 'ready' | 'missing' | 'blocked' | 'event' | 'unsupported' | 'played';
  field?: string;
  marked?: string;
  key: string;
  consumed: number;
};

export function sandboxInputs(values: string, events: string, played: string) {
  const lines = (value: string) => value.split('\n').map(item => item.trim()).filter(Boolean);
  return {
    variables: JSON.parse(values.trim() || '{}') as unknown,
    events: lines(events),
    ...(played.trim() && { played: lines(played) }),
  };
}

export type RouteCheck = {
  kind: 'contains' | 'excludes' | 'requires_item' | 'ending' | 'speaker' | 'present' | 'events' | 'variable' | 'delta';
  key: string;
  value?: string | number | boolean | null;
};
export type RouteVerdict = { passed: boolean; step: number | null; actual: RouteCheck['value'] };
export const optionTraits=['risk','cost','side'] as const;
export type ChoiceSignal = { address:number[];option:number;traits:(typeof optionTraits[number])[] };
export type Exploration = { mode: 'sample' | 'search' | 'unseen' | 'players'; seed: number; signals?:ChoiceSignal[] };
export type PlayerDecision = {step:number;point:number;option:number;tied:boolean};
export type RouteWitness = {
  check:number; trial:number; step:number; scene:string; excerpt:string; quantity:number|null;
};
export type Survey = {
  evidence?: { complete:boolean; witnesses:RouteWitness[] };
  config: Exploration & { rules: string };
  junctions?: {address:number[];prompt:string;options:string[]}[];
  trials: { profile?:'careful'|'curious'|'direct'|'frugal';decisions?:PlayerDecision[];last_text?:string; steps: (number | null)[]; reason: string; detail: string; scene: string; focus: number; failed: number[] }[];
  coverage: Record<'scenes' | 'options' | 'endings' | 'checks', [number, number]>;
  limited: boolean;
  unvisited: string[];
};
export type RouteOutcome = {
  step:number; kind:'event'|'action'|'variable'|'marked'|'pause'; key:string;
  before:string|null; after:string|null; arguments_digest:string|null;
};
export type KnowledgePage = {
  outcomes?: {entries:RouteOutcome[];limited:boolean} | null;
  trial?: {key:string;count:number|null;insert_at:number|null} | null;
  survey?: Survey | null;
  verdicts?: RouteVerdict[] | null;
  writing?: WritingFacts | null;
  impacts?: Impact[] | null;
  revision: string;
  state: 'line' | 'end' | 'invalid' | 'stale';
  conflicts: number;
  unknowns: number;
  next_offset: number | null;
  paused_at?: number | null;
  pause?: SandboxFrame | null;
  stops: { sandbox?: SandboxFrame | null; step: number; address: number[]; observations: Evidence[] }[];
};

export function addressOf(cursor: ReplayCursor) {
  return [cursor.scene, ...cursor.frames.flatMap(frame =>
    frame.via === undefined ? [frame.index] : [frame.via, frame.index])];
}

export function noteKey(note: KnowledgeNote) {
  const scope = ['requires', 'exception'].includes(note.kind) ? note.kind : 'change';
  return JSON.stringify([note.address, note.perspective ?? 'belief', note.character, note.fact, scope, note.prefix ?? null]);
}

export async function requestReplay(project: string, path: string,
  recording: ReplayRecord & { track_outcomes?:boolean; explore?: Exploration; checks?: RouteCheck[]; notes?: KnowledgeNote[]; baseline?: RouteSample; writing_scope?: WritingScope;
    sandbox?: { variables: unknown; events: string[]; played?: string[] } },
  offset: number, limit: number, signal: AbortSignal): Promise<KnowledgePage> {
  const file = path.split('/').map(encodeURIComponent).join('/');
  const url = `/api/story-replay/${encodeURIComponent(project)}/${file}?offset=${offset}&limit=${limit}`;
  const response = await fetchWithAuth(url, {
    method: 'POST', signal, headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(recording),
  });
  if (!response.ok) throw new Error('无法检查路线');
  return await response.json() as KnowledgePage;
}


// 数量控件与高级输入共用同一份开局。遇到嵌套对象或越界整数，保留原文交给作者处理。
export function openingBag(raw:string) {
  try {
    const {variables}=sandboxInputs(raw,'','');
    if (!variables || typeof variables!=='object' || Array.isArray(variables) ||
        Object.keys(variables).length>32) return null;
    for (const [key,value] of Object.entries(variables)) {
      if (!key || key.trim()!==key || [...key].length>128 || /[\n\r]/.test(key)) return null;
      if (value===null || typeof value==='boolean' || (typeof value==='string' && [...value].length<=256)) continue;
      if (!Number.isInteger(value) || value < -2147483648 || value > 2147483647) return null;
    }
    return variables as Variables;
  } catch {
    return null;
  }
}

export function adjustCount(raw:string,key:string,count:number|null) {
  const bag=openingBag(raw);
  if (!bag || (Object.hasOwn(bag,key) && typeof bag[key]!=='number')) return null;
  const entries=new Map(Object.entries(bag));
  if (count===null) entries.delete(key);
  else if (Number.isInteger(count)) entries.set(key,count);
  else return null;
  const updated=JSON.stringify(Object.fromEntries(entries));
  if (updated.length>16384 || !openingBag(updated)) return null;
  return updated;
}
