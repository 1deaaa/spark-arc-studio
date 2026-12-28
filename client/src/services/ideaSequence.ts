import { parseArc, serializeToArc, type ArcScene } from './arcParser.ts';
import { compileIdea, exact, field, ideaFormat, parseIdeaFile } from './ideaFile.ts';
import { ownedItems, type StageBranch } from './excerptScene.ts';
import { questRule } from './questRules.ts';
import type { ReviewRoute } from './gameTrial';

export const sequenceFormat = 'sparkarc.sequence.v1';
export const maxActs = 5;
export type ActIdea = ReturnType<typeof parseIdeaFile>['content'] & {format:typeof ideaFormat};
export type SequenceAct = {idea:ActIdea; after:string|null};
type Count = {key:string;value:number};
export type SequenceFile = {format:typeof sequenceFormat; acts:SequenceAct[]; initial:Count[]; intent:string};
type SequenceRoute = ReviewRoute & {
  counters: Count[];
  actions: { name:string; args:string[] }[];
  marks: string[];
};

export function snapshot(value:unknown):ActIdea {
  return {format:ideaFormat,...parseIdeaFile(value).content};
}

function activeBranches(idea:ActIdea):StageBranch[] {
  return idea.fork ? idea.branches : [];
}

// 分幕作品中，在前幕拿过或消耗过的物品改由全剧背包提供，不能靠切幕恢复库存。
// 只调整编译用副本。作者仍能按单幕原有的补给规则独立试演。
export function sequenceStart(acts:SequenceAct[]) {
  const local=new Set<string>();
  const touched=new Set<string>();
  const quests=new Set<string>();
  const carried=new Set<string>();
  const initial=new Map<string,number>();
  const seen=(key:string,value:number)=>{
    if (!local.has(key) && !initial.has(key)) initial.set(key,value);
  };
  const parts=acts.map(({idea,after},index)=>{
    const branches=activeBranches(idea).map(branch=>{
      const c=branch.consequence;
      if (!c) return branch;
      const cost=c.cost.trim();
      if (cost && touched.has(cost)) {
        carried.add(cost);
        seen(cost,0);
        return {...branch,consequence:{...c,owned:true}};
      }
      return branch;
    });
    const owned=ownedItems(branches);
    for (const key of owned) seen(key,1);
    for (const {consequence:c} of branches) {
      if (!c) continue;
      if (c.cost.trim() && !owned.has(c.cost.trim())) local.add(c.cost.trim());
      for (const k of [c.reward.trim(),c.cost.trim()]) if (k) touched.add(k);
      if (c.quest) for (const {key,value} of questRule(c.quest).inputs) {
        quests.add(key);
        seen(key,value);
      }
    }
    if (after!==null && (index===acts.length-1 || !branches.some(b=>b.label.trim()===after))) {
      throw new Error('link');
    }
    return {idea,after,branches};
  });
  if ([...quests].some(key=>touched.has(key)) || quests.size+touched.size>32) throw new Error('stock');
  return {initial,carried,quests,parts};
}

function counts(state:Map<string,number>):Count[] {
  return Array.from(state,([key,value])=>({key,value}));
}

export function parseSequence(value:unknown):SequenceFile {
  if (!exact(value,['format','acts','initial','intent']) || value.format!==sequenceFormat ||
      !Array.isArray(value.acts) || value.acts.length<2 || value.acts.length>maxActs ||
      !Array.isArray(value.initial) || value.initial.length>32) throw new Error('invalid_sequence');
  const acts=value.acts.map(item=>{
    if (!exact(item,['idea','after'])) throw new Error('invalid_act');
    return {idea:snapshot(item.idea),after:item.after===null ? null : field(item.after,128)};
  });
  const {initial,quests}=sequenceStart(acts);
  const supplied=new Map<string,number>();
  for (const pair of value.initial) {
    if (!exact(pair,['key','value']) || typeof pair.key!=='string' || !initial.has(pair.key) ||
        supplied.has(pair.key) || typeof pair.value!=='number' || !Number.isInteger(pair.value) ||
        pair.value<0 || pair.value>(quests.has(pair.key) ? 3 : 2147483647)) throw new Error('stock');
    supplied.set(pair.key,pair.value);
  }
  if (supplied.size!==initial.size) throw new Error('stock');
  return {format:sequenceFormat,acts,initial:counts(supplied),intent:field(value.intent,2048,true)};
}

const sceneId = (index:number) => 'act_'+(index+1);
const followId = (index:number,branch:number) => sceneId(index)+'_branch_'+(branch+1);

function connect(idea:ActIdea,branches:StageBranch[],index:number,continues:(label:string)=>boolean,
  titles:Record<string,string>) {
  const name=sceneId(index);
  const compiled=compileIdea({...idea,branches},name);
  if (!compiled) throw new Error('invalid_act');
  titles[name]=idea.scene;
  const {scenes}=compiled;
  const last=scenes[0].dia.at(-1)!;
  if (!branches.length && continues('')) last.next=sceneId(index+1);
  for (const [i,branch] of branches.entries()) {
    const label=branch.label.trim();
    let exit=last.opt![i].dia.at(-1)!;
    if (exit.next) {
      const follow=scenes.find(scene=>scene.scene===exit.next);
      if (!follow || follow===scenes[0]) throw new Error('link');
      follow.scene=exit.next=followId(index,i);
      titles[follow.scene]=idea.scene+' · '+label;
      exit=follow.dia.at(-1)!;
    }
    if (continues(label)) exit.next=sceneId(index+1);
  }
  return compiled;
}

