import { describe, expect, it } from 'vitest';

import { parseArc, serializeToArc } from '@/services/arcParser';

describe('ARC 演出提示协议', () => {
  it('解析 @show，忽略旧的 @presentation，并把废弃视觉指令静默丢弃', () => {
    const scenes = parseArc([
      '# 雨夜',
      '[旁白]',
      '雨落在玻璃上。',
      '@show bg:bg_rainy_window',
      '@show img:雨夜窗边，低机位，中景',
      '@presentation bg:legacy_ignored',
      '@presentation illustration_prompt:legacy_prompt_ignored',
      '@act sound:rain_loop',
      '[林澈]',
      '别回头。',
      '@act bg:bg_legacy',
      '@act sprite:sprite_legacy',
      '@web bg:bg_deprecated',
      '@web illustration_prompt:废弃描述',
      '@unknown visual:ignored',
    ].join('\n'));

    const [first, second] = scenes[0].dia;
    expect(first.presentation).toEqual({
      bg: 'bg_rainy_window',
      img: '雨夜窗边，低机位，中景',
    });
    expect(first.act).toEqual({ sound: 'rain_loop' });
    expect(second.presentation).toBeUndefined();
    expect(second.act).toBeUndefined();
    expect(second.txt).toBe('别回头。');

    const serialized = serializeToArc(scenes);
    expect(serialized).toContain('@show bg:bg_rainy_window');
    expect(serialized).toContain('@show img:雨夜窗边，低机位，中景');
    expect(serialized).toContain('@act sound:rain_loop');
    expect(serialized).not.toContain('@presentation');
    expect(serialized).not.toContain('@web');
    expect(serialized).not.toContain('@act bg:');
    expect(serialized).not.toContain('@act sprite:');
    expect(serialized).not.toContain('legacy_ignored');
    expect(serialized).not.toContain('废弃描述');
  });

  it('保留 pending 演出构思标记并可序列化', () => {
    const scenes = parseArc([
      '# 高潮',
      '[旁白]',
      '门在身后合上。',
      '@show pending:true',
    ].join('\n'));

    expect(scenes[0].dia[0].presentation?.pending).toBe('true');
    expect(serializeToArc(scenes)).toContain('@show pending:true');
  });
});

it('场景引言遇到元数据结束，保留互动按钮与一次性标记', () => {
  const scenes = parseArc('# 站台\n@intro 欢迎\n第二行\n@meta button_text:进站\n@meta once_key:first\n[旁白]\n灯亮');
  expect(scenes[0]).toMatchObject({ intro: '欢迎\n第二行', button_text: '进站', once_key: 'first' });
  expect(parseArc(serializeToArc(scenes))[0]).toMatchObject({ intro: '欢迎\n第二行', button_text: '进站', once_key: 'first' });
});

it('改句往返保留旧式隐藏标记、零优先级、空条件和进度动作', () => {
  const scenes = parseArc('# 门\n@meta hidden:no\n@meta priority:0\n@meta conditions:{}\n' +
    '@meta effects:[{"op":"set","key":"door","value":false}]\n[旁白]\n开场\n@act progress:main\n@show bg:dawn');
  scenes[0].dia[0].txt = '出发';
  expect(parseArc(serializeToArc(scenes))[0]).toMatchObject({
    hiden: false, priority: 0, conditions: {}, effects: [{ op: 'set', key: 'door', value: false }],
    dia: [{ txt: '出发', act: { progress: 'main' }, presentation: { bg: 'dawn' } }],
  });
});
