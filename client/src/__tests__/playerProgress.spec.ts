import { readScriptProgress, restoreBranch } from '@/utils/scriptProgress';
import { describe, expect, it } from 'vitest';
import {
  addVisitedIndex,
  filterItemsByVisited,
  normalizeVisitedIndexes,
} from '@/utils/playerProgress';

describe('播放器渐进目录进度', () => {
  it('线性小说将旧缓存迁移为从开头到当前位置的已访问集合', () => {
    expect(normalizeVisitedIndexes(undefined, 2, 5)).toEqual([0, 1, 2]);
  });

  it('去重、排序并移除越界索引，同时保留当前位置', () => {
    expect(normalizeVisitedIndexes([3, 1, 1, -1, 8], 2, 5)).toEqual([1, 2, 3]);
  });

  it('只在关闭完整目录时过滤未访问项目', () => {
    const items = ['第一幕', '第二幕', '第三幕'];
    expect(filterItemsByVisited(items, [0, 2], false)).toEqual(['第一幕', '第三幕']);
    expect(filterItemsByVisited(items, [0], true)).toEqual(items);
  });

  it('访问新项目后立即将其加入目录', () => {
    expect(addVisitedIndex([0], 2, 4)).toEqual([0, 2]);
  });
});

describe('分支剧本恢复', () => {
  const scenes = [{}, {}, { dlg: [
    { opt: [{ dia: [{ opt: [{ dia: [{ txt: '原句' }] }] }] }] },
  ] }];

  it('旧进度仅恢复根对白和确认访问的场景，不推测选项和其他支线', () => {
    const progress = readScriptProgress('{"sceneIndex":2,"dialogueIndex":0}', 'v1', scenes)!;
    expect(progress.visitedSceneIndexes).toEqual([2]);
    expect(restoreBranch(scenes[2], progress)).toEqual([]);
    expect(readScriptProgress('{"sceneIndex":9999999999}', 'v1', scenes)).toBeNull();
    expect(readScriptProgress('{"sceneIndex":1.5}', 'v1', scenes)).toBeNull();
  });

  it('只用同版对白树重建完整选项栈，遇到非法层级返回根节点', () => {
    const saved = {
      sceneIndex: 2, dialogueIndex: 0, visitedSceneIndexes: [0, 2], revision: 'v1',
      branch: [{ via: 0, index: 0 }, { via: 0, index: 0, list: [{ txt: '外部正文' }] }],
    };
    const raw = JSON.stringify(saved);
    const progress = readScriptProgress(raw, 'v1', scenes)!;
    expect(progress.visitedSceneIndexes).toEqual([0, 2]);
    expect(restoreBranch(scenes[2], progress).at(-1)?.list[0].txt).toBe('原句');
    expect(readScriptProgress(raw, 'v2', scenes)).toBeNull();
    saved.branch[1].via = 2;
    expect(restoreBranch(scenes[2], readScriptProgress(JSON.stringify(saved), 'v1', scenes)!)).toEqual([]);
  });
});
