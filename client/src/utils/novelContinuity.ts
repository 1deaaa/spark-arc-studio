import type { NovelHit, NovelNote, StoryMoment } from '@/services/novelSearch';

type TimedNote = NovelNote & { moment: StoryMoment };
type Appearance = { current: NovelNote; previous?: NovelNote };
export type ReaderCut = { unit: string; revision: string; body: string; at: number };

// 本章摘录必须从已读部分重新取，标注时留存的上下文可能含有下一句的答案。
function chapterEvidence(notes: NovelNote[], cut: ReaderCut) {
  const read = Array.from(cut.body).slice(0, cut.at);
  return notes.flatMap(note => {
    const hit=note.hit;
    if (hit.unit_id !== cut.unit || hit.revision !== cut.revision || !hit.matched ||
        !Number.isSafeInteger(hit.offset) || hit.offset < 0) return [];
    const end = hit.offset + Array.from(hit.matched).length;
    if (end > read.length || read.slice(hit.offset, end).join('') !== hit.matched) return [];
    return [{ ...note,hit:{ ...hit, before: read.slice(Math.max(0, hit.offset - 24), hit.offset).join(''),
      after: read.slice(end, end + 24).join('') }}];
  });
}

export function currentChapter(hit: NovelHit, pathsByUnit: ReadonlyMap<string, string | null>) {
  return hit.unit_id ? pathsByUnit.get(hit.unit_id) ?? null : hit.display_path;
}

// 章节目录的展示路径可能重名。遇到歧义时不能拿搜索返回顺序代替阅读顺序。
export function chapterRanks(paths: string[]) {
  const rank = new Map<string, number>();
  for (const [index, path] of paths.entries()) rank.set(path, rank.has(path) ? -1 : index);
  return rank;
}

export function isThread(note:NovelNote) {
  return note.moment?.aspect!=='payoff' && (note.kind==='clue' || note.moment?.aspect==='promise');
}

export function earlier(seed:NovelNote, payoff:NovelNote, book:ReturnType<typeof orderedNotes>) {
  const from=book.rank.get(seed.hit.display_path)??-1;
  const to=book.rank.get(payoff.hit.display_path)??-1;
  return from>=0 && (from<to || (from===to &&
    seed.hit.offset+Array.from(seed.hit.matched).length<=payoff.hit.offset));
}

// 读者只看有效呼应。作者可在全书视图分别处理版本变化、改序和无法定位的关联。
function linkIssue(seed: NovelNote | undefined, target: NovelNote, book: ReturnType<typeof orderedNotes>) {
  const link = target.moment?.payoff_for;
  if (!link || !seed || !isThread(seed)) return 'missing';
  if (!earlier(seed, target, book)) return 'sequence';
  if (seed.version !== link.version) return 'changed';
}

// 作者沿一个标记核对所有兑现，包括已失效的关联。读者视角仍只显示已读范围内首次有效的兑现。
export function threadGroups(notes:NovelNote[], book:ReturnType<typeof orderedNotes>) {
  const targets=new Map<string,NovelNote[]>();
  for(const note of notes) {
    const link=note.moment?.payoff_for;
    if(!link || note.moment?.aspect!=='payoff') continue;
    const rows=targets.get(link.id)??[];
    rows.push(note);
    targets.set(link.id,rows);
  }
  return book.ordered.flatMap(({note})=>{
    const linked=targets.get(note.id);
    return isThread(note) && linked ? [{seed:note,linked}] : [];
  });
}

export function threadTrail(group:ReturnType<typeof threadGroups>[number], verified:NovelNote[],
                            paths:string[], pathsByUnit:ReadonlyMap<string,string|null>) {
  const book=orderedNotes(verified,paths,pathsByUnit);
  const located=new Map(book.ordered.map(({note})=>[note.id,note]));
  const seed=located.get(group.seed.id);
  const linked=new Map(group.linked.map(note=>[note.id,note]));
  const ordered=book.ordered.flatMap(({note})=>linked.has(note.id) ? [note] : []);
  const unresolved=group.linked.filter(note=>!located.has(note.id));
  return {seed,rows:[...ordered,...unresolved].map(note=>({
    note, current:located.has(note.id),
    issue:located.has(note.id) ? linkIssue(seed,note,book) : 'missing',
  }))};
}

export function threadReviews(notes: NovelNote[], book: ReturnType<typeof orderedNotes>) {
  const located = new Map(book.ordered.map(({ note }) => [note.id, note]));
  return notes.flatMap(note => {
    const link = note.moment?.payoff_for;
    if (!link || note.moment?.aspect !== 'payoff') return [];
    const target = located.get(note.id);
    const seed = located.get(link.id);
    const issue = target ? linkIssue(seed, target, book) : 'missing';
    return issue ? [{ target: target ?? note, seed, issue }] : [];
  });
}

// 只接受当前阅读范围内明确关联的较早原句。全书“已解决”没有发生位置，不能替读者提前关闭。
export function readerThreads(book:ReturnType<typeof orderedNotes>,cut?:ReaderCut) {
  const notes=readThrough(book,cut);
  const seeds=new Map<string,NovelNote>();
  const pairs=new Map<string,NovelHit>();
  for(const note of notes){
    if(isThread(note)) seeds.set(note.id,note);
    const link=note.moment?.payoff_for;
    if(!link || note.moment?.aspect!=='payoff' || pairs.has(link.id)) continue;
    const seed=seeds.get(link.id);
    if(!linkIssue(seed,note,book)) pairs.set(link.id,note.hit);
  }
  return [...seeds.values()].map(note=>({hit:note.hit,payoff:pairs.get(note.id)}));
}

