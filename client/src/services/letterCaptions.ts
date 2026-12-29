import type { SavedExcerpt } from './excerptDrafts';
import type { ReaderCopy } from './readingLetter';
import { recordingRows, recordingTracks } from './recordingSheet';

export function letterLanguages(item: SavedExcerpt) {
  const languages = new Set<string>();
  for (const cue of item.cues ?? []) {
    if (cue.line === null) continue;
    for (const [language, take] of Object.entries(cue.takes)) {
      if (take.translation.trim()) languages.add(language);
    }
  }
  return [...languages].sort();
}

// 从已截稿、已选路的读者稿逐句取译文，不把录制对象或被裁掉的路线放进离线信。
export function letterCaptions(item: SavedExcerpt, copy: ReaderCopy, language: string) {
  const tracks = recordingTracks(item);
  function translate(lines: string[], label?: string) {
    const rows = tracks.filter(track => label === undefined ? track.branch === null :
      track.branch !== null && track.label === label).flatMap(track => recordingRows(item, language, track.key));
    return lines.map((text, i) => {
      const row = rows[i];
      return row && !row.stale && row.source === text.trim() ? row.take?.translation.trim() || null : null;
    });
  }
  const main = translate(copy.lines);
  const branches = copy.branches.map(branch => translate(branch.lines, branch.label));
  return { language, main, branches };
}
