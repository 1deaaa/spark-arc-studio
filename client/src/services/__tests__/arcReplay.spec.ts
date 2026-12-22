import { describe, expect, it } from 'vitest';
import example from './harborReplay.json';
import source from '@/examples/fog-harbor/story.arc?raw';
import manifest from '@/examples/fog-harbor/manifest.json';
import routes from '@/examples/fog-harbor/routes.json';
import { parseArc, serializeToArc } from '../arcParser';
import { advanceReplay, startReplay, inspectReplay, restoreReplay } from '../arcReplay';

describe('雾港来信的跨端路线契约', () => {
  it.each(routes)('按实际选择次序重放 $id', route => {
    const scenes = parseArc(serializeToArc(parseArc(source)));
    expect(scenes[0].guide).toBeTruthy();
    expect(scenes[0].dia[0].presentation?.bg).toBe('fog');
    expect(scenes.at(-1)?.once_key).toBe('fog_final');
    let pos = startReplay(scenes);
    const choices = [...route.choices];
    const lines: string[] = [];
    const facts = {};
    const actions: { name: string; args: string[] }[] = [];
    while (pos.kind === 'line' && lines.length < 64) {
      const node = pos.node;
      lines.push(node.txt);
      for (const [name, args] of Object.entries(node.act ?? {})) {
        actions.push({ name, args: Array.isArray(args) ? args : [args] });
      }
      const choice = node.opt?.length ? choices.shift() : undefined;
      if (choice && choice in manifest.facts) Object.assign(facts, manifest.facts[choice]);
      pos = advanceReplay(scenes, pos, choice ? node.opt?.findIndex(o => o.optn === choice) : undefined);
    }
    expect(pos.kind).toBe('end');
    expect(choices).toEqual([]);
    expect(lines.join('')).toContain(route.ending);
    expect(lines.filter(s => s === manifest.exercise.original)).toHaveLength(route.visits);
    expect(actions).toEqual(route.actions);
    expect(facts).toEqual(route.expected);
  });

  it('拒绝错误选择，不篡改旧位置', () => {
    const scenes = parseArc(source);
    const start = startReplay(scenes);
    if (start.kind !== 'line') throw Error('找不到首句');
    expect(advanceReplay(scenes, start, 1)).toMatchObject({ kind: 'invalid', reason: 'choice' });
    const next = advanceReplay(scenes, start);
    expect(start.cursor.frames[0].index).toBe(0);
    expect(next).toMatchObject({ kind: 'line', node: { speaker: '陆青' } });
  });

  it.each([['', 'missing'], ['# 乙\n[旁白]\n一\n# 乙\n[旁白]\n二', 'ambiguous']])(
    '错误目标不会静默进入下一场 %s', (ending, reason) => {
      const scenes = parseArc('# 甲\n[旁白]\n起点\n@next 乙\n' + ending);
      const pos = startReplay(scenes);
      if (pos.kind !== 'line') throw Error('缺少起点');
      expect(advanceReplay(scenes, pos)).toEqual({ kind: 'invalid', reason });
    },
  );
});

describe('稿件路线复现', () => {
  const scenes = parseArc('# 门\n[旁白]\n再次到访\n@next 门');

  it('自环按访问次序定位，复制的记录与运行中数组分离', () => {
    const record = { format: 'sparkarc.route.v1', revision: 'one', steps: [null, null] };
    const restored = restoreReplay(scenes, 'one', record);
    record.steps.pop();
    expect(inspectReplay(scenes, restored!)?.history.map(entry => entry.visit)).toEqual([1, 2, 3]);
    expect(restoreReplay(scenes, 'two', record)).toBeNull();
    expect(restoreReplay(scenes, '', { ...record, revision: '' })).toBeNull();
  });

  it('不接受伪造选项、旧协议和超长记录', () => {
    for (const steps of [[0], ['1'], [false], [null, -1], Array(4097).fill(null)]) {
      expect(restoreReplay(scenes, 'one', { format: 'sparkarc.route.v1', revision: 'one', steps })).toBeNull();
    }
    expect(restoreReplay(scenes, 'one', { revision: 'one', steps: [] })).toBeNull();
  });
});

it('与服务端共用 B2 每一步的地址和访问次数', () => {
  const run = inspectReplay(parseArc(source), example.steps);
  expect(run?.position.kind).toBe('end');
  expect(run?.history.map(stop => stop.visit)).toEqual(example.visits);
  expect(run?.history.map(({ position: { cursor } }) => [
    cursor.scene, ...cursor.frames.flatMap(f => f.via === undefined ? [f.index] : [f.via, f.index]),
  ])).toEqual(example.addresses);
});
