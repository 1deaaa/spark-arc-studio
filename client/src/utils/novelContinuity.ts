import type { NovelNote } from '@/services/novelSearch';

type Appearance = { current: NovelNote; previous?: NovelNote };

// 仅展示作者已标注的记录。出场顺序沿用章节选择器，再按可见正文码点排列。
export function novelContinuity(notes: NovelNote[], paths: string[], chapter: string | null) {
  const rank = new Map<string, number>();
  for (const [index, path] of paths.entries()) rank.set(path, rank.has(path) ? -1 : index);
  const here = chapter ? rank.get(chapter) ?? -1 : -1;
  const cast = new Map<string, Appearance>();
  const previous = new Map<string, NovelNote>();
  const clues: NovelNote[] = [];
  let skipped = 0;
  const ordered = notes.flatMap(note => {
    if (note.kind === 'comment' || (note.kind === 'clue' && note.resolved)) return [];
    const index = rank.get(note.hit.display_path) ?? -1;
    if (index < 0) skipped++;
    return index < 0 || index > here ? [] : [{ index, note }];
  }).sort((a, b) => a.index - b.index || a.note.hit.offset - b.note.hit.offset);
  for (const { index, note } of ordered) {
    if (note.kind === 'clue') clues.push(note);
    else if (index < here) previous.set(note.text, note);
    else if (!cast.has(note.text)) cast.set(note.text, { current: note, previous: previous.get(note.text) });
  }
  return { available: here >= 0, cast: [...cast.values()], clues, skipped };
}
