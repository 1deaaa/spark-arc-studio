import { fetchWithAuth, getUserId } from './apiClient';

export async function workScope(project: string, signal: AbortSignal) {
  const owner = getUserId();
  const response = await fetchWithAuth('/api/manuscript/' + encodeURIComponent(project) + '/scope', { signal, cache: 'no-store' });
  if (!response.ok) throw new Error(String(response.status));
  const { scope } = await response.json();
  if (owner !== getUserId() || typeof scope !== 'string' || !/^[a-f0-9]{64}$/.test(scope)) throw new Error('412');
  return scope;
}
