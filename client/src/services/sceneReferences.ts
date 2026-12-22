import { fetchWithAuth } from './apiClient';

export type ReferencePage = {
  items: {
    path: string;
    display_path: string;
    revision: string;
    line: number;
    kind: 'title' | 'jump';
    source_scene: string | null;
    local_titles: number;
  }[];
  skipped: string[];
  scanned: number;
  next_cursor: string | null;
};

export async function sceneReferences(project: string, scene: string, cursor: string): Promise<ReferencePage> {
  const response = await fetchWithAuth('/api/story-references/' + encodeURIComponent(project), {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ scene, cursor }),
  });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}
