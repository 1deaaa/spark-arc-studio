import type {WritingFacts} from './routeKnowledge';

export type RoleCard={name:string; fact:string; step:number};
export const tactics=['offer','wait','hold'] as const;
export type Tactic=typeof tactics[number];
export type Role={card:RoleCard; tactic:Tactic};
type Turn={speaker:string; move:'reveal'|'return'|'ask'|'refuse'|'insist'|'withdraw'; fact?:string};

// 只交给角色此刻可使用的命题，不传批注依据、其他分支或作者设定。
export function roleCards(pack:WritingFacts):RoleCard[] {
  if (pack.scope!=='current' || !Number.isSafeInteger(pack.through_step) || pack.through_step<0) return [];
  return pack.current.flatMap(item=>{
    const step=item.source_step;
    if (item.perspective!=='belief' || item.known!==true || !item.basis.trim() ||
        step===null || !Number.isSafeInteger(step) || step<0 || step>pack.through_step ||
        !item.character.trim() || !item.fact.trim()) return [];
    return [{name:item.character.trim(),fact:item.fact.trim(),step}];
  });
}

function speak(role:Role, heard?:Turn):Turn {
  const speaker=role.card.name;
  if (role.tactic==='hold') return {speaker,move:'refuse'};
  if (heard?.fact) return {speaker,move:'return',fact:role.card.fact};
  if (role.tactic==='offer') return {speaker,move:'reveal',fact:role.card.fact};
  return {speaker,move:heard?'insist':'ask'};
}

export type SpokenLine={speaker:string;text:string};
export const deliveries=['restrained','urgent','wry'] as const;

// 只选公开字段，角色底牌和后续轮次不随界面对象传播。
export function lineBrief(lines:SpokenLine[],index:number,tone:typeof deliveries[number]) {
  if (!Number.isSafeInteger(index) || index<0 || index>=lines.length) return '';
  const publicLine=({speaker,text}:SpokenLine)=>({speaker,text});
  return JSON.stringify({
    format:'sparkarc.rehearsal.line.v1',tone,
    heard:lines.slice(0,index).map(publicLine),line:publicLine(lines[index]),
  },null,2);
}

export function negotiate(first:Role, second:Role):Turn[] {
  if (first.card.name===second.card.name) return [];
  const opening=speak(first);
  const reply=speak(second,opening);
  const turns=[opening,reply];
  if (first.tactic==='wait' && reply.fact) turns.push(speak(first,reply));
  else if (opening.move==='ask' && !reply.fact) turns.push({speaker:first.card.name,move:'withdraw'});
  return turns;
}

// 只接受与当前委托逐句对应的结果，不能借返回文件替换角色、前文或语气。
export function lineCandidate(raw:string, request:string):string | null {
  if (!request || raw.length>131072) return null;
  try {
    const data=JSON.parse(raw);
    const report=data.command==='agent.line' && data.status==='completed' && data.schema_version==='1' ? data.data : data;
    const reply=report.candidate;
    if (report.status!=='completed' || typeof reply!=='string' || !reply.trim() || reply.length>512 ||
        /[\u0000-\u001f\u0085\u2028\u2029]/.test(reply)) return null;
    const brief=report.request;
    if (brief.format!=='sparkarc.rehearsal.line.v1' || !Array.isArray(brief.heard)) return null;
    const lines=[...brief.heard,brief.line];
    return lineBrief(lines,lines.length-1,brief.tone)===request ? reply.trim() : null;
  } catch {
    return null;
  }
}
