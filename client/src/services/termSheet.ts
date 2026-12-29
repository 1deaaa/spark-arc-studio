import { fetchWithAuth } from './apiClient';
import type { ChangeItem } from './changes';
import type { NovelHit, NovelPage } from './novelSearch';
import type { IdentityStudy,ReadingMark,RevisionPlan } from './revealStudy';
import { newRequestId } from '@/utils/requestId';

export const usages = ['plain','speech','narration','quote','other'] as const;
export type Usage = typeof usages[number];
export const addressRoles = ['speech','narration','quote'] as const;
type Variants = Partial<Record<typeof addressRoles[number], string>>;
export type Decision = { role:Usage; keep:boolean };
type TermMark = Pick<NovelHit,'unit_id'|'path'|'revision'|'offset'|'matched'> & Decision;
type Plan = { word:string; replacement:string; marks:TermMark[]; variants?:Variants };
type Sheet = Plan & { id:string; version:number };
export type TermSummary = Omit<Sheet,'marks'> & { count:number };
type Receipt = Pick<ChangeItem,'request_id'|'status'> & { selected:number[]|null };
export type TermReview = { sheet:Sheet; receipts:(Receipt|null)[] };

export function newTerms(word = '', first?:NovelPage) {
  return { word, boundary:'', after:'', subject:'', pages:first ? [first] : [], replacement:'', key:newRequestId(), scope:'',
    variants:{} as Variants, choices:{} as Record<string,Decision>, saved:'', origin:'' };
}

// 续审只带入作者看见的候选和称呼规则。全新的请求编号与空决定集保证不会沿用旧稿授权。
export function continueTerms(sheet:Sheet,hits:NovelHit[],scope:string) {
  const next=newTerms(sheet.word,{
    items:hits.filter(hit=>hit.matched===sheet.word),scanned:0,skipped:[],next_cursor:null,
  });
  next.origin=sheet.id;
  next.scope=scope;
  next.replacement=sheet.replacement;
  next.variants={...sheet.variants};
  return next;
}

// 先按原句确定可改范围，再筛同字形。人物得知的那句仍属旧称呼，前文不占批改名额。
export function termScope(marks:ReadingMark[],word:string,after:string) {
  const edge=after ? marks.findIndex(m=>m.key===after) : -1;
  if (after && edge<0) return {matches:[],expired:true,different:false};
  const rest=marks.slice(edge+1);
  const matches=rest.filter(m=>m.hit.matched===word);
  return {matches,expired:false,different:matches.length!==rest.length};
}

export function termsAtReveal(word:string, pages:NovelPage[], marks:ReadingMark[], boundary:string, plan:RevisionPlan,
  mode:'from'|'after'='from') {
  const session=newTerms(word);
  session.pages=pages.slice();
  if (mode==='after') session.after=boundary;
  else session.boundary=boundary;
  for (const {key} of termScope(marks,word,session.after).matches) {
    const choice=plan[key];
    if (choice?.locked || choice?.replacement!==undefined)
      session.choices[key]={keep:true,role:'plain'};
  }
  return session;
}

// 身份标记只为已核对的称呼提供候选。输出是封闭的原句集合，不按字面继续翻页搜索。
export function aliasCandidates(identity:IdentityStudy,marks:ReadingMark[],choices:RevisionPlan) {
  const names=new Map<string,ReadingMark[]>();
  for (const row of marks) {
    const point=identity.points[row.key], choice=choices[row.key];
    const word=row.hit.matched;
    if (!point || point.protected || point.overlap || choice?.locked || choice?.replacement!==undefined ||
        !point.notes.every(note=>note.moment?.aspect==='alias') || !word.trim() || /[\r\n]/.test(word)) continue;
    if (!names.has(word)) names.set(word,[]);
    names.get(word)!.push(row);
  }
  return names;
}

export function termsForAlias(subject:string,rows:ReadingMark[]) {
  const session=newTerms(rows[0].hit.matched,{
    items:rows.map(row=>row.hit),skipped:[],scanned:new Set(rows.map(row=>row.hit.path)).size,next_cursor:null,
  });
  session.subject=subject;
  return session;
}

export function addressFor(role:Usage, fallback:string, variants:Variants) {
  return role === 'plain' || role === 'other' ? fallback : variants[role] || fallback;
}

export function markedTerms(marks:ReadingMark[], choices:Record<string,Decision>):TermMark[] {
  return marks.flatMap(({key,hit}) => {
    const choice = choices[key];
    if (!choice) return [];
    const {unit_id,path,revision,offset,matched} = hit;
    return [{unit_id,path,revision,offset,matched,role:choice.role,keep:choice.keep || choice.role === 'other'}];
  });
}

