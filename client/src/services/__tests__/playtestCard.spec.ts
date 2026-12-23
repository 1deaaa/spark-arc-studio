import { describe, expect, it } from 'vitest';
import { describePoint, encodeCard, readCard } from '../playtestCard';

const stories = [{ scene_name: '雾港', dlg: [{ opt: [
  { optn: '离岸', dia: [{ txt: '未走过的结局' }] },
  { optn: '留下', dia: [{ opt: [{ optn: '读信', dia: [{ txt: '潮水来了', thought: '私有构思' }] }] }] },
] }] }];
const point = { sceneIndex: 0, dialogueIndex: 0, branch: [{ via: 1, index: 0 }, { via: 0, index: 0 }] };

describe('试玩反馈卡', () => {
  it('只携带当前分支的位置和节选，从原快照恢复选择，不携带分支树或玩家历史', () => {
    const view = describePoint(stories, point)!;
    const raw = encodeCard('snapshot', { ...point, branch: point.branch.map(b => ({ ...b, list: stories })) },
      'logic', '舟还没来', view.quote);
    expect(raw).not.toMatch(/未走过|私有构思|留下|读信/);
    expect(readCard(raw, 'snapshot', stories)).toEqual({
      point, kind: 'logic', note: '舟还没来', scene: '雾港', choices: ['留下', '读信'], quote: '潮水来了',
    });
    expect(readCard(raw, 'other', stories)).toBe('mismatch');
    expect(readCard(raw.replace('潮水来了', '改写'), 'snapshot', stories)).toBeNull();
  });

  it('越界或损坏的分支不回退到主线', () => {
    const raw = encodeCard('snap', { ...point, branch: [{ via: 5, index: 0 }] }, 'blocked', '', '');
    expect(readCard(raw, 'snap', stories)).toBeNull();
    expect(readCard('not json', 'snap', stories)).toBeNull();
  });
});
