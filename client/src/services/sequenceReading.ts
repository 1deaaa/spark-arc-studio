import {visitText} from './decisionReading';
import {playTrial,trialChoice,trialPath,type GameTrial} from './gameTrial';
import type {compileSequence} from './ideaSequence';
import {checkedCopy} from './readingBatch';
import type {ReadingTurn} from './readingLetter';

type Sequence=ReturnType<typeof compileSequence>;
type Route=Sequence['routes'][number];

// 路线和访问编号只在作者端保留。读者的每一步仅来自实际走过的可见台词与选项。
export function projectRoute(route:Route,trial:GameTrial) {
  const path=trialPath(route);
  const last=trial.visits.at(-1);
  if (!route.ending || trial.status!=='end' || !last ||
      trial.package.lines[last.at].text!==route.ending || last.events!==path.events.length ||
      route.counters.length!==Object.keys(trial.counters).length ||
      route.counters.some(({key,value})=>trial.counters[key]!==value)) throw new Error('route_mismatch');
  const opening:string[]=[], lines:string[]=[], turns:ReadingTurn[]=[], offsets:number[]=[];
  for (let i=0;i<trial.visits.length;i++) {
    const text=visitText(trial,i);
    if (text.trim()) {
      (turns.length ? lines : opening).push(text);
      offsets.push(i);
    }
    const edge=trialChoice(trial,path,i);
    if (edge===undefined || (edge && edge.label!==route.choices[turns.length])) throw new Error('choice_mismatch');
    if (edge) turns.push({label:edge.label,at:lines.length});
  }
  if (!turns.length || turns.length!==route.choices.length) throw new Error('missing_turn');
  // 用实际访问序号标识重复经过的同一句。无源码映射的段落仍可试读，但不能附带定位。
  const positions=offsets.map(step=>{
    const {at,choices,events}=trial.visits[step];
    const line=trial.package.source_map?.locations[at]?.line;
    const scene=trial.package.lines[at].scene;
    if (!line || !scene || step>=4096 || scene.length>512) return;
    return {route:route.id,scene,step,line,choices,events};
  });
  return {positions,opening,branch:{label:route.choices.join(' → '),lines,changes:[],turns},offsets,route};
}

export async function sequenceLetter(sequence:Sequence,ids:string[],signal:AbortSignal) {
  const allowed=new Set(ids);
  const selected=sequence.routes.filter(route=>allowed.has(route.id));
  if (!selected.length || selected.length!==ids.length || selected.length>32 ||
      selected.some(route=>!route.ending || !route.choices.length)) throw new Error('invalid_selection');
  const paths:ReturnType<typeof projectRoute>[]=[];
  // 依作品顺序分配公开编号，不受勾选顺序影响。每次只保留一份完整回放。
  for (const route of selected) {
    signal.throwIfAborted();
    const trial=await playTrial(sequence.arc,trialPath(route),signal);
    signal.throwIfAborted();
    const path=projectRoute(route,trial);
    if (paths.length && JSON.stringify(paths[0].opening)!==JSON.stringify(path.opening)) throw new Error('opening_mismatch');
    paths.push(path);
  }
  const lines=paths[0].opening;
  const copy=checkedCopy({speaker:'',lines,pause:lines.length,branches:paths.map(p=>p.branch)});
  return {copy,paths};
}
