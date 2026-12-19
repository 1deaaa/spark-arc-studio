import { describe, expect, it } from 'vitest';
import source from '@/examples/fog-harbor/story.arc?raw';
import manifest from '@/examples/fog-harbor/manifest.json';
import routes from '@/examples/fog-harbor/routes.json';
import { parseArc, serializeToArc } from '../arcParser';
import { advanceReplay, startReplay } from '../arcReplay';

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
    let lights = 0;
    while (pos.kind === 'line' && lines.length < 64) {
      const node = pos.node;
      lines.push(node.txt);
      if (node.act?.light === 'main') lights++;
      const choice = node.opt?.length ? choices.shift() : undefined;
      if (choice && choice in manifest.facts) Object.assign(facts, manifest.facts[choice]);
      pos = advanceReplay(scenes, pos, choice ? node.opt?.findIndex(o => o.optn === choice) : undefined);
    }
    expect(pos.kind).toBe('end');
    expect(choices).toEqual([]);
    expect(lines.join('')).toContain(route.ending);
    expect(lines.filter(s => s === manifest.exercise.original)).toHaveLength(route.id === 'B2' ? 2 : 1);
    expect(lights).toBe(route.lights);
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
