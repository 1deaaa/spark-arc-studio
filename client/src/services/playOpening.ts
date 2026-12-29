import type {CompiledExcerpt,StageBranch} from './excerptScene';
import {playCases} from './gameTrial';
import {questKey, questRule} from './questRules';

export type Stock=Record<string,number>;
export interface OpeningVariant {
  label:string;
  initial:Stock;
}

export interface OpeningSession {
  initial:Stock;
  quests:string[];
  titles:Record<string,string>;
}

// 仅从开场预期的外部输入接续数值，不能在另一个项目或场景注入整份存档。
export function openingProfiles(draft:CompiledExcerpt, branches:StageBranch[], previous?:Stock) {
  const quests=new Set<string>();
  const titles:Record<string,string>={};
  for (const [i,branch] of branches.entries()) {
    titles['branch_'+(i+1)]=branch.label;
    const quest=branch.consequence?.quest;
    if (!quest) continue;
    for (const name of [quest.name,quest.requires,quest.excludes]) if (name.trim()) quests.add(questKey(name));
  }
  const keys=new Set<string>();
  const presets=draft.routes.map(route=>{
    const entries='initial' in route ? route.initial ?? [] : [];
    for (const entry of entries) keys.add(entry.key);
    return {name:route.choices[0] ?? '',initial:Object.fromEntries(entries.map(item=>[item.key,item.value])) as Stock};
  }).filter((preset,i,list)=>i===list.findIndex(item=>
    sameStock(item.initial,preset.initial)));
  const carried=Object.fromEntries(Object.entries(previous ?? {}).filter(([key])=>keys.has(key)));
  return {presets,carried,quests:[...quests],titles};
}

function sameStock(left:Stock,right:Stock) {
  return Object.keys(left).length===Object.keys(right).length &&
    Object.entries(left).every(([key,value])=>Object.hasOwn(right,key) && right[key]===value);
}

// 只解释运行时报告的第一个停留原因。建议仅补这一个输入，后面可能仍有其他门槛。
export async function compareQuestPaths(draft:CompiledExcerpt, branches:StageBranch[], initial:Stock, signal:AbortSignal) {
  const paths = await compareOpenings(draft, [{label:'',initial}], signal);
  return paths.map(({choice,outcomes}, index) => {
    const outcome = outcomes[0];
    const change = branches[index]?.consequence;
    const rule = change?.quest && questRule(change.quest);
    const blocked = outcome.status === 'blocked' || outcome.status === 'missing';
    const input = blocked && rule?.inputs.find(item => item.key === outcome.key);
    const route = draft.routes[index];
    const cost = change?.cost.trim();
    const supply = blocked && cost && outcome.key === cost && 'initial' in route
      ? route.initial?.find(item => item.key === cost) : undefined;
    const suggestion = input || supply;
    const key = rule?.change.key;
    return {
      choice, outcome, suggestion,
      task: key ? { key, before: initial[key], after: outcome.counters[key] } : undefined,
    };
  });
}

// 同一存量只走一次。不给路径注入成功用例预设的事件，作者才能看见等待的位置。
export async function compareOpenings(draft:CompiledExcerpt, options:OpeningVariant[], signal:AbortSignal) {
  const unique:OpeningVariant[]=[];
  const indices=options.map(option=>{
    const found=unique.findIndex(item=>sameStock(item.initial,option.initial));
    if (found!==-1) return found;
    return unique.push(option)-1;
  });
  const paths=draft.routes.flatMap(route=>unique.map(({initial})=>({initial,choices:route.choices,events:[]})));
  const results=await playCases(draft.arc,paths,signal);
  if (results.length!==paths.length || results.some(result=>!['end','blocked','missing','event'].includes(result.status))) {
    throw new Error('invalid_opening_results');
  }
  return draft.routes.map((route,i)=>({
    choice:route.choices[0],
    outcomes:indices.map(index=>results[i*unique.length+index]),
  }));
}
