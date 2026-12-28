import { it, expect } from 'vitest';
import { parseArc, serializeToArc } from '../arcParser';
import { changeBeat, readBeats, type BeatKind } from '../sceneBeats';

it('用物品与事件创作，读回时保留规则顺序，不引入旧版字段', () => {
  const scene = parseArc('# 码头\n[旁白]\n渡船已到。')[0];
  function add(kind: BeatKind, name:string, amount = 1) {
    Object.assign(scene, changeBeat(scene,{kind,name,amount}));
  }
  add('need','船票');
  add('take','船票');
  add('give','信任',2);
  add('event','渡船到岸');
  add('once','第一次渡河');
  const raw = serializeToArc([scene]);
  expect(raw).not.toMatch(/@meta (priority|hiden)/);
  const copy = parseArc(raw)[0];
  expect(copy.conditions).toEqual({all:[{var:'船票',op:'>=',value:1}]});
  expect(copy.effects).toEqual([{key:'船票',op:'add',value:-1},{key:'信任',op:'add',value:2}]);
  expect(readBeats(copy).rows.map(row=>row.kind)).toEqual(['event','need','take','give','once']);
  expect(changeBeat(copy,readBeats(copy).rows[2],0,true)).toEqual({effects:[{key:'信任',op:'add',value:2}]});
});

it('复杂规则不能被简单编辑器覆盖，仍可单独调整其他字段', () => {
  const scene = parseArc('# 雨\n[旁白]\n停了。')[0];
  scene.conditions = {any:[{var:'key',value:true}]};
  expect(readBeats(scene).complex).toEqual(['conditions']);
  expect(() => changeBeat(scene,{kind:'need',name:'钥匙',amount:1})).toThrow();
  expect(changeBeat(scene,{kind:'give',name:'钥匙',amount:1})).toEqual({effects:[{key:'钥匙',op:'add',value:1}]});
  expect(() => changeBeat(scene,{kind:'give',name:'钥匙',amount:1.5})).toThrow();
});
