import { fetchWithAuth, isAuthError } from './apiClient';
import { revision } from '@/examples/fog-harbor/manifest.json';

export type SamplePreview = {
  mode: 'script' | 'novel';
  revision: string;
  display_path: string;
  duplicate: boolean;
  writable: boolean;
  approval: string;
};

export async function requestSample(project: string, mode: string, approval?: string): Promise<SamplePreview> {
  const response = await fetchWithAuth('/api/sample/' + encodeURIComponent(project), approval ? {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ approval }),
  } : { cache: 'no-store' });
  if (!response.ok) {
    throw new Error(({ 403: 'access', 404: 'missing', 409: 'changed' } as Record<number, string>)[response.status] || 'storage');
  }
  const data = await response.json() as SamplePreview;
  if (data.revision !== revision || data.mode !== mode || !data.display_path || !data.approval) {
    throw new Error('version');
  }
  return data;
}

export function sampleError(cause: unknown) {
  if (isAuthError(cause)) return 'access';
  if (cause instanceof TypeError) return 'offline';
  if (cause instanceof Error && ['access', 'missing', 'changed', 'storage', 'version'].includes(cause.message)) {
    return cause.message;
  }
  return 'storage';
}
