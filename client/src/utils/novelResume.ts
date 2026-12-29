import { getUserId, cache } from '@/services/apiClient';
import { textDigest } from './textDigest';
import type { NovelSelection } from '@/services/novelSearch';

interface PenMark {
  digest: string;
  offset: number;
  affinity: NovelSelection['affinity'];
}

// 每章只留位置和版本指纹。章名、正文、选区内容都不写进停笔记录。
export function penKey(project: string, unit: string) {
  const owner = getUserId();
  return owner && project && unit ? 'novel-pen:' + JSON.stringify([owner, project, unit]) : '';
}

const pending = new Map<string, Promise<string>>();
export async function savePen(id: string, body: string, caret: NovelSelection) {
  if (!id || !body || caret.start !== caret.end || !globalThis.crypto?.subtle) return;
  const job = textDigest(body);
  pending.set(id, job);
  try {
    const digest = await job;
    if (pending.get(id) === job) cache.save<PenMark>(id, { digest, offset:caret.start, affinity:caret.affinity });
  } finally {
    if (pending.get(id) === job) pending.delete(id);
  }
}

export async function readPen(id: string, body: string) {
  if (!id || !body || !globalThis.crypto?.subtle) return null;
  await pending.get(id);
  const mark = cache.load<PenMark>(id);
  if (!mark || !Number.isSafeInteger(mark.offset) || mark.offset < 1 || mark.offset > body.length ||
      (mark.affinity !== 'before' && mark.affinity !== 'after') || mark.digest !== await textDigest(body)) return null;
  const flat = body.replace(/\n/g, '');
  if (mark.offset > flat.length || /[\uDC00-\uDFFF]/.test(flat.charAt(mark.offset))) return null;
  const quote = Array.from(flat.slice(0, mark.offset).trimEnd()).slice(-32).join('');
  return quote ? { quote, caret: { start:mark.offset, end:mark.offset, affinity:mark.affinity } } : null;
}

export type ChapterVisit = 'opened' | 'written';

function key(project: string, visit: ChapterVisit = 'opened') {
  const owner = getUserId();
  const prefix = visit === 'written' ? 'novel-written:' : 'novel-resume:';
  return owner && project ? prefix + JSON.stringify([owner, project]) : null;
}

export function rememberWriting(project: string, unitId: string) {
  const id = key(project, 'written');
  if (id && unitId) cache.save(id, { unitId });
}

export function rememberChapter(project: string, path: string, unitId?: string | null) {
  const id = key(project);
  if (id && path.endsWith('.md')) cache.save(id, unitId ? { unitId } : path);
}

export function lastChapter(project: string, visit: ChapterVisit = 'opened'): { unitId: string } | { path: string } | null {
  const id = key(project, visit);
  const value = id && cache.load<unknown>(id);
  if (value && typeof value === 'object' && 'unitId' in value && typeof value.unitId === 'string' && value.unitId) {
    return { unitId: value.unitId };
  }
  // 升级前仅记录路径，成功读取后再迁移到稿件身份。
  return visit === 'opened' && typeof value === 'string' && value.endsWith('.md') ? { path: value } : null;
}
