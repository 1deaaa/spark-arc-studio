import type { NovelHit, NovelNote, StoryMoment } from '@/services/novelSearch';

type TimedNote = NovelNote & { moment: StoryMoment };
type Appearance = { current: NovelNote; previous?: NovelNote };

export function currentChapter(hit: NovelHit, pathsByUnit: ReadonlyMap<string, string | null>) {
  return hit.unit_id ? pathsByUnit.get(hit.unit_id) ?? null : hit.display_path;
}

// 仅展示作者已标注的记录。出场顺序沿用章节选择器，再按可见正文码点排列。
export function novelContinuity(notes: NovelNote[], paths: string[], chapter: string | null,
  pathsByUnit: ReadonlyMap<string, string | null> = new Map()) {
  const rank = new Map<string, number>();
  for (const [index, path] of paths.entries()) rank.set(path, rank.has(path) ? -1 : index);
  const here = chapter ? rank.get(chapter) ?? -1 : -1;
  let skipped = 0;
  const ordered = notes.flatMap(note => {
    const path = currentChapter(note.hit, pathsByUnit);
    const index = path ? rank.get(path) ?? -1 : -1;
    if (index < 0) skipped++;
    if (!path || index < 0 || index > here) return [];
    return [{ index, note: path === note.hit.display_path ? note : { ...note, hit: { ...note.hit, display_path: path } } }];
  }).sort((a, b) => a.index - b.index || a.note.hit.offset - b.note.hit.offset);
  const cast = new Map<string, Appearance>();
  const previous = new Map<string, NovelNote>();
  const clues: NovelNote[] = [];
  for (const { index, note } of ordered) {
    if (note.kind === 'comment' || (note.kind === 'clue' && note.resolved)) continue;
    const identity = note.moment?.subject ? 'subject:' + note.moment.subject : 'name:' + note.text;
    if (note.kind === 'clue') clues.push(note);
    else if (index < here) previous.set(identity, note);
    else if (!cast.has(identity)) cast.set(identity, { current: note, previous: previous.get(identity) });
  }
  // 读者只看已读章节的原文证据，不携带作者注释、处理状态或身份揭露。
  const evidence = ordered.filter(({ index }) => index < here).map(({ note }) => note.hit);
  const timeline = ordered.map(({ note }) => note).filter((note): note is TimedNote => !!note.moment);
  return { available: here >= 0, evidence, timeline, cast: [...cast.values()], clues, skipped };
}

export function storyOrder(notes: TimedNote[]) {
  // 同时发生的事件沿用阅读顺序。未定时点留在末尾，不擅自推断。
  return [...notes].sort((a, b) => (a.moment.order ?? Number.MAX_SAFE_INTEGER) - (b.moment.order ?? Number.MAX_SAFE_INTEGER));
}
