import { fetchWithAuth } from './apiClient';

// 原样下载服务端产物，界面只读取编译摘要和选项去向。
export interface GamePreview {
  receipt: { format: string; revision: string; lines: number; omitted_visuals: number; actions: string[] };
  package: {
    entry: number;
    lines: { text: string; choices: { label: string; to: number }[] }[];
  };
}

export async function previewGamePackage(source: string, signal: AbortSignal): Promise<GamePreview> {
  const res = await fetchWithAuth('/api/manuscript/game-package', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ source }), signal,
  });
  if (!res.ok) throw new Error(String(res.status));
  return res.json();
}
