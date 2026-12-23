import { fetchWithAuth } from './apiClient';

type PickScene = { unit_id: string; revision: string; scene_index: number };
export type SceneSpan = PickScene & {
  scene: string; start: number; end: number; targets: string[]; ref_id: string | null;
};
export type CutReport = {
  scenes: (SceneSpan & { output_line: number })[];
  issues: { code: 'duplicate' | 'missing' | 'replaced' | 'shared_ref' | 'joined' | 'invalid';
    scene: string; target: string | null }[];
  digest: string | null;
};

function endpoint(project: string) {
  return '/api/manuscript/' + encodeURIComponent(project);
}

export async function sceneSpans(project: string, unit: string): Promise<SceneSpan[]> {
  const response = await fetchWithAuth(endpoint(project) + '/arc-scenes/' + encodeURIComponent(unit));
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

export function cutPlan(rows: PickScene[]) {
  return { scenes: rows.map(({ unit_id, revision, scene_index }) => ({ unit_id, revision, scene_index })) };
}

export async function readCutPlan(file: File): Promise<PickScene[]> {
  if (file.size > 2_097_152) throw new Error('plan');
  const input: unknown = JSON.parse(await file.text());
  if (!input || typeof input !== 'object' || !('scenes' in input) || !Array.isArray(input.scenes) ||
      !input.scenes.length || input.scenes.length > 256) throw new Error('plan');
  const id = /^[a-f0-9]{64}$/;
  return input.scenes.map(({ unit_id, revision, scene_index }) => {
    if (typeof unit_id !== 'string' || !id.test(unit_id) || typeof revision !== 'string' || !id.test(revision) ||
        !Number.isSafeInteger(scene_index) || scene_index < 0) throw new Error('plan');
    return { unit_id, revision, scene_index };
  });
}

export async function recutArc(project: string, rows: PickScene[], digest?: string): Promise<CutReport | Blob> {
  const url = endpoint(project) + '/arc-recut' + (digest ? '?digest=' + encodeURIComponent(digest) : '');
  const response = await fetchWithAuth(url, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cutPlan(rows)),
  });
  if (!response.ok) throw new Error(String(response.status));
  return digest ? response.blob() : response.json();
}
