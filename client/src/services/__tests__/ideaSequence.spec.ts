import {expect,it} from 'vitest';
import {compileSequence,parseSequence,sequenceStart} from '../ideaSequence';
import story from '../../examples/linked-scenes/zh-CN.sequence.json';

it('四语样稿共用一组可试玩的路线，支线可以提前结束',()=>{
  const samples=import.meta.glob('../../examples/linked-scenes/*.sequence.json',{eager:true,import:'default'});
  expect(Object.keys(samples)).toHaveLength(4);
  for (const sample of Object.values(samples)) {
    const file=parseSequence(sample);
    const original=compileSequence(file);
    expect(original.routes.map(r=>r.id)).toEqual(['path-1-1-waiting','path-1-1','path-1-2','path-2-1','path-2-2']);
    const first=file.acts[0];
    expect(original.alternatives.get('path-2-1')).toMatchObject({
      scene:first.idea.scene,label:first.idea.branches[0].label,route:{id:'path-1-1-waiting'},
    });
    first.after=first.idea.branches[0].label;
    const linked=compileSequence(parseSequence(file));
    expect(linked.routes).toHaveLength(4);
    expect(linked.routes.at(-1)?.ending).toBe(first.idea.branches[1].outcome);
    expect(parseSequence(sample).acts[0].after).toBeNull();
  }
});

it('没接任务就不能交差，改稿不会偷偷补发消耗过的物品',()=>{
  const file=parseSequence(story);
  const quest={name:'认领',requires:'',excludes:''};
  const a=file.acts[0].idea.branches[0].consequence!;
  const b=file.acts[1].idea.branches[0].consequence!;
  a.quest={...quest,step:'accept'};
  b.quest={...quest,step:'complete'};
  a.owned=false;
  b.owned=false;
  b.cost='';
  file.initial=[{key:'quest.认领',value:0}];
  const run=compileSequence(parseSequence(file));
  expect(run.stops.get('path-2-1')).toBe('quest.认领');
  expect(run.routes.find(r=>r.id==='path-1-1')!.counters).toContainEqual({key:'quest.认领',value:2});
  b.cost=a.cost;
  expect([...sequenceStart(file.acts).initial]).toEqual([['quest.认领',0]]);
  expect(compileSequence(file).stops.get('path-1-1')).toBe(a.cost);
  expect(b.owned).toBe(false);
});

it('入口和开局严格校验，直线剧情可连接，走不通的编排不能交付',()=>{
  const file=parseSequence(story);
  expect(()=>parseSequence({...file,initial:[file.initial[1],file.initial[1]]})).toThrow();
  file.acts[0].after='不存在';
  expect(()=>parseSequence(file)).toThrow();
  file.acts[0].after=file.acts[0].idea.branches[0].label;
  file.initial[0].value=0;
  expect(compileSequence(file).deliverable).toBe(false);
  file.acts[0].idea.fork=false;
  file.acts[0].after=null;
  file.initial=[{key:'旧地址',value:1}];
  const run=compileSequence(parseSequence(file));
  expect(run.deliverable).toBe(true);
  expect(run.routes).toHaveLength(3);
});

it('必须同时改两处选择时不推荐单次改选',()=>{
  const file=parseSequence(story);
  const middle=structuredClone(file.acts[0]);
  const first=file.acts[0].idea.branches[0].consequence!;
  first.reward='信封';
  const exchange=middle.idea.branches[0].consequence!;
  exchange.cost='信封';
  file.acts.splice(1,0,middle);
  file.initial.push({key:'信封',value:0});
  const result=compileSequence(parseSequence(file));
  expect(result.stops.get('path-2-2-1')).toBe('旧地址');
  expect(result.alternatives.has('path-2-2-1')).toBe(false);
  expect(result.alternatives.get('path-1-2-1')?.route.id).toBe('path-1-1-1-waiting');
});