// 交给试读者的只有已选引文。不要透传命中记录里的文件名、章节标题和定位元数据。
export function readerQuotes(pending: NovelHit[], selected: number[]) {
  const chosen = new Set(selected);
  return pending.flatMap((hit, i) => chosen.has(i)
    ? [hit.before + hit.matched + hit.after] : []);
}

export function readThrough(book:ReturnType<typeof orderedNotes>,cut?:ReaderCut) {
  const read=book.ordered.filter(row=>row.index<book.here).map(row=>row.note);
  if(cut && Number.isSafeInteger(cut.at) && cut.at>0){
    read.push(...chapterEvidence(book.ordered.filter(row=>row.index===book.here).map(row=>row.note),cut));
  }
  return read;
}

// 先统一目录和码点顺序。默认只向当前章节提供截至此处的标注，全书视图由作者单独打开。
export function orderedNotes(notes: NovelNote[], paths: string[],
  pathsByUnit: ReadonlyMap<string, string | null>, chapter?: string | null) {
  const rank = chapterRanks(paths);
  const here = chapter === undefined ? paths.length - 1 : chapter ? rank.get(chapter) ?? -1 : -1;
  let skipped = 0;
  const ordered = notes.flatMap(note => {
    const path = currentChapter(note.hit, pathsByUnit);
    const index = path ? rank.get(path) ?? -1 : -1;
    if (index < 0) skipped++;
    if (!path || index < 0 || index > here) return [];
    return [{ index, note: path === note.hit.display_path ? note : { ...note, hit: { ...note.hit, display_path: path } } }];
  }).sort((a, b) => a.index - b.index || a.note.hit.offset - b.note.hit.offset);
  return { ordered, skipped, here, rank };
}

export function novelContinuity(notes: NovelNote[], paths: string[], chapter: string | null,
  pathsByUnit: ReadonlyMap<string, string | null> = new Map(), cut?: ReaderCut) {
  const { ordered, skipped, here, rank } = orderedNotes(notes, paths, pathsByUnit, chapter);
  const cast = new Map<string, Appearance>();
  const previous = new Map<string, NovelNote>();
  const clues: NovelNote[] = [];
  for (const { index, note } of ordered) {
    if (note.kind === 'comment' || (note.kind === 'clue' && (note.resolved || !isThread(note)))) continue;
    const identity = note.moment?.subject ? 'subject:' + note.moment.subject : 'name:' + note.text;
    if (note.kind === 'clue') clues.push(note);
    else if (index < here) previous.set(identity, note);
    else if (!cast.has(identity)) cast.set(identity, { current: note, previous: previous.get(identity) });
  }
  // 读者只看已读章节的原文证据，不携带作者注释、处理状态或身份揭露。
  const evidence = readThrough({ordered,skipped,here,rank},cut).map(note=>note.hit);
  const timeline = ordered.map(({ note }) => note).filter((note): note is TimedNote => !!note.moment);
  return { available: here >= 0, here, rank, evidence, timeline, cast: [...cast.values()], clues, skipped };
}

export function storyOrder(notes: TimedNote[]) {
  // 同时发生的事件沿用阅读顺序。未定时点留在末尾，不擅自推断。
  return [...notes].sort((a, b) => (a.moment.order ?? Number.MAX_SAFE_INTEGER) - (b.moment.order ?? Number.MAX_SAFE_INTEGER));
}

// 以相邻视角标记为准，缺章或匿名标记会打断连续性，筛选人物时也不创造新的换人。
export function viewpointMap(book: ReturnType<typeof orderedNotes>) {
  const switches = new Map<string,NovelNote>();
  const marked = new Set<number>();
  let previous: typeof book.ordered[number] | undefined;
  for (const row of book.ordered) {
    const { note,index } = row;
    if (note.moment?.aspect !== 'pov') continue;
    if (!note.moment.subject) { previous = undefined; continue; }
    marked.add(index);
    if (previous && index - previous.index <= 1 && previous.note.moment?.subject !== note.moment.subject) {
      switches.set(note.id,previous.note);
    }
    previous = row;
  }
  const gaps:{start:number;end:number}[] = [];
  for (let index=0; index<=book.here; index++) {
    if (marked.has(index)) continue;
    const last = gaps.at(-1);
    if (last?.end === index - 1) last.end = index;
    else gaps.push({start:index,end:index});
  }
  return { switches, gaps, unknown:book.here + 1 - marked.size };
}

export const rhythmLayers = ['all', 'pov', 'cast', 'promise', 'reveal', 'goal'] as const;
export type RhythmLayer = typeof rhythmLayers[number];

// 只数手工标记。未标注的空白章节不能推断为节奏慢，也不根据名字自动认定兑现。
function inLayer(note: NovelNote, layer: RhythmLayer) {
  const aspect = note.moment?.aspect;
  switch (layer) {
    case 'cast': return note.kind === 'character';
    case 'promise': return isThread(note) && !note.resolved;
    case 'reveal': return aspect === 'reveal' || aspect === 'payoff';
    case 'all': return note.kind !== 'comment' || !!aspect;
    default: return aspect === layer;
  }
}

export function rhythmWindows(book: ReturnType<typeof orderedNotes>, layer: RhythmLayer, subject = '', strand = '') {
  const length = book.here + 1;
  const width = Math.ceil(length / 8);
  const windows = Array.from({length: length && Math.ceil(length / width)}, (_,i) => ({
    start: i * width, end: Math.min((i+1) * width, length) - 1, notes: [] as NovelNote[],
  }));
  for (const {note,index} of book.ordered) {
    if (!inLayer(note, layer) || (subject && note.moment?.subject !== subject) ||
      (strand && note.moment?.strand !== strand)) continue;
    windows[Math.floor(index / width)].notes.push(note);
  }
  return windows;
}