// 每幕最多一次选择，所有抵达同一幕的路径都经过相同的分岔位置。
// 只提示确实能在同一开局、同一入口通过的单次改选，避免把多项改动说成单一原因。
function alternateChoices(acts:SequenceAct[],routes:SequenceRoute[]) {
  const forks=acts.filter(act=>act.idea.fork);
  const alternatives=new Map<string,{scene:string;label:string;route:SequenceRoute}>();
  for (const stop of routes) {
    if (stop.stop!=='blocked' || stop.choices.length<2) continue;
    const gate=stop.choices.length-1;
    for (const route of routes) {
      if (route.choices[gate]!==stop.choices[gate] || route.stop_scene===stop.stop_scene && route.stop==='blocked') continue;
      const change=stop.choices.findIndex((label,i)=>label!==route.choices[i]);
      if (change<0 || stop.choices.some((label,i)=>i!==change && label!==route.choices[i])) continue;
      alternatives.set(stop.id,{scene:forks[change].idea.scene,label:route.choices[change],route});
      break;
    }
  }
  return alternatives;
}

// 每条路径从同一开局出发。按作者声明的交换和任务推导预期，不读取引擎试跑结果作为答案。
export function compileSequence(file:SequenceFile) {
  const {parts,quests,carried}=sequenceStart(file.acts);
  const scenes:ArcScene[]=[];
  const titles:Record<string,string>={};
  const graph=parts.map(({idea,after,branches},index)=>{
    const continues=(label:string)=>index+1<parts.length && (after===null || after===label);
    const compiled=connect(idea,branches,index,continues,titles);
    scenes.push(...compiled.scenes);
    const owned=ownedItems(branches);
    const supplies=branches.map(b=>b.consequence?.cost.trim()).filter((k):k is string=>!!k && !owned.has(k));
    return {routes:compiled.routes,branches,continues,supplies};
  });
  const arc=serializeToArc(scenes);
  if ([...arc].length>65536 || serializeToArc(parseArc(arc))!==arc) throw new Error('script');
  const initial=new Map(file.initial.map(({key,value})=>[key,value]));
  const routes:SequenceRoute[]=[];
  const stops=new Map<string,string>();
  const reached=new Set<number>();
  // 仅供作者在改稿前逐幕核对。交付路线不附带中间背包或创作副本。
  type Moment={act:number;branch:StageBranch|undefined;stock:Count[]};
  const moments=new Map<string,Moment[]>();
  type Path={id:string;choices:string[];events:string[];actions:SequenceRoute['actions']};
  function walk(index:number,path:Path,stock:Map<string,number>,previous:Moment[]) {
    const act=graph[index];
    reached.add(index);
    for (const key of act.supplies) stock.set(key,1);
    for (const [i,route] of act.routes.entries()) {
      const branch=act.branches[i];
      const change=branch?.consequence;
      const state=new Map(stock);
      const leg={...path,id:path.id+'-'+(i+1),choices:[...path.choices,...route.choices]};
      const trace=()=>[...previous,{act:index,branch,stock:counts(state)}];
      const record=(result:Path,details:Pick<SequenceRoute,'stop'|'stop_scene'|'ending'>)=>{
        moments.set(result.id,trace());
        routes.push({...result,...details,initial:file.initial,marks:[],counters:counts(state)});
      };
      if (change) {
        const cost=change.cost.trim(),reward=change.reward.trim(),event=change.event.trim();
        const quest=change.quest && questRule(change.quest);
        const scene=followId(index,i);
        const blocked=quest && quest.tests.find(test=>{
          const n=state.get(test.var);
          if (n===undefined) throw new Error('stock');
          switch (test.op) {
            case '==': return n!==test.value;
            case '!=': return n===test.value;
            case '>=': return n<test.value;
            case '<=': return n>test.value;
            default: throw new Error('invalid_quest');
          }
        });
        const denied=cost && (state.get(cost)??0)<1 ? cost : blocked?.var;
        if (denied) {
          stops.set(leg.id,denied);
          record(leg,{stop:'blocked',stop_scene:scene});
          continue;
        }
        if (event) {
          const waiting={...leg,id:leg.id+'-waiting'};
          stops.set(waiting.id,event);
          record(waiting,{stop:'event',stop_scene:scene});
          leg.events=[...leg.events,event];
        }
        if (cost) state.set(cost,state.get(cost)!-1);
        if (reward) {
          const next=(state.get(reward)??0)+1;
          if (next>2147483647) throw new Error('stock');
          state.set(reward,next);
        }
        if (quest) state.set(quest.change.key,quest.change.value);
      }
      leg.actions=[...leg.actions,...route.actions];
      if (act.continues(branch?.label.trim()??'')) walk(index+1,leg,state,trace());
      else record(leg,{ending:route.ending});
    }
  }
  walk(0,{id:'path',choices:[],events:[],actions:[]},initial,[]);
  const deliverable=reached.size===parts.length && routes.some(route=>route.ending);
  const alternatives=alternateChoices(file.acts,routes);
  return {arc,routes,stops,moments,alternatives,reached,titles,quests,carried,initial:Object.fromEntries(initial),deliverable};
}
