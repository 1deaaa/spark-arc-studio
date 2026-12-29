import { locateNotes, readNotes, passageReference, type NovelHit, type NovelNote } from './novelSearch';
import { currentChapter, orderedNotes } from '@/utils/novelContinuity';

export type CheckedNotes = { notes:NovelNote[]; skipped:number };

export async function checkedStoryNotes(project:string, signal:AbortSignal):Promise<CheckedNotes> {
  const marked=(await readNotes(project,signal)).filter(row=>row.kind!=='comment' || row.moment);
  return verifyNotes(project,marked,signal);
}

export async function verifyNotes(project:string,marked:NovelNote[],signal:AbortSignal):Promise<CheckedNotes> {
  if (!marked.length) return {notes:[],skipped:0};
  const locations=await locateNotes(project,marked,signal);
  const verified=new Map(locations.filter(row=>row.status==='intact'||row.status==='verified')
    .map(row=>[row.id,row.current]));
  const notes=marked.flatMap(note=>{
    const hit=verified.get(note.id);
    return hit ? [{...note,hit}] : [];
  });
  return {notes,skipped:marked.length-notes.length};
}

// 只核对作者标过的原句，不做语义猜测。短称谓、标点及普通人物出场不触发提醒。
export function futureEchoes(dialogue:string, later:NovelNote[]) {
  return later.filter(note=>{
    const quote=note.hit.matched.trim();
    if (note.kind!=='clue' && !['payoff','reveal'].includes(note.moment?.aspect ?? '')) return false;
    return dialogue.includes(quote) && (quote.match(/[\p{L}\p{N}]/gu)?.length ?? 0)>=3;
  });
}

export type Section = 'before'|'within'|'later';

// 选段依据是已核对的小说原文区间。改编可合并、重排数句，不能用台词序号推算知情点。
export function excerptEvidence(source:NovelHit, checked:CheckedNotes, paths:string[],
  pathsByUnit:ReadonlyMap<string,string|null>) {
  const anchor=passageReference(source);
  const path=currentChapter(source,pathsByUnit);
  const book=orderedNotes(checked.notes,paths,pathsByUnit);
  const here=path ? book.rank.get(path) ?? -1 : -1;
  if (!anchor || here<0) return null;
  const groups:Record<Section,NovelNote[]>={before:[],within:[],later:[]};
  let skipped=book.skipped+checked.skipped;
  const end=anchor.offset+anchor.length;
  for (const {note,index} of book.ordered) {
    const mark=passageReference(note.hit);
    if (!mark || (index===here && (mark.unit_id!==anchor.unit_id || mark.body_digest!==anchor.body_digest))) {
      skipped++;
      continue;
    }
    if (index<here || (index===here && mark.offset+mark.length<=anchor.offset)) groups.before.push(note);
    else if (index>here || mark.offset>=end) groups.later.push(note);
    else if (mark.offset>=anchor.offset && mark.offset+mark.length<=end) groups.within.push(note);
    else skipped++; // 不展示跨越边界的摘录，防止带出下一句。
  }
  groups.before.reverse();
  return {groups,skipped};
}
