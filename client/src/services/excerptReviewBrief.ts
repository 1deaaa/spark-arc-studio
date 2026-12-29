import { textDigest } from '@/utils/textDigest';
import type { SavedExcerpt, SourceCheck } from './excerptDrafts';
import { excerptRows, replyLineDraft } from './excerptScene';

export function reviewRows(item:SavedExcerpt, checks:SourceCheck[]) {
  const byLine = new Map(checks.map(check=>[check.line,check]));
  return excerptRows(item.text).flatMap((row,index)=>{
    // 只有逐句同步曾将原句直接写入这一行。整段改编和相似句不能证明台词基线。
    const hit=item.line_sources?.[row.id];
    const check=byLine.get(row.id);
    if (!hit?.unit_id || !hit.body_digest || !check) return [];
    let source:string|null;
    if (check.status==='removed') source=null;
    else if (check.status==='candidate' && check.current?.unit_id===hit.unit_id &&
             check.current.matched.trim() && !/[\r\n]/.test(check.current.matched)) source=check.current.matched;
    else return [];
    return [{line:row.id,index,base:hit.matched,source,current:row.text,
      locked:!!item.locked_lines?.includes(row.id)}];
  });
}

export type ReviewRow = ReturnType<typeof reviewRows>[number];

export async function reviewUnit(item:SavedExcerpt,row:ReviewRow) {
  const hit=item.line_sources![row.line];
  // 摘要用于在本地对回信，不把项目路径、正文位置或内部稿件编号交给助手。
  const key=await textDigest(JSON.stringify([item.id,hit.unit_id,hit.offset,row.line,
    row.base,row.source,row.current,row.locked]));
  return {source_id:'source-'+key.slice(0,24),source_base:row.base,source:row.source,
    targets:[{target:'line-'+key.slice(24,48),kind:'dialogue',base:row.base,current:row.current,
      proposed:row.source,locked:row.locked}]};
}

export type ReviewUnit = Awaited<ReturnType<typeof reviewUnit>>;

export function readReviewReply(raw:string,item:SavedExcerpt,selected:Map<string,ReviewRow>) {
  if(raw.length>65536) throw new Error('size');
  const data:unknown=JSON.parse(raw);
  if(!Array.isArray(data) || !data.length || data.length>selected.size) throw new Error('count');
  const seen=new Set<string>();
  const rows=excerptRows(item.text);
  return data.map(entry=>{
    const row=selected.get(entry?.target);
    if(!row || Object.keys(entry).some(key=>!['target','reason','suggestion'].includes(key)) || seen.has(entry.target) || typeof entry.reason!=='string' ||
       !entry.reason.trim() || entry.reason.length>1200 || typeof entry.suggestion!=='string' ||
       entry.suggestion.length>8192) throw new Error('reply');
    seen.add(entry.target);
    const suggestion=entry.suggestion.trim();
    const draft=suggestion ? replyLineDraft(rows,row.index,row.current.trim(),suggestion,item.locked_lines??[],{}) : null;
    if(suggestion && (!row.source || !draft || Array.from(item.text).length - Array.from(row.current).length +
       Array.from(suggestion).length>8192)) throw new Error('suggestion');
    return {row,reason:entry.reason.trim() as string,suggestion:draft?.text};
  });
}
