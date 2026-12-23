import { fetchWithAuth } from './apiClient';
import type { StageBranch } from './excerptScene';

export interface IdeaContent {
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

export async function listIdeas(project: string, signal: AbortSignal): Promise<SavedIdea[]> {
  const response = await fetchWithAuth(endpoint(project), { signal });
  if (!response.ok) throw new Error(String(response.status));
  return (await response.json()).items;
}

export async function saveIdea(project: string, id: string, version: number, content: IdeaContent,
  signal: AbortSignal): Promise<SavedIdea> {
  const response = await fetchWithAuth(endpoint(project) + '/' + id, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, signal,
    body: JSON.stringify({ ...content, version }),
  });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}
