import { compileExcerpt, type CompiledExcerpt, type StageBranch } from './excerptScene.ts';
import { questBlock } from './questRules.ts';
import type { ReviewRoute } from './gameTrial';
import { exact, field, readConsequence } from './ideaFile.ts';

export type BranchCompiler = (branches:StageBranch[])=>CompiledExcerpt|null;

export interface BranchProposal {
  index: number;
  reason: string;
  next: StageBranch;
}

// 仅接收作者能在页面直接审阅的字段。保留原分支的动作和其他宿主信息。
export function readBranchChanges(value: unknown, choices: string[], textOnlyIndex?:number) {
  if (!exact(value, ['format', 'baseline', 'changes']) || value.format !== 'sparkarc.proposal.v1' ||
      !Array.isArray(value.changes) || !value.changes.length || value.changes.length > choices.length) {
    throw new Error('invalid_proposal');
  }
  const seen = new Set<number>();
  return value.changes.map((change: unknown) => {
    if (!exact(change, ['choice', 'reason', 'label', 'outcome'], ['consequence'])) throw new Error('invalid_change');
    const index = choices.findIndex(choice => choice === change.choice);
    if (index < 0 || seen.has(index)) throw new Error('unknown_choice');
    seen.add(index);
    if (textOnlyIndex !== undefined && (index!==textOnlyIndex ||
        (Object.hasOwn(change,'consequence') && !exact(change.consequence,['text'])))) {
      throw new Error('outside_text_request');
    }
    const c = change.consequence;
    const consequence = c == null ? c : exact(c,['text']) ? {text:field(c.text,2048)} : readConsequence(c);
    return {index, reason:field(change.reason,512), label:field(change.label,128),
      outcome:field(change.outcome,2048), consequence};
  });
}

export function parseProposals(value: unknown, branches: StageBranch[], textOnlyIndex?:number, scope?:string[]): BranchProposal[] {
  const choices=branches.map(branch=>branch.label.trim());
  return readBranchChanges(value,choices,textOnlyIndex).map(({index,reason,label,outcome,consequence:c})=>{
    if(scope && !scope.includes(choices[index])) throw new Error('outside_route');
    const next = {...branches[index],label,outcome};
    // 文字委托省略后续时沿用整条规则，只改后续台词也不必重写任务与物品。
    if (c === null) delete next.consequence;
    else if (c && !('event' in c)) {
      if (!next.consequence) throw new Error('missing_consequence');
      next.consequence={...next.consequence,text:c.text};
    } else if (c !== undefined) next.consequence = c;
    return { index, next, reason };
  });
}

export function changesGameplay(a:StageBranch, b:StageBranch) {
  const old=a.consequence;
  const next=b.consequence;
  if (!old || !next) return old!==next;
  return old.cost!==next.cost || old.event!==next.event || old.reward!==next.reward ||
    !!old.owned!==!!next.owned || !!old.quest!==!!next.quest ||
    (['name','step','requires','excludes'] as const).some(key=>old.quest?.[key]!==next.quest?.[key]);
}

// 新增或移除后续都会改变可到达的场景。未同意玩法变更时保留原分支的完整后续结构。
export function dialogueOnly(old:StageBranch, next:StageBranch):StageBranch {
  const result={...old,label:next.label,outcome:next.outcome};
  if (old.consequence && next.consequence) {
    result.consequence={...old.consequence,text:next.consequence.text};
  }
  return result;
}

export function proposedBranches(branches: StageBranch[], changes: BranchProposal[], selected: number[]) {
  const result = branches.slice();
  for (const change of changes) if (selected.includes(change.index)) result[change.index] = change.next;
  // 复用试演的往返检查，避免两个单独有效的改名组合后出现重名，或正文被解释为指令。
  return compileExcerpt('预检', '', '预检', result) ? result : null;
}

// 从已编译路线还原各个独立停留条件。只取本选项涉及的键，不转交其他分支的背包。
export function branchStops(branch:StageBranch, routes:readonly unknown[]) {
  const c=branch.consequence;
  const stops:({missing_item:string}|{waiting_for:string}|{quest:string;state:string})[]=[];
  if(!c) return stops;
  for(const raw of routes) {
    const route=raw as ReviewRoute;
    if(route?.choices?.[0]!==branch.label.trim()) continue;
    if(route.stop==='event' && c.event.trim()) stops.push({waiting_for:c.event.trim()});
    if(route.stop!=='blocked' || !Array.isArray(route.initial)) continue;
    const stock=Object.fromEntries(route.initial.map(({key,value})=>[key,value]));
    const block=c.quest && questBlock(c.quest,stock);
    if(block) stops.push({quest:block.name,state:block.state});
    else if(c.cost.trim() && stock[c.cost.trim()]===0) stops.push({missing_item:c.cost.trim()});
  }
  return stops;
}

// 只投影作者选中的单条分支。玩法作为只读背景，不把动作、主线或原稿传给助手。
export function branchLetter(branch:StageBranch, baseline:string, intent:string, request:string, routes:readonly unknown[]) {
  const c=branch.consequence;
  const quest=c?.quest;
  const context={
    intent:intent.trim(),stops:branchStops(branch,routes),
    rules:c ? {event:c.event,cost:c.cost,reward:c.reward,owned:!!c.owned,
      quest:quest && {name:quest.name,step:quest.step,requires:quest.requires,excludes:quest.excludes}} : null,
  };
  const template={format:'sparkarc.proposal.v1',baseline,changes:[{
    choice:branch.label.trim(),reason:'',label:branch.label,outcome:branch.outcome,
    ...(c && {consequence:{text:c.text}}),
  }]};
  return [request,JSON.stringify(context,null,2),JSON.stringify(template,null,2)].join('\n\n');
}
