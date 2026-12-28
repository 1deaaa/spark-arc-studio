import { fetchWithAuth } from './apiClient';

export type ReceiptTarget = { path: string; unitId: string; revision: string };

export type ScenePlanItem = {
  openTarget?: ReceiptTarget;
  chapterIndex: number;
  sceneIndex: number;
  sceneTitle?: string;
  filename: string;
  exists?: boolean;
  recovery?: 'changed'|'verified'|'missing'|'existing'|'unchecked'|'pending'|'ambiguous';
};

export async function readAutoWriteState(project: string, verify = false, signal?: AbortSignal) {
  const path = '/api/outline/' + encodeURIComponent(project) + '/auto-write-state';
  const response = await fetchWithAuth(path + (verify ? '?verify_saved=true' : ''), { signal, cache: 'no-store' });
  if (!response.ok) throw new Error('读取自动写作进度失败');
  return response.json();
}
