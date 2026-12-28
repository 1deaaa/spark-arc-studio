// 状态由宿主从真实存档提供。这里的初值只用于交接时的独立复现。
export const questStates = ['available','active','done','failed'] as const;
export const transitions = {
  accept: [0,1],
  complete: [1,2],
  fail: [1,3],
  retry: [3,1],
  repeat: [2,1],
} as const;
export type QuestStep = {
  name:string;
  step:keyof typeof transitions;
  requires:string;
  excludes:string;
};
const prefix='quest.';
export const questKey = (name:string) => prefix + name.trim();
export const questName = (key:string) => key.slice(prefix.length);

export function validQuest(q:QuestStep) {
  const names = [q.name,q.requires,q.excludes].map(s=>s.trim()).filter(Boolean);
  return !!q.name.trim() && Object.hasOwn(transitions,q.step) && new Set(names).size===names.length &&
    names.every(name => name.length<=48 && !/[\r\n<>@#]/.test(name));
}

export function questRule(q:QuestStep) {
  const [before,after] = transitions[q.step];
  const key = questKey(q.name);
  const tests = [{var:key,op:'==',value:before as number}];
  const inputs = [{key,value:before as number}];
  // 负例仅改变一个外部条件，不能把任务未接取和缺少物品混成同一次停留。
  const blocked = [{id:'quest',key,value:after as number}];
  if (before !== 0) blocked.push({id:'unstarted',key,value:0});
  if (q.requires.trim()) {
    const dependency = questKey(q.requires);
    tests.push({var:dependency,op:'==',value:2});
    inputs.push({key:dependency,value:2});
    blocked.push({id:'requires',key:dependency,value:1});
  }
  if (q.excludes.trim()) {
    const rival = questKey(q.excludes);
    tests.push({var:rival,op:'>=',value:0},{var:rival,op:'<=',value:3},{var:rival,op:'!=',value:1});
    inputs.push({key:rival,value:0});
    blocked.push({id:'excludes',key:rival,value:1});
  }
  return { tests, inputs, blocked, change:{key,op:'set' as const,value:after} };
}

// 试演取实际的停留变量，开发回执按同一条验收路线的输入值回看。
export function questBlock(q:QuestStep, initial:Record<string,number>) {
  const rule = questRule(q);
  const issue = rule.blocked.find(s=>initial[s.key]===s.value);
  if (!issue) return;
  const name = issue.id === 'requires' ? q.requires : issue.id === 'excludes' ? q.excludes : q.name;
  return {key:issue.key, name, state:questStates[issue.value]};
}
