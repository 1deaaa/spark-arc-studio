import { fetchWithAuth } from './apiClient';

export type ArchiveRestore = {
  archive: string;
  folder: string;
  approval: string;
  format: string;
  chapters: number;
  originals: number;
  identified: number;
  linked: number;
  titles: string[];
  duplicate: boolean;
  committed: boolean;
};

export async function restoreArchive(project: string, file: File, approval?: string): Promise<ArchiveRestore> {
  const body = new FormData();
  body.set('file', file);
  if (approval) body.set('approval', approval);
  const response = await fetchWithAuth('/api/manuscript/' + encodeURIComponent(project) + '/restore', {
    method: 'POST', body,
  });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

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
  chapters: {
    title: string; start: number; end: number; preview: string; size: number;
    unit_id?: string | null;
    sources?: { unit_id: string; revision: string; start: number; end: number }[];
  }[];
};

export async function recutChapters(project: string, plan: Omit<ManuscriptPlan, 'encoding'> & { units: string[] },
  approval?: string) {
  const response = await fetchWithAuth('/api/manuscript/' + encodeURIComponent(project) + '/recut', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ plan, approval }),
  });
  if (!response.ok) throw new Error(String(response.status));
  return await response.json() as ManuscriptPreview;
}

export async function manuscriptRequest(project: string, file: File, plan: ManuscriptPlan, approval?: string) {
  const body = new FormData();
  body.set('file', file);
  body.set('layout', JSON.stringify(plan));
  if (approval) body.set('approval', approval);
  const response = await fetchWithAuth('/api/manuscript/' + encodeURIComponent(project), { method: 'POST', body });
  if (!response.ok) throw new Error(String(response.status));
  return await response.json() as ManuscriptPreview;
}
