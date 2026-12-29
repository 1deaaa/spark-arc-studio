import { fetchWithAuth } from './apiClient';
import { matchesClip } from './clipTimes';
import type { SavedExcerpt } from './excerptDrafts';
import { trialPath, type ReviewRoute } from './gameTrial';
import { recordingRows, recordingTracks, type LocalClip } from './recordingSheet';

export interface VoiceSource { arc: string; routes: ReviewRoute[] }
export interface VoiceMap {
  format: 'sparkarc.voice-map.v1';
  revision: string;
  excerpt: string;
  version: number;
  language: string;
  slots: {
    at: number; step: number; phase: 'main'|'choice'|'after';
    key: string | null; status: 'candidate'|'missing'|'review'|'unassigned';
  }[];
}

// 只传路线对应的录制索引，不序列化文件名、声优、发音备注或本地 File。
export function voiceRequest(source: string, route: ReviewRoute, item: SavedExcerpt,
  language: string, clips: Map<string, LocalClip>) {
  const tracks = recordingTracks(item).filter(t => t.branch === null || t.label === route.choices[0]);
  const rows = tracks.flatMap(track => recordingRows(item, language, track.key).map(row => {
    const clip = row.key ? clips.get(row.key) : undefined;
    const review = row.stale || !!(clip && !matchesClip(clip, row, track.key));
    return { track: track.key, source: row.source, speaker: row.speaker, key: row.key ?? null,
      review, selected: !!clip && !review };
  }));
  return { source, excerpt: item.id, version: item.version, language, path: trialPath(route), rows };
}

export async function bindVoices(request: ReturnType<typeof voiceRequest>, signal: AbortSignal): Promise<VoiceMap> {
  const res = await fetchWithAuth('/api/manuscript/game-voices', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(request), signal,
  });
  if (!res.ok) throw new Error(String(res.status));
  return res.json();
}

// 依靠已核对的游戏游标合并共用开场。字幕不依赖本机是否已选配音。
export function gameCaptions(item: SavedExcerpt, language: string, reports: VoiceMap[]) {
  const revision = reports[0]?.revision;
  if (!revision || !/^[a-f0-9]{64}$/.test(revision)) return null;
  const translations = new Map<string, string>();
  for (const track of recordingTracks(item)) {
    for (const row of recordingRows(item, language, track.key)) {
      const text = row.take?.translation.trim();
      if (row.key && text && !row.stale) translations.set(row.key, text);
    }
  }
  const slots = new Map<number, string | null>();
  for (const report of reports) {
    if (report.revision !== revision || report.excerpt !== item.id ||
        report.version !== item.version || report.language !== language) return null;
    for (const { at, key } of report.slots) {
      if (!Number.isSafeInteger(at) || at < 0 || (slots.has(at) && slots.get(at) !== key)) return null;
      slots.set(at, key);
    }
  }
  const lines = Array.from(slots).flatMap(([at, key]) => {
    const text = key && translations.get(key);
    return text ? [{ at, text }] : [];
  }).sort((a, b) => a.at - b.at);
  return { total: slots.size, file: { format: 'sparkarc.captions.v1', revision, language, lines } };
}