// 旧清单记录的是离散决定，不能把最早和最晚两条保留项之间推断成永久保护区。
export function recheckTerms(sheet:Sheet,current:ReadingMark[]) {
  const byPosition=new Map(sheet.marks.map(mark=>[JSON.stringify([mark.path,mark.revision,mark.offset]),mark]));
  const verified=new Set<TermMark>();
  // 分页查询只能看见当页的移位候选。按去重并排除版本冲突后的实际命中重新核对。
  const matches=current.filter(row=>row.hit.matched===sheet.word);
  const counts=new Map<string,number>();
  for (const {hit} of matches) {
    const key=hit.sentence_key;
    if (key) counts.set(key,(counts.get(key)??0)+1);
  }
  const rows=matches.map(row=>{
    const {path,revision,offset,unit_id}=row.hit;
    const mark=byPosition.get(JSON.stringify([path,revision,offset]));
    if (!mark || (mark.unit_id && mark.unit_id!==unit_id)) {
      const key=row.hit.sentence_key;
      if (key && (counts.get(key)??0)>1 && row.hit.comparison==='relocated') {
        const hit={...row.hit,comparison:'repeated' as const};
        delete hit.previous_chapter;
        return {...row,hit,status:'unchecked' as const};
      }
      return {...row,status:'unchecked' as const};
    }
    verified.add(mark);
    return {...row,status:mark.keep?'kept' as const:'planned' as const};
  });
  return {rows,counts,unverified:sheet.marks.filter(mark=>mark.keep && !verified.has(mark))};
}

export function termChapters(marks:TermMark[]) {
  const rows = new Map<string,TermMark[]>();
  for (const mark of marks) {
    if (mark.keep) continue;
    const chapter = rows.get(mark.path) ?? [];
    chapter.push(mark);
    rows.set(mark.path,chapter);
  }
  return Array.from(rows,([path,edits]) => ({path,edits}));
}

export function termLimit(marks:TermMark[]) {
  return marks.length>500 || termChapters(marks).some(group=>group.edits.length>32);
}

/** 区间基于本次搜到的稳定原句，始终尊重作者已标记的用法和保留项。 */
export function planTermRange(matches:ReadingMark[], choices:Record<string,Decision>, from:string, to:string,
  role:Decision['role'], keepEarlier:boolean, mode:'rename'|'preserve'='rename') {
  const start=matches.findIndex(m=>m.key===from);
  const end=matches.findIndex(m=>m.key===to);
  if (start<0 || end<start) return null;
  const next={...choices};
  const preserveRange=mode==='preserve';
  const reverting:ReadingMark[]=[];
  let preserve=0, edit=0, skipped=0, earlierEdits=0;
  const chapters=new Set<string>();
  for (let i=0;i<=end;i++) {
    const {key,hit}=matches[i];
    if (i<start && (!keepEarlier || preserveRange)) continue;
    const existing=choices[key];
    if (existing) {
      if (preserveRange && !existing.keep && existing.role!=='other') {
        reverting.push(matches[i]);
        next[key]={...existing,keep:true};
        preserve++;
      } else {
        skipped++;
        if (i<start && !existing.keep) earlierEdits++;
      }
      continue;
    }
    const keep=preserveRange || i<start || role==='other';
    next[key]={role:i<start?'plain':role,keep};
    if (keep) preserve++;
    else {edit++;chapters.add(hit.path);}
  }
  const limit=termLimit(markedTerms(matches,next));
  return {next,start,end,preserve,edit,skipped,earlierEdits,reverting,limit,chapters:chapters.size};
}

export type JointChapter = {
  path:string; kept:number;
  issue:null|'versions'|'overlap'|'protected'|'limit'|'kept'|'separate';
  edits?:{offset:number;search:string;replacement:string}[];
  key?:string;
  receipt?:Receipt|null;
};

export function termApi(project:string, scope:string, signal:AbortSignal) {
  const base = '/api/manuscript/' + encodeURIComponent(project) + '/terms';
  async function request<T>(suffix:string,method = 'GET',body?:Plan|{keys:string[]}):Promise<T> {
    const response = await fetchWithAuth(base+suffix,{signal,cache:'no-store',method,
      headers:{'Content-Type':'application/json','X-SparkArc-Work':scope},
      body:body && JSON.stringify(body)});
    if (!response.ok) throw new Error(String(response.status));
    return response.json();
  }
  return {
    compare:(keys:string[]) => request<{items:JointChapter[]}>('/batch','POST',{keys}),
    sendChapter:(keys:string[],key:string) => request<Receipt>('/batch/submit/'+encodeURIComponent(key),'POST',{keys}),
    list:() => request<{items:TermSummary[]}>(''),
    save:(key:string,plan:Plan) => request<Sheet>('/'+encodeURIComponent(key),'PUT',plan),
    open:(key:string) => request<TermReview>('/'+encodeURIComponent(key)),
    recheck:(key:string,cursor:string) => request<NovelPage>('/'+encodeURIComponent(key)+'/recheck?cursor='+encodeURIComponent(cursor)),
    send:(key:string,index:number) => request<Receipt>('/'+encodeURIComponent(key)+'/review/'+index,'POST'),
  };
}
