import { expect, it } from 'vitest';
import { inspectReplay, replayRecordedPath, replayTrace, replayDifference } from '../arcReplay';
import { parseArc } from '../arcParser';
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

it('改稿预演按原路线重算回环，保留停留步数并拒绝已变更的选项', () => {
  const scenes = parseArc(original);
  const steps = [0, null, 0, null, 1];
  const trace = replayTrace(scenes, inspectReplay(scenes, steps)!);
  const saved = { format: 'sparkarc.route.v1' as const, revision: 'base', index: 3, trace, steps };
  const run = replayRecordedPath(parseArc(candidate), saved)!;
  expect(run.history[run.index].visit).toBe(2);
  expect(run.history.at(-1)?.position.node.txt).toBe('新台词');
  expect(replayRecordedPath(parseArc(candidate.replace('前进', '向前')), saved)).toBeNull();
});

it('只沿旧选择核对到首个变化，遇到坏记录或无结构改动时不猜位置',()=>{
  const scenes=parseArc(original);
  const steps=[0,null,1,null,null];
  const saved={format:'sparkarc.route.v1' as const,revision:'base',index:1,steps,
    trace:replayTrace(scenes,inspectReplay(scenes,steps)!)};
  expect(replayDifference(parseArc(candidate),saved)).toBeNull();
  expect(replayDifference(parseArc(original.replace('@next 终','@next 暗室')),saved))
    .toMatchObject({at:3,scene:'序',reason:'jump',path:[0,null,1]});
  expect(replayDifference(parseArc(original.replace('前进','上船')),saved))
    .toMatchObject({at:0,reason:'options',choice:'回头',path:[]});
  expect(replayDifference(scenes,{...saved,trace:'bad'})).toBeNull();
});

it('按位置进入重复台词的正确分支，跨场跳转，绕过自环，标记不可达台词', () => {
  const plan = planChangeReplay(data, entries)!;
  expect(plan.changes.map(c => c.steps?.())).toEqual([[1], undefined, [1, null]]);
  expect(plan.changes[0].cursor).toEqual({ scene: 0, frames: [{ index: 0 }, { index: 0, via: 1 }] });
  expect(plan.changes[0].next).toBe('终');
  expect(plan.changes[1].cursor).toBeUndefined();
  const run = inspectReplay(plan.scenes, plan.changes[2].steps!());
  expect(run?.choices).toEqual(['前进']);
  expect(run?.history.map(step => step.position.node.txt)).toEqual(['起点', '新台词', '终点']);
});

it('改句只关联所在场的条件、本句演出和动作', () => {
  const text = '# 门口\n@meta conditions:{"key":true}\n[旁白]\n开门\n@show bg:night\n@act unlock:gate\n[旁白]\n进门\n@act sound:bell';
  const plan = planChangeReplay({ ...data, original: text, candidate: text.replace('开门', '推门') },
    [{ scene: '门口', line: 4, choices: [] }])!;
  expect(plan.changes[0]).toMatchObject({
    rules: [['conditions', { key: true }]], cues: [['bg', 'night']], actions: [['unlock', 'gate']],
  });
});

it('仅采纳一行时只回放该行，过期或不匹配的路径拒绝定位', () => {
  const partial = { ...data, candidate: original.replace('到了', '终点') };
  expect(planChangeReplay(partial, entries)).toBeNull();
  expect(planChangeReplay(partial, [entries[2]])?.changes[0].steps?.()).toEqual([1, null]);
  expect(planChangeReplay(data, [{ ...entries[0], choices: ['回头'] }, ...entries.slice(1)])).toBeNull();
});
