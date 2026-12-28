import { trialChoice, type GameTrial, type TrialPath } from './gameTrial';
import type { ReaderCopy } from './readingLetter';

export function visitText(trial:GameTrial, index:number) {
  const {speaker,text}=trial.package.lines[trial.visits[index].at];
  return text.trim() && speaker ? speaker+' · '+text : text;
}

// 仅在本机保留段落到访问序号的对应关系。同一句对白绕回第二遍时，仍能定位到第二遍。
export function playedPassage(trial:GameTrial, path:TrialPath, first:number, through:number) {
  const {visits}=trial;
  if (!Number.isInteger(first) || !Number.isInteger(through) || first<0 || first>through ||
      first>=visits.length || through>visits.length) return null;
  const offsets:number[]=[];
  const lines:string[]=[];
  function append(text:string,index:number) {
    if (!text.trim()) return;
    lines.push(text);
    offsets.push(index);
  }
  for (let i=first;i<=through && i<visits.length;i++) {
    append(visitText(trial,i),i);
    // 预演可能已经算到结尾。只有迈到下一句或停在终态页，当前选择才是可见的过去。
    if (i===through) break;
    const edge=trialChoice(trial,path,i);
    if (edge===undefined) return null;
    if (edge) append('→ '+edge.label,i);
  }
  const copy:ReaderCopy={speaker:'',lines,branches:[],pause:lines.length};
  return lines.length ? {copy,offsets} : null;
}

// 逐项投影已看见的文字。不能把整条访问记录、目标索引、场景名或状态对象交给试读者。
export function decisionCopy(trial:GameTrial, index:number, count:number):ReaderCopy|null {
  const here=trial.visits[index];
  const current=here && trial.package.lines[here.at];
  if (!current?.choices.length || !Number.isInteger(count) || count<1 || count>12) return null;
  const first=Math.max(0,index-count+1);
  const lines=trial.visits.slice(first,index+1).map((_,i)=>visitText(trial,first+i));
  return {speaker:'',lines,pause:lines.length,
    branches:current.choices.map(({label})=>({label,lines:[],changes:[]}))};
}

export function decisionBrief(copy:ReaderCopy, version:string, prompt:string) {
  return prompt+'\n'+JSON.stringify({
    page:version.slice(0,12),lines:copy.lines,options:copy.branches.map((b,i)=>({choice:i+1,label:b.label})),
  });
}

export type Prediction = { branch:number; reason:string; expect:string; kind:'agent'|'friend' };

export function agentPrediction(raw:string, version:string, copy:ReaderCopy):Prediction {
  if (raw.length>4096) throw new Error('decision_size');
  const data=JSON.parse(raw);
  if (!data || Object.keys(data).length!==4 || data.page!==version.slice(0,12) ||
    !Number.isSafeInteger(data.choice) || data.choice<1 || data.choice>copy.branches.length ||
    [data.reason,data.expect].some(item=>typeof item!=='string' || !item.trim() || item.length>400))
    throw new Error('decision_reply');
  return {branch:data.choice-1,reason:data.reason.trim(),expect:data.expect.trim(),kind:'agent'};
}
