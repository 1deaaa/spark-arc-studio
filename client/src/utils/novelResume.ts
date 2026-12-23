import { getUserId, cache } from '@/services/apiClient';

function key(project: string) {
  const owner = getUserId();
  return owner && project ? 'novel-resume:' + JSON.stringify([owner, project]) : null;
}

export function rememberChapter(project: string, path: string, unitId?: string | null) {
  const id = key(project);
  if (id && path.endsWith('.md')) cache.save(id, unitId ? { unitId } : path);
}

export function lastChapter(project: string): { unitId: string } | { path: string } | null {
  const id = key(project);
  const value = id && cache.load<unknown>(id);
  if (value && typeof value === 'object' && 'unitId' in value && typeof value.unitId === 'string' && value.unitId) {
    return { unitId: value.unitId };
  }
  // 升级前仅记录路径，成功读取后再迁移到稿件身份。
  return typeof value === 'string' && value.endsWith('.md') ? { path: value } : null;
}
