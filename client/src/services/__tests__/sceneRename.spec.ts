import { describe, expect, it } from 'vitest';
import { parseArc } from '../arcParser';
import { applySceneRename, previewSceneRename } from '../sceneRename';

const story = `# 门
[旁白]
去灯塔
<choice>
  <opt text="进去">
    [旁白]
    雾
    @next 灯塔
  </opt>
</choice>
# 灯塔
[旁白]
灯塔
@next 灯塔`;

describe('蓝图改名', () => {
  it('更新嵌套跳转和自环，保留同名正文', () => {
    const scenes = parseArc(story);
    const plan = previewSceneRename(scenes, scenes[1]);
    expect(plan.jumps).toHaveLength(2);
    expect(applySceneRename(scenes, plan, '塔楼', [])).toBeNull();
    expect(plan.jumps.map(j => j.node.next)).toEqual(['塔楼', '塔楼']);
    expect(scenes[1].dia[0].txt).toBe('灯塔');
  });

  it('重名时逐条分配，缺少决定时不改动', () => {
    const scenes = parseArc(story + '\n# 灯塔\n[旁白]\n第二座');
    const plan = previewSceneRename(scenes, scenes[2]);
    expect(applySceneRename(scenes, plan, '塔楼', [true])).toBe('unassigned');
    expect(JSON.stringify(scenes)).toBe(plan.snapshot);
    expect(applySceneRename(scenes, plan, '塔楼', [true, false])).toBeNull();
    expect(plan.jumps.map(j => j.node.next)).toEqual(['塔楼', '灯塔']);
    expect(scenes.map(s => s.scene)).toEqual(['门', '灯塔', '塔楼']);
  });

  it('拒绝无效名称、重名和失效预览', () => {
    const scenes = parseArc(story);
    const plan = previewSceneRename(scenes, scenes[1]);
    expect(applySceneRename(scenes, plan, '塔 楼', [])).toBe('invalid');
    expect(applySceneRename(scenes, plan, '门', [])).toBe('duplicate');
    scenes[0].dia[0].txt = '改稿';
    expect(applySceneRename(scenes, plan, '塔楼', [])).toBe('stale');
    expect(scenes[1].scene).toBe('灯塔');
  });
});
