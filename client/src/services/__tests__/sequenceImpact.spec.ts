import {expect,it} from 'vitest';
import {parseSequence} from '../ideaSequence';
import {arrangeSequence,reviseSequenceText,sequenceImpact} from '../sequenceImpact';
import story from '../../examples/linked-scenes/zh-CN.sequence.json';

function run(file=parseSequence(story)){
  const result=arrangeSequence(file.acts,new Map(file.initial.map(row=>[row.key,row.value])));
  if (!result?.compiled) throw new Error('sample');
  return result;
}

it('只换文字保留入口、原玩法与不同名选项，按选择名而非槽位替换',()=>{
  const file=parseSequence(story);
  const act=file.acts[0];
  act.after=act.idea.branches[0].label;
  const draft=structuredClone(act);
  draft.after=null;
  draft.idea.branches.reverse();
  draft.idea.branches[0].label='新选项';
  draft.idea.branches[0].outcome='不应带入';
  draft.idea.branches[1].consequence!.reward='失物牌';
  draft.idea.branches[1].outcome='两张纸恰好拼成一张。';
  const edited=reviseSequenceText(act,draft)!;
  expect(edited.after).toBe(act.after);
  expect(edited.idea.branches[1]).toEqual(act.idea.branches[1]);
  expect(edited.idea.branches[0].outcome).toBe('两张纸恰好拼成一张。');
  expect(edited.idea.branches[0].consequence?.reward).toBe('旧地址');
  const impact=sequenceImpact(run(file),run({...file,acts:[edited,file.acts[1]]}));
  expect(impact.changes.every(c=>!c.game)).toBe(true);
  expect(impact.losses).toEqual([]);
});

it('单句润色仅影响经过那一选择的走法，不把等待事件重复算成一条结局',()=>{
  const edited=parseSequence(story);
  edited.acts[0].idea.branches[0].outcome='纸片终于拼在一起。';
  const impact=sequenceImpact(run(),run(edited));
  expect(impact.changes).toHaveLength(2);
  expect(impact.changes.every(change=>!change.game && change.steps[0].lines[0].now==='纸片终于拼在一起。')).toBe(true);
  expect(impact).toMatchObject({before:3,after:3,opening:[],removed:[],added:[]});
});

it('前幕改发另一件物品，后幕阻断和失去的结算都列出，预览不改变原始路线',()=>{
  const before=run(),edited=parseSequence(story);
  edited.acts[0].idea.branches[0].consequence!.reward='失物牌';
  const change=sequenceImpact(before,run(edited));
  expect(change.after).toBe(2);
  expect(change.blocked.map(c=>c.path.route.id)).toEqual(['path-1-1']);
  expect(change.losses).toContain('钥匙');
  const blocked=change.changes.find(c=>c.path.route.id==='path-1-1')!;
  expect(blocked.path.gate).toBe('旧地址');
  expect(blocked.steps[0].stock).toContainEqual({key:'旧地址',old:1,now:0});
  expect(blocked.steps[1].stock).toContainEqual({key:'钥匙',old:1,now:undefined});
  expect(before.compiled.routes.find(r=>r.id==='path-1-1')?.ending).toContain('钥匙');
  expect(before.compiled.routes[0]).not.toHaveProperty('moments');
});

it('更改接续条件显示提前结束的分支，开局缺少收据则区分失去的走法与新门槛',()=>{
  const file=parseSequence(story);
  file.acts[0].after=file.acts[0].idea.branches[0].label;
  const impact=sequenceImpact(run(),run(file));
  expect(impact.removed).toHaveLength(2);
  expect(impact.added[0].route.choices).toEqual(['把伞借给两个人']);
  file.initial[0].value=0;
  const blocked=sequenceImpact(run(),run(file));
  expect(blocked.locked).toEqual(['无人认领的门铃']);
  expect(blocked.opening).toEqual([{key:'半张收据',old:1,now:0}]);
});

it('交换按钮顺序时按玩家选择对照，不把顺序误判为丢失路线或道具',()=>{
  const file=parseSequence(story);
  file.acts[1].idea.branches.reverse();
  const impact=sequenceImpact(run(),run(file));
  expect(impact).toMatchObject({removed:[],added:[],losses:[],blocked:[]});
  expect(impact.changes).toHaveLength(4);
  expect(impact.changes.every(c=>c.steps[0].options && !c.steps[0].dialogue)).toBe(true);
});
