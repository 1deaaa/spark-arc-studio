import { fetchWithAuth } from './apiClient';
import type { StageBranch } from './excerptScene';

export interface IdeaContent {
  scene?: string;
  intent?: string;
  seed: string;
  novel: string;
  dialogue: string | null;
  speaker: string;
  fork: boolean;
  branches: StageBranch[];
}

export interface SavedIdea extends IdeaContent {
  id: string;
  version: number;
}

function endpoint(project: string) {
  return '/api/manuscript/' + encodeURIComponent(project) + '/ideas';
}

export { workScope as ideaScope } from './workScope';

export async function listIdeas(project: string, signal: AbortSignal, scope: string): Promise<SavedIdea[]> {
  const response = await fetchWithAuth(endpoint(project), { signal, headers: { 'X-SparkArc-Work': scope } });
  if (!response.ok) throw new Error(String(response.status));
  return (await response.json()).items;
}

export async function saveIdea(project: string, id: string, version: number, content: IdeaContent,
  signal: AbortSignal, scope: string): Promise<SavedIdea> {
  const response = await fetchWithAuth(endpoint(project) + '/' + id, {
    method: 'PUT', headers: { 'Content-Type': 'application/json', 'X-SparkArc-Work': scope }, signal,
    body: JSON.stringify({ ...content, version }),
  });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}
