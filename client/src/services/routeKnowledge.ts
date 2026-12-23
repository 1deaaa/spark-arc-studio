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
export type WritingFacts = {
  scope: WritingScope;
  revision: string;
  through_step: number;
  shared: unknown[];
  current: unknown[];
  uncertain: unknown[];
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
  kind: 'contains' | 'excludes' | 'ending' | 'speaker' | 'present' | 'events' | 'variable' | 'delta';
  key: string;
  value?: string | number | boolean | null;
};
export type RouteVerdict = { passed: boolean; step: number | null; actual: RouteCheck['value'] };
export type Exploration = { mode: 'sample' | 'search' | 'unseen'; seed: number };
export type Survey = {
  config: Exploration & { rules: string };
  trials: { steps: (number | null)[]; reason: string; detail: string; scene: string; focus: number; failed: number[] }[];
  coverage: Record<'scenes' | 'options' | 'endings' | 'checks', [number, number]>;
  limited: boolean;
  unvisited: string[];
};
export type KnowledgePage = {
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
  recording: ReplayRecord & { explore?: Exploration; checks?: RouteCheck[]; notes?: KnowledgeNote[]; baseline?: RouteSample; writing_scope?: WritingScope;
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
