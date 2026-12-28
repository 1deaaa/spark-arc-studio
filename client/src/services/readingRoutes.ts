import type {ReaderCopy} from './readingLetter';

// 只检查信里可见的路线。选项次序与读者看到的一致，保留首条对应路线供校样切换。
export function readingSteps(copy:ReaderCopy,index:number) {
  const current=copy.branches[index];
  const turns=current?.turns;
  if (!turns) return [];
  let candidates=copy.branches.map((route,index)=>({route,index}));
  return turns.map(({label,at},i)=>{
    const options=new Map<string,number>();
    for (const {route,index} of candidates) {
      const choice=route.turns?.[i]?.label;
      if (choice!==undefined && !options.has(choice)) options.set(choice,index);
    }
    candidates=candidates.filter(({route})=>route.turns?.[i]?.label===label);
    return {label,at,lines:current.lines.slice(at,turns[i+1]?.at),
      options:Array.from(options,([label,index])=>({label,index}))};
  });
}

function firstDifference(old:ReaderCopy, previous:number, now:ReaderCopy, current:number) {
  const before=readingSteps(old,previous);
  const after=readingSteps(now,current);
  for (let i=0;i<after.length;i++) {
    const a=before[i], b=after[i];
    const left=a.options.map(option=>option.label), right=b.options.map(option=>option.label);
    if (left.length!==right.length || left.some((value,j)=>value!==right[j])) {
      return {kind:'choices' as const,turn:i,old:left,now:right,line:b.at};
    }
    for (let j=0;j<Math.max(a.lines.length,b.lines.length);j++) {
      if (a.lines[j]!==b.lines[j]) {
        // 删除段落时定位到本步最后仍在的句子，不跳进下一次选择。
        return {kind:'text' as const,turn:i,old:a.lines.slice(j,j+1),now:b.lines.slice(j,j+1),
          line:b.at+Math.min(j,b.lines.length-1)};
      }
    }
  }
}

// 不凭结局、显示用的箭头拼接或数组序号认定是同一条路。改名按移出与加入分别列出。
export function compareReadingRoutes(old:ReaderCopy, now:ReaderCopy) {
  if (!old.branches[0]?.turns && !now.branches[0]?.turns) return;
  if ([...old.branches,...now.branches].some(route=>!route.turns)) return;
  const key=(route:ReaderCopy['branches'][number])=>JSON.stringify(route.turns!.map(turn=>turn.label));
  const remaining=new Map(old.branches.map((route,i)=>[key(route),i]));
  const added:number[]=[];
  const changed:Array<{index:number} & NonNullable<ReturnType<typeof firstDifference>>>=[];
  for (const [index,route] of now.branches.entries()) {
    const id=key(route);
    const previous=remaining.get(id);
    if (previous===undefined) {
      added.push(index);
      continue;
    }
    remaining.delete(id);
    const difference=firstDifference(old,previous,now,index);
    if (difference) changed.push({index,...difference});
  }
  return {added,removed:[...remaining.values()],changed,
    unchanged:now.branches.length-added.length-changed.length};
}
