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
