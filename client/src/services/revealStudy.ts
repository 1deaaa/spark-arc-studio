import {exact,field} from './ideaFile';
import type { ChangeItem } from './changes';
import type { NovelHit, NovelPage, NovelNote, NoteLocation } from './novelSearch';
import { chapterRanks } from '@/utils/novelContinuity';

export type ReadingMark = { hit: NovelHit; key: string; chapter: number };
export type RevisionChoice = { locked?: boolean; replacement?: string };
export type RevisionPlan = Record<string, RevisionChoice>;

export type Witness = {id:number; characterId?:string; name:string; evidence:string};

// 只按作者指定的证据推演。读完这一句才知情，不能让本句的内容提前影响本句。
export function knowledgeAt(position:number, evidence:number|undefined) {
  if (evidence===undefined) return 'uncertain';
  if (position===evidence) return 'learns';
  return evidence<position ? 'knows' : 'unaware';
}

// 以读完每处原文为界。两版读者状态只在较早揭晓之后、较晚揭晓之前不同。
// 中间若人物得知秘密，就从那一句起拆成另一段，不必逐句复制清单。
export function knowledgeShifts(from:number,to:number,at:number|undefined) {
  if (at===undefined || from===to) return [];
  const start=Math.min(from,to);
  const end=Math.max(from,to);
  const boundaries=start<at && at<end ? [start,at,end] : [start,end];
  return boundaries.slice(0,-1).map((first,i)=>{
    const state=(reader:number)=>first>=reader
      ? first>=at ? 'bothKnow' : 'readerOnly'
      : first>=at ? 'personOnly' : 'neitherKnows';
    return {first,last:boundaries[i+1]-1,original:state(from),revised:state(to)};
  });
}

export function witnessPositions(marks:ReadingMark[], witnesses:Witness[]) {
  const indices=new Map(marks.map(({key},index)=>[key,index]));
  return witnesses.map(witness=>{
    const {evidence}=witness;
    const at=evidence==='before' ? -1 : evidence==='never' ? Infinity : indices.get(evidence);
    return {witness,at};
  });
}

type IdentityPoint = { notes:NovelNote[]; protected:boolean; overlap:boolean };
export type IdentityStudy = { subject:string; points:Record<string,IdentityPoint>; skipped:NovelNote[] };

function markKey(hit:NovelHit) {
  return JSON.stringify([hit.path,hit.revision,hit.offset,hit.matched]);
}

// 在当前写作台内返回原文、再打开查找时沿用推演，不跨项目缓存作者的原句。
export function newStudy(first: NovelPage,identity?:IdentityStudy) {
  return { identity, thread:false, pages: [first], choices: {} as RevisionPlan, intent: '', all: false,
    comparing:false, witnesses:[] as Witness[], checkpoint:'', anchor: '', target: '', receipts: {} as Record<string, ChangeItem> };
}

// 同一页可能在翻页处再次扫到该章。跨版本命中不得拼成一次阅读。
export function readingMarks(pages: NovelPage[], paths: string[]) {
  const ranks = chapterRanks(paths);
  const hits = pages.flatMap(page => page.items);
  const versions = new Map<string, string>();
  const skipped = new Set(pages.flatMap(page => page.skipped));
  for (const hit of hits) {
    if (versions.has(hit.path) && versions.get(hit.path) !== hit.revision) skipped.add(hit.path);
    versions.set(hit.path, hit.revision);
  }
  const unique = new Map<string, ReadingMark>();
  for (const hit of hits) {
    const chapter = ranks.get(hit.display_path) ?? -1;
    if (chapter < 0 || skipped.has(hit.path)) { skipped.add(hit.path); continue; }
    const key = markKey(hit);
    unique.set(key, { hit, key, chapter });
  }
  const marks = [...unique.values()].sort((a, b) => a.chapter - b.chapter || a.hit.offset - b.hit.offset);
  return { marks, skipped: [...skipped] };
}

// 揭晓发生在读完这一句时。移动的两个端点都要核对，只有区间内部改变了阅读前提。
export function revealEffect(index: number, from: number, to: number) {
  if (index === to && index === from) return 'same';
  if (index === to) return 'new';
  if (index === from) return 'old';
  if (index < Math.min(from, to) || index > Math.max(from, to)) return 'outside';
  return to < from ? 'knows' : 'unsure';
}

export function revisionGroups(marks: ReadingMark[], choices: RevisionPlan) {
  const groups = new Map<string, { path: string; base: string; label: string;
    edits: { search: string; replacement: string; offset: number }[] }>();
  for (const { key, hit } of marks) {
    const choice = choices[key];
    if (!choice || choice.locked || !choice.replacement?.trim() || choice.replacement === hit.matched) continue;
    const row = groups.get(hit.path) ?? { path: hit.path, base: hit.revision, label: hit.display_path, edits: [] };
    row.edits.push({ offset: hit.offset, search: hit.matched, replacement: choice.replacement });
    groups.set(hit.path, row);
  }
  return [...groups.values()];
}

