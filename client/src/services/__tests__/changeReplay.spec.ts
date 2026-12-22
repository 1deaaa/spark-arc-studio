import { expect, it } from 'vitest';
import { inspectReplay } from '../arcReplay';
import { planChangeReplay } from '../changeReplay';

const original = `# 序
[旁白]
起点
<choice>
  <opt text="回头">
    [旁白]
    同一句
    @next 序
  </opt>
  <opt text="前进">
    [旁白]
    同一句
    @next 终
  </opt>
</choice>
# 暗室
[旁白]
无人
# 终
[旁白]
到了`;
const candidate = original.replace('同一句\n    @next 终', '新台词\n    @next 终')
  .replace('无人', '独白').replace('到了', '终点');
const data = { original, candidate, current: candidate, stale: false, status: 'committed' as const };
const entries = [
  { scene: '序', line: 12, choices: ['前进'] },
  { scene: '暗室', line: 18, choices: [] },
  { scene: '终', line: 21, choices: [] },
];

it('按位置进入重复台词的正确分支，跨场跳转，绕过自环，标记不可达台词', () => {
  const plan = planChangeReplay(data, entries)!;
  expect(plan.changes.map(c => c.steps?.())).toEqual([[1], undefined, [1, null]]);
  const run = inspectReplay(plan.scenes, plan.changes[2].steps!());
  expect(run?.choices).toEqual(['前进']);
  expect(run?.history.map(step => step.position.node.txt)).toEqual(['起点', '新台词', '终点']);
});

it('仅采纳一行时只回放该行，过期或不匹配的路径拒绝定位', () => {
  const partial = { ...data, candidate: original.replace('到了', '终点') };
  expect(planChangeReplay(partial, entries)).toBeNull();
  expect(planChangeReplay(partial, [entries[2]])?.changes[0].steps?.()).toEqual([1, null]);
  expect(planChangeReplay(data, [{ ...entries[0], choices: ['回头'] }, ...entries.slice(1)])).toBeNull();
});
