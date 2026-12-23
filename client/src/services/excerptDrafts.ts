import { fetchWithAuth } from './apiClient';
import type { NovelHit } from './novelSearch';
import type { ExcerptBranch, ExcerptShot } from './excerptScene';

export interface ExcerptScript {
  shots?: ExcerptShot[];
  locked_lines?: number[];
  speaker: string;
  text: string;
  fork: boolean;
  branches: ExcerptBranch[];
}

export interface SavedExcerpt extends ExcerptScript {
  id: string;
  version: number;
  hit: NovelHit;
  line_sources?: Record<number, NovelHit>;
  previous_sources?: Record<number, NovelHit>;
  previous?: { hit: NovelHit; text: string } | null;
}

export type Anchor = Pick<NovelHit, 'unit_id' | 'path' | 'revision' | 'offset' | 'matched'>;

function endpoint(project: string) {
  return '/api/manuscript/' + encodeURIComponent(project) + '/excerpts';
}

export async function listExcerpts(project: string, signal: AbortSignal): Promise<SavedExcerpt[]> {
  const response = await fetchWithAuth(endpoint(project), { signal });
  if (!response.ok) throw new Error(String(response.status));
  return (await response.json()).items;
}

export async function putExcerpt(project: string, id: string, version: number, script: ExcerptScript,
  anchor?: Anchor, detach = false): Promise<SavedExcerpt> {
  return writeExcerpt(project, id, { ...script, version, anchor, ...(detach && { detach_lines: true }) });
}

export type LinePair = { source: number; target: number };
export type Review = { action: 'review'; anchor: Anchor; text: string; detach_lines?: boolean }
  | { action: 'lines'; anchor: Anchor; pairs: LinePair[] } | { action: 'undo' };

export async function reviewExcerpt(project: string, item: SavedExcerpt, review: Review) {
  return writeExcerpt(project, item.id, { ...review, version: item.version });
}

async function writeExcerpt(project: string, id: string, payload: object): Promise<SavedExcerpt> {
  const response = await fetchWithAuth(endpoint(project) + '/' + id, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

// 浏览器会把段间换行渲染为 br 或块级元素，Range 文本中可能没有换行。
// 用选区前的可见字符数定位，不按第一次出现的同名句猜测。
export function excerptOffset(editor: HTMLElement, body: string, range: Range, matched: string): number {
  if (!matched || !editor.contains(range.commonAncestorContainer)) return -1;
  const prefix = document.createRange();
  prefix.selectNodeContents(editor);
  prefix.setEnd(range.startContainer, range.startOffset);
  const flat = (s: string) => s.replace(/[\r\n]/g, '').replace(/\u00a0/g, ' ');
  const raw = flat(range.toString());
  const left = flat(prefix.toString()).length + raw.length - raw.trimStart().length;
  if (flat(body) !== flat(editor.textContent || '') || flat(matched) !== raw.trim()) return -1;
  let index = 0;
  let count = 0;
  while (index < body.length && (count < left || body[index] === '\n')) {
    if (body[index] !== '\n') count++;
    index++;
  }
  return body.startsWith(matched, index) ? Array.from(body.slice(0, index)).length : -1;
}

export interface SourceCheck {
  line: number | null;
  current?: NovelHit | null;
  status: 'verified' | 'intact' | 'candidate' | 'removed' | 'changed' | 'missing' | 'legacy' | 'unavailable';
  display_path: string | null;
}

export async function checkExcerptSources(project: string, item: SavedExcerpt, signal: AbortSignal): Promise<SourceCheck[]> {
  const response = await fetchWithAuth(`${endpoint(project)}/${item.id}/sources?version=${item.version}`, { signal });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}
