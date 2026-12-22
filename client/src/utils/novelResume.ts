import { getUserId, cache } from '@/services/apiClient';

function key(project: string) {
  const owner = getUserId();
  return owner && project ? 'novel-resume:' + JSON.stringify([owner, project]) : null;
}

export function rememberChapter(project: string, path: string) {
  const id = key(project);
  if (id && path.endsWith('.md')) cache.save(id, path);
}

export function lastChapter(project: string) {
  const id = key(project);
  const path = id && cache.load<unknown>(id);
  return typeof path === 'string' && path.endsWith('.md') ? path : null;
}
