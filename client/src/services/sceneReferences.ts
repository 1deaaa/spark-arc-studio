import { fetchWithAuth } from './apiClient';

export type ImageReferencePage = {
  items: { origins?:number[]|null; shown_origins?:number[]|null; kind:'explicit'|'automatic'|'inherited';
    visibility?:'shown'|'covered'|'conditional'|'off_path'|'unavailable';
    choices?:string[]; speaker?:string; path:string; display_path:string; scene:string; quote:string; line:number; revision:string }[];
  skipped: string[];
  next_cursor: string | null;
};

export async function findImageReferences(project:string, asset:string, cursor:string, signal:AbortSignal):Promise<ImageReferencePage> {
  const response = await fetchWithAuth('/api/story-images/' + encodeURIComponent(project), {
    method:'POST', headers:{'Content-Type':'application/json'}, signal, body:JSON.stringify({ asset, cursor }),
  });
  if (!response.ok) throw new Error('image_reference_query_failed');
  return response.json();
}

export type ObjectPage = {
  asset_issues: number;
  first_asset_issue: number | null;
  unit_id: string | null;
  revision: string;
  total: number;
  pending: number;
  ambiguous_jumps: number;
  missing_jumps: number;
  blocked_line: number | null;
  items: {
    kind: 'scene' | 'option' | 'action' | 'show';
    name: string;
    line: number;
    ref_id: string | null;
    asset?: {
      status: 'id' | 'legacy' | 'missing' | 'ambiguous' | 'wrong_type' | 'unavailable' | 'invalid';
      reference: string;
      title: string | null;
    } | null;
  }[];
  next_offset: number | null;
};

type Story = { projectName: string; filePath: string };

function objectUrl(story: Story) {
  return '/api/story-objects/' + [story.projectName, ...story.filePath.split('/')].map(encodeURIComponent).join('/');
}

export async function previewObjects(story: Story, offset: number): Promise<ObjectPage> {
  const response = await fetchWithAuth(objectUrl(story) + '?offset=' + offset);
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

export async function enableObjects(story: Story, unit_id: string, revision: string): Promise<{ revision: string }> {
  const response = await fetchWithAuth(objectUrl(story), {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ unit_id, revision }),
  });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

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