// 只有作者明确关联且已核对的原句才能进入试改。不把跳章、重叠选区当作独立修改。
export function threadStudy(seed:NovelHit, linked:NovelHit[], paths:string[]) {
  const page:NovelPage={items:[seed,...linked],skipped:[],scanned:0,next_cursor:null};
  const {marks,skipped}=readingMarks([page],paths);
  if(skipped.length || marks.length<2 || marks.length!==page.items.length || marks[0].key!==markKey(seed)) return;
  for(let i=1;i<marks.length;i++) {
    const prev=marks[i-1].hit, hit=marks[i].hit;
    if(prev.path===hit.path && prev.offset+[...prev.matched].length>hit.offset) return;
  }
  const session=newStudy(page);
  session.thread=true;
  session.all=true;
  session.anchor=session.target=marks[0].key;
  return session;
}

export function threadQuotes(marks:ReadingMark[],choices:RevisionPlan,selected:string[],anchor:string) {
  const picked=new Set(selected);
  return marks.flatMap(({key,hit},index)=>{
    if(!picked.has(key) || choices[key]?.locked) return [];
    const draft=choices[key]?.replacement?.trim();
    return [{position:index+1,role:key===anchor?'setup':'payoff',quote:hit.matched,
      ...(key===anchor && draft && draft!==hit.matched ? {reference:true} : {}),
      ...(draft && draft!==hit.matched ? {draft} : {})}];
  });
}

export type ThreadQuote = ReturnType<typeof threadQuotes>[number];

export function threadSuggestions(text:string, request:string, quotes:ThreadQuote[]) {
  if(!request || text.length>65536) throw Error('invalid_reply');
  const reply:unknown=JSON.parse(text);
  if(!exact(reply,['request','changes']) || reply.request!==request || !Array.isArray(reply.changes) ||
    !reply.changes.length || reply.changes.length>quotes.length) throw Error('invalid_reply');
  const sent=new Map(quotes.map(row=>[row.position,row]));
  return reply.changes.map((row:unknown)=>{
    if(!exact(row,['position','replacement','reason']) || typeof row.position!=='number') throw Error('invalid_change');
    const source=sent.get(row.position);
    if(!source || source.reference) throw Error('outside_request');
    sent.delete(row.position);
    const replacement=field(row.replacement,4096);
    const before=source.draft??source.quote;
    if(replacement===before || /[\r\n]/.test(replacement)) throw Error('invalid_replacement');
    return {position:row.position,before,replacement,reason:field(row.reason,512)};
  }).sort((a,b)=>a.position-b.position);
}

export function identityGroups(notes:NovelNote[]) {
  const groups = new Map<string,NovelNote[]>();
  for (const note of notes) {
    const moment = note.moment;
    if (!moment?.subject || !['alias','mistake','lie','reveal'].includes(moment.aspect)) continue;
    if (!groups.has(moment.subject)) groups.set(moment.subject,[]);
    groups.get(moment.subject)!.push(note);
  }
  return groups;
}

export function identityStudy(subject:string, notes:NovelNote[], locations:NoteLocation[], paths:string[]) {
  const verified = new Map(locations.map(row=>[row.id,row.current]));
  const points:Record<string,IdentityPoint> = {};
  const skipped:NovelNote[] = [];
  const page:NovelPage = {items:[],skipped:[],scanned:0,next_cursor:null};
  const groups=identityGroups(notes);
  const other=new Map<string,NovelHit[]>();
  for (const [owner,entries] of groups) {
    if (owner===subject) continue;
    for (const note of entries) {
      const hit=verified.get(note.id);
      if (!hit) continue;
      const list=other.get(hit.path) ?? [];
      list.push(hit);
      other.set(hit.path,list);
    }
  }
  for (const note of groups.get(subject) ?? []) {
    const hit = verified.get(note.id);
    if (!hit) { skipped.push(note); continue; }
    const key = markKey(hit);
    const point = points[key] ??= {notes:[],protected:false,overlap:false};
    point.notes.push(note);
    if (note.moment?.aspect==='lie' || note.moment?.aspect==='mistake') point.protected = true;
    page.items.push(hit);
  }
  const {marks} = readingMarks([page],paths);
  const session = newStudy(page,{subject,points,skipped});
  const reveals = marks.filter(row=>points[row.key].notes.some(note=>note.moment?.aspect==='reveal'));
  if (reveals.length===1) {
    session.anchor = reveals[0].key;
    session.target = session.anchor;
  }
  // 同一段有多个互相覆盖的标注时，不能通过修改长句间接改掉受保护的短句。
  let furthest:ReadingMark | undefined;
  let end = 0;
  for (const row of marks) {
    if (furthest && furthest.hit.path===row.hit.path && row.hit.offset<end) {
      points[furthest.key].overlap = points[row.key].overlap = true;
    }
    const right = row.hit.offset + [...row.hit.matched].length;
    if (other.get(row.hit.path)?.some(hit=>hit.revision===row.hit.revision && hit.offset<right &&
      hit.offset+[...hit.matched].length>row.hit.offset)) points[row.key].overlap=true;
    if (!furthest || furthest.hit.path!==row.hit.path || right>end) { furthest=row; end=right; }
  }
  for (const [key,point] of Object.entries(points)) {
    if (point.protected || point.overlap) session.choices[key] = {locked:true};
  }
  return session;
}
