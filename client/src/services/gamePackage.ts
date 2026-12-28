import { fetchWithAuth } from './apiClient';

// 原样下载服务端产物，界面按编译后的入口编号定位信号，不从作者的文本猜测。
export interface GamePreview {
  receipt: { format: string; revision: string; lines: number; omitted_visuals: number; actions: string[] };
  package: {
    entry: number;
    lines: { text: string; choices: { label: string; to: number }[] }[];
    rules?: { scene:string; entry:number; event:string }[];
    source_map?: { locations:{line:number}[] };
  };
}

export function eventEntrances(pack:GamePreview['package']) {
  return (pack.rules ?? []).flatMap(rule => rule.event ? [{
    event:rule.event, scene:rule.scene, entry:rule.entry,
    text:pack.lines[rule.entry].text,
    line:pack.source_map?.locations[rule.entry]?.line,
  }] : []);
}

export async function previewGamePackage(source: string, signal: AbortSignal): Promise<GamePreview> {
  const res = await fetchWithAuth('/api/manuscript/game-package', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ source }), signal,
  });
  if (!res.ok) throw new Error(String(res.status));
  return res.json();
}
