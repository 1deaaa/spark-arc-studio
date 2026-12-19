import { fetchWithAuth } from './apiClient';

export type ManuscriptPlan = {
  encoding: string;
  starts?: number[];
  order?: number[];
};

export type ManuscriptPreview = {
  approval: string;
  duplicate: boolean;
  committed: boolean;
  encoding: string;
  folder: string;
  lines: number;
  chapters: { title: string; start: number; end: number; preview: string; size: number }[];
};

export async function manuscriptRequest(project: string, file: File, plan: ManuscriptPlan, approval?: string) {
  const body = new FormData();
  body.set('file', file);
  body.set('layout', JSON.stringify(plan));
  if (approval) body.set('approval', approval);
  const response = await fetchWithAuth('/api/manuscript/' + encodeURIComponent(project), { method: 'POST', body });
  if (!response.ok) throw new Error(String(response.status));
  return await response.json() as ManuscriptPreview;
}
