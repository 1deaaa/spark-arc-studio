import { describe, expect, it } from 'vitest';

import {
  parseBeatSheetMarkup,
  parseOutlineMarkup,
  outlineBeats,
  serializeBeatSheetToMarkup,
  serializeOutlineToMarkup,
} from '../markupSerializer';


describe('结构产物 Markup 契约', () => {
  it('往返保存节拍状态变化字段', () => {
    const raw = [
      '@arc 疏离到重逢',
      '---beat 2',
      '> 类型：惊喜揭晓 | 情感目标：惊喜 | 张力：High',
      '> 前置状态：弟弟不知道哥哥已到门外',
      '> 触发：弟弟开门',
      '> 选择/行动：哥哥现身',
      '> 后置状态：兄弟重逢',
      '> 知情变化：弟弟确认哥哥归来',
      '> 因果依赖：Beat 1',
      '惊喜在开门时揭晓。',
    ].join('\n');

    const parsed = parseBeatSheetMarkup(raw);
    expect(parsed.beats[0].post_state).toBe('兄弟重逢');
    expect(parsed.beats[0].causal_dependencies).toEqual(['Beat 1']);

    const reparsed = parseBeatSheetMarkup(serializeBeatSheetToMarkup(parsed));
    expect(reparsed.beats[0].knowledge_change).toBe('弟弟确认哥哥归来');
    expect(reparsed.beats[0].trigger).toBe('弟弟开门');
  });

  it('往返保存大纲连续性契约', () => {
    const raw = [
      '## 一 · 归来',
      '### 1-1 门外',
      '> 情绪：期待 | 张力：Medium | 登场：哥哥 | 对应节拍：2 | 指引：保护信息差',
      '> 地点：弟弟家门外 | 时间：傍晚',
      '> 前置状态：弟弟不知道哥哥已经返程',
      '> 后置状态：弟弟确认哥哥已经回来',
      '> 知情前：只有哥哥知道返程计划',
      '> 知情后：兄弟二人都知道哥哥已经返家',
      '> 禁止铺垫：哥哥不得提前询问礼物或透露返程',
      '@key_dialogue 门开了。',
    ].join('\n');

    const parsed = parseOutlineMarkup(raw);
    const scene = parsed.nodes[0].children[0];
    expect(scene.beat_refs).toEqual(['2']);
    expect(scene.forbidden_setup).toContain('不得提前询问礼物');

    const reparsed = parseOutlineMarkup(serializeOutlineToMarkup(parsed));
    const reparsedScene = reparsed.nodes[0].children[0];
    expect(reparsedScene.knowledge_before).toBe('只有哥哥知道返程计划');
    expect(reparsedScene.knowledge_after).toBe('兄弟二人都知道哥哥已经返家');
    expect(reparsedScene.key_dialogues).toEqual(['门开了。']);
  });

  it('不会把带标签的节拍引用按空格拆开', () => {
    const parsed = parseOutlineMarkup([
      '## 一 · 开端',
      '### 1-1 起航',
      '> 对应节拍：[beat 1, beat 2] | 登场：周岑',
    ].join('\n'));

    expect(parsed.nodes[0].children[0].beat_refs).toEqual(['Beat 1', 'Beat 2']);
    expect(serializeOutlineToMarkup(parsed)).toContain('对应节拍：Beat 1, Beat 2');
  });

  it('会修复旧解析器写坏的节拍引用', () => {
    const parsed = parseOutlineMarkup([
      '## 一 · 开端',
      '### 1-1 起航',
      '> 对应节拍：[beat, 1] | 登场：周岑',
    ].join('\n'));

    expect(parsed.nodes[0].children[0].beat_refs).toEqual(['Beat 1']);
    expect(serializeOutlineToMarkup(parsed)).toContain('对应节拍：Beat 1');
  });
});

it('改换节拍后保留自定义引用，区分场景目标和读者感受',()=>{
  const raw='## 一 · 开端\n### 1-1 起航\n> 目标：出海 | 情感目标：如释重负 | 情绪：紧张 | 张力：Explosive | 对应节拍：Beat 1';
  const data=parseOutlineMarkup(raw);
  Object.assign(data.nodes[0].children[0],outlineBeats('[节拍 3][7]、归航'));
  const scene=parseOutlineMarkup(serializeOutlineToMarkup(data)).nodes[0].children[0];
  expect(scene).toMatchObject({beat_refs:['Beat 3','7','归航'],mapped_beats:[3,7],objective:'出海',emotional_target:'如释重负',mood:'紧张',tension:'Explosive'});
});
