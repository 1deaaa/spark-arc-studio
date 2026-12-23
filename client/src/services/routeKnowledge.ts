import { fetchWithAuth } from './apiClient';
import { buildCreativeCacheKey, loadCreativeCache } from '@/utils/creativeLocalCache';
import type { ReplayCursor, ReplayRecord, ReplayStep } from './arcReplay';

export const kinds = ['requires', 'learns', 'denied', 'unknown', 'exception'] as const;

export type KnowledgeNote = {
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
    note && kinds.includes(note.kind) && Array.isArray(note.address) && typeof note.character === 'string' &&
    typeof note.fact === 'string' && typeof note.basis === 'string') : [];
}

export type Evidence = {
  character: string;
  fact: string;
  result: 'valid' | 'conflict' | 'unknown' | 'exception';
  evidence_step: number | null;
  basis: string;
  exception: string;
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

export type KnowledgePage = {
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
  return JSON.stringify([note.address, note.character, note.fact, scope, note.prefix ?? []]);
}

export async function diagnoseKnowledge(project: string, path: string, recording: ReplayRecord,
  notes: KnowledgeNote[], offset: number, signal: AbortSignal): Promise<KnowledgePage> {
  return requestReplay(project, path, { ...recording, notes }, offset, 50, signal);
}

export async function requestReplay(project: string, path: string,
  recording: ReplayRecord & { notes?: KnowledgeNote[]; sandbox?: { variables: unknown; events: string[]; played?: string[] } },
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
