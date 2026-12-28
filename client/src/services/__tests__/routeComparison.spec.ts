import {expect,it} from 'vitest';
import {parseArc} from '../arcParser';
import {compareWalks} from '../routeComparison';

const scenes=parseArc(`# 港口
[甲]
走哪条路
<choice>
  <opt text="走">
    [甲]
    快走
  </opt>
  <opt text="走">
    [甲]
    快走
    [乙]
    你先走
  </opt>
</choice>
[乙]
到家了`);

it('同名选项和同文不同句不算重遇，按各自步数标出后来的同一节点',()=>{
  expect(compareWalks(scenes,[0,null],[1])).toMatchObject({kind:'fork',shared:undefined});
  expect(compareWalks(scenes,[0,null],[1,null,null])).toMatchObject({
    kind:'fork',at:0,paths:[{number:1},{number:2}],
    shared:{text:'到家了',current:2,saved:3},
  });
});

it('区分进度差、同路和无效记录',()=>{
  expect(compareWalks(scenes,[],[1])?.kind).toBe('longer');
  expect(compareWalks(scenes,[0],[])?.kind).toBe('shorter');
  expect(compareWalks(scenes,[1],[1])?.kind).toBe('same');
  expect(compareWalks(scenes,[2],[0])).toBeNull();
});
