import type {SpeakerLine} from './changes';
import {exact,field} from './ideaFile';

export type PolishDraft={
  id:string; base:string; speaker:string; lines:SpeakerLine[];
};

export type ReadingLine={
  speaker:string; line:Omit<SpeakerLine,'replacement'>; startsPassage:boolean;
};

// 只保留选中句的相邻对白。按剧本顺序合并重叠片段，不把不同选项拼成一场。
export function readingPassages(lines:ReadingLine[],selected:SpeakerLine[]) {
  const indices=new Map(selected.map((line,index)=>[line.scene_index+'-'+line.ordinal,index+1]));
  const passages:{speaker:string;text:string;n?:number}[][]=[];
  let last=-2;
  lines.forEach(({line},i)=>{
    if (!indices.has(line.scene_index+'-'+line.ordinal)) return;
    const start=lines[i].startsPassage?i:i-1;
    const end=lines[i+1] && !lines[i+1].startsPassage?i+1:i;
    for (let j=Math.max(last+1,start);j<=end;j++) {
      const row=lines[j];
      if (j!==last+1 || row.startsPassage) passages.push([]);
      passages.at(-1)!.push({speaker:row.speaker,text:row.line.search,
        n:indices.get(row.line.scene_index+'-'+row.line.ordinal)});
      last=j;
    }
  });
  return passages;
}

export function validDialogue(text:string) {
  return text.length<=4096 && !!text.trim() && !/[\r\n<\0\v\f\x1c-\x1e\x85\u2028\u2029]/.test(text) &&
    !/^(@|\[|#|__CHOICE_)/.test(text.trim());
}

// 本地保留路径、分支和提案地址。助手只需回传本次编号与改句。
export function polishBrief(draft:PolishDraft,instruction:string,goal:string) {
  const {id,speaker,lines}=draft;
  return [instruction,JSON.stringify({id,speaker,goal,
    lines:lines.map((line,i)=>({n:i+1,text:line.search}))}),
    JSON.stringify({id,edits:[{n:1,text:'…'}]})].join('\n');
}

export function polishSuggestions(draft:PolishDraft,raw:string) {
  if (raw.length>180000) throw new Error('size');
  const data:unknown=JSON.parse(raw.trim().replace(/^```(?:json)?\s*([\s\S]*?)\s*```$/i,'$1'));
  if (!exact(data,['id','edits']) || data.id!==draft.id || !Array.isArray(data.edits) ||
      !data.edits.length || data.edits.length>draft.lines.length) throw new Error('invalid_reply');
  const seen=new Set<number>();
  return data.edits.map(item=>{
    if (!exact(item,['n','text']) || typeof item.n!=='number' || !Number.isInteger(item.n) ||
        item.n<1 || item.n>draft.lines.length || seen.has(item.n)) throw new Error('invalid_line');
    seen.add(item.n);
    const original=draft.lines[item.n-1];
    const text=field(item.text,4096);
    const replacement=text.trim();
    if (replacement==='…' || !validDialogue(text) || original.search===replacement)
      throw new Error('invalid_text');
    return {n:item.n,line:{...original,replacement}};
  }).sort((a,b)=>a.n-b.n);
}
