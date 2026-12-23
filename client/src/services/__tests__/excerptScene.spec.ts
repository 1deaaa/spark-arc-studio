import { describe, expect, it } from 'vitest';
import { compileExcerpt } from '../excerptScene';
import { advanceReplay, startReplay } from '../arcReplay';

describe('选段改编', () => {
  it('默认不带原文引用，仅在作者选中时随场景导出', () => {
    const ref = { unit_id: 'a'.repeat(64), body_digest: 'b'.repeat(64), offset: 0, length: 3 };
    const plain = compileExcerpt('夜', '', '风停了。', [])!;
    const linked = compileExcerpt('夜', '', '风停了。', [], ref)!;
    expect(plain.scenes[0].passage).toBeUndefined();
    expect(linked.scenes[0].passage).toEqual(ref);
    expect(linked.scenes[0].dia).toEqual(plain.scenes[0].dia);
  });

  it('逐段演出并在末句进入不同结局', () => {
    const { scenes } = compileExcerpt('潮汐', '阿青', '听。\n\n你听见了吗？', [
      { label: '走', outcome: '天亮了。' }, { label: '留', outcome: '潮声渐近。' },
    ])!;
    const first = startReplay(scenes);
    expect(first).toMatchObject({ node: { speaker: '阿青', txt: '听。' } });
    if (first.kind !== 'line') throw Error();
    const choice = advanceReplay(scenes, first);
    if (choice.kind !== 'line') throw Error();
    expect(advanceReplay(scenes, choice, 0)).toMatchObject({ node: { txt: '天亮了。' } });
    expect(advanceReplay(scenes, choice, 1)).toMatchObject({ node: { txt: '潮声渐近。' } });
  });

  it('支持纯旁白，拒绝静默吞掉正文和损坏选项', () => {
    expect(compileExcerpt('雨', '', '下雨了。', [])?.scenes[0].dia[0].chr).toBe(-1);
    expect(compileExcerpt('雨', '', '下雨了。\n@next 海', [])).toBeNull();
    expect(compileExcerpt('雨', '', '下雨了。', [{ label: '"', outcome: '雨停' }])).toBeNull();
  });
});
