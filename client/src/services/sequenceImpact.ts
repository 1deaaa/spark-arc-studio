import {compileSequence,sequenceFormat,sequenceStart,snapshot,type SequenceAct,type SequenceFile} from './ideaSequence';

export type SequencePlan={acts:SequenceAct[];description:string;stock:Map<string,number>;
  replacement?:{index:number;original:SequenceAct}};

// 只取正文与能明确配对的文字。保留原选项次序、后续入口、任务和演出。
export function reviseSequenceText(original:SequenceAct,draft:SequenceAct) {
  const old=original.idea, next=draft.idea;
  const branches=old.branches.map(branch=>{
    if (!old.fork || !next.fork) return branch;
    const matches=next.branches.filter(b=>b.label.trim()===branch.label.trim());
    if (matches.length!==1) return branch;
    const [match]=matches;
    const result={...branch,outcome:match.outcome};
    if (branch.consequence && match.consequence)
      result.consequence={...branch.consequence,text:match.consequence.text};
    return result;
  });
  const idea=snapshot({...old,novel:next.novel,dialogue:next.dialogue,speaker:next.speaker,branches});
  if (JSON.stringify(idea)===JSON.stringify(old) || JSON.stringify(idea)===JSON.stringify(next)) return;
  return {idea,after:original.after};
}

export function arrangeSequence(acts:SequenceAct[],overrides:ReadonlyMap<string,number>) {
  if (acts.length<2) return;
  try {
    const start=sequenceStart(acts);
    for (const key of start.quests) if ((overrides.get(key)??0)>3) throw new Error('stock');
    const initial=Array.from(start.initial,([key,value])=>({key,value:overrides.get(key)??value}));
    const file:SequenceFile={format:sequenceFormat,acts,initial,intent:''};
    return {file,start,compiled:compileSequence(file)};
  } catch(error) {
    return {error:error instanceof Error && error.message==='stock' ? 'sequence.stock' : 'sequence.large'};
  }
}

type Run=Extract<ReturnType<typeof arrangeSequence>,{compiled:ReturnType<typeof compileSequence>}>;
type Route=Run['compiled']['routes'][number];

function inventory(before:Route['counters'],after:Route['counters']) {
  const a=new Map(before.map(item=>[item.key,item.value]));
  const b=new Map(after.map(item=>[item.key,item.value]));
  return [...new Set([...a.keys(),...b.keys()])].filter(key=>a.get(key)!==b.get(key))
    .map(key=>({key,old:a.get(key),now:b.get(key)}));
}

// 等待事件的短路线是同一条走法的中途检查点。比较完整走法时在发生事件的那一幕显示。
function paths(run:Run) {
  return new Map(run.compiled.routes.filter(r=>r.stop!=='event').map(route=>{
    const steps=run.compiled.moments.get(route.id)!.map(({act,branch,stock},i,all)=>{
      const {idea,branches}=run.start.parts[act];
      const denied=route.stop==='blocked' && i===all.length-1;
      const change=branch?.consequence;
      const text=[idea.speaker,idea.dialogue??idea.novel,branch?.outcome,denied?undefined:change?.text];
      const rule={cost:change?.cost.trim(),reward:change?.reward.trim(),event:change?.event.trim(),
        owned:!!change?.owned,quest:change?.quest,light:!!branch?.lightMain};
      return {scene:idea.scene,stock,text,rule,options:branches.map(b=>b.label.trim())};
    });
    return [JSON.stringify(route.choices),{route,steps,gate:run.compiled.stops.get(route.id)}] as const;
  }));
}

export function sequenceImpact(before:Run,after:Run) {
  const old=paths(before),current=paths(after);
  const added=[...current].filter(([key])=>!old.has(key)).map(([,path])=>path);
  const removed=[...old].filter(([key])=>!current.has(key)).map(([,path])=>path);
  const changes=[...current].flatMap(([key,path])=>{
    const prior=old.get(key);
    if (!prior) return [];
    const steps=Array.from({length:Math.max(path.steps.length,prior.steps.length)},(_,i)=>{
      const a=prior.steps[i],b=path.steps[i];
      const stock=inventory(a?.stock??[],b?.stock??[]);
      const lines=(a?.text??b.text).flatMap((_,index)=>{
        const old=a?.text[index],now=b?.text[index];
        return old===now ? [] : [{index,old,now}];
      });
      const dialogue=lines.length>0;
      const rule=JSON.stringify(a?.rule)!==JSON.stringify(b?.rule);
      const options=JSON.stringify(a?.options??[])!==JSON.stringify(b?.options??[]);
      return {index:i,from:a?.scene,to:b?.scene,oldRule:a?.rule,newRule:b?.rule,
        options,oldOptions:a?.options,newOptions:b?.options,stock,lines,dialogue,rule};
    }).filter(step=>step.stock.length || step.dialogue || step.rule || step.options || step.from!==step.to);
    const gate=prior.gate!==path.gate;
    if (!steps.length && !gate) return [];
    return [{prior,path,steps,game:gate || steps.some(step=>step.stock.length || step.rule || step.options)}];
  });
  // 最先展示原先能走通、现在卡住的路线。
  const blocked=changes.filter(c=>!c.prior.gate && c.path.gate);
  const priority=(c:typeof changes[number])=>!c.prior.gate && c.path.gate ? 2 : Number(c.game);
  changes.sort((a,b)=>priority(b)-priority(a));
  // 只计入同一条路最终少拿的物品。任务状态的数值大小没有得失含义。
  const losses=new Set<string>();
  for (const {prior,path} of changes) {
    for (const {key,old,now} of inventory(prior.route.counters,path.route.counters)) {
      if ((old??0)>(now??0) && !before.start.quests.has(key) && !after.start.quests.has(key)) losses.add(key);
    }
  }
  const opening=inventory(before.file.initial,after.file.initial);
  const locked=after.file.acts.filter((_,i)=>!after.compiled.reached.has(i)).map(a=>a.idea.scene);
  const endings=(run:Run)=>run.compiled.routes.filter(route=>route.ending).length;
  return {added,removed,changes,opening,locked,blocked,losses:[...losses],before:endings(before),after:endings(after)};
}
