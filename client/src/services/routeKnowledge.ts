import { fetchWithAuth } from './apiClient';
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

export type Evidence = {
  character: string;
  fact: string;
  result: 'valid' | 'conflict' | 'unknown' | 'exception';
  evidence_step: number | null;
  basis: string;
  exception: string;
};

export type KnowledgePage = {
  revision: string;
  state: 'line' | 'end' | 'invalid' | 'stale';
  conflicts: number;
  unknowns: number;
  next_offset: number | null;
  stops: { step: number; address: number[]; observations: Evidence[] }[];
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
  const file = path.split('/').map(encodeURIComponent).join('/');
  const url = `/api/story-replay/${encodeURIComponent(project)}/${file}?offset=${offset}&limit=50`;
  const response = await fetchWithAuth(url, {
    method: 'POST', signal, headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...recording, notes }),
  });
  if (!response.ok) throw new Error('无法检查路线');
  return await response.json() as KnowledgePage;
}
