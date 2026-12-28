import { readScriptProgress, restoreBranch, restoreSceneCues } from '@/utils/scriptProgress';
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
  it('已汇合的选择只恢复本次路线经过的演出，不带回动作、其他分支或外部地址',()=>{
    const scene={dlg:[
      {show:{bg:'dock'},opt:[
        {dia:[{show:{illustration:'boat'},act:{gift:1},opt:[
          {dia:[{presentation:{illustration:'clear'}}]}, {dia:[{show:{illustration:'wave'}}]},
        ]}]},
        {dia:[{show:{bg:'island'}}]},
      ]},
      {txt:'岸边'},
    ]};
    const restore=(choices:unknown,branch:unknown=[],dialogueIndex=1)=>{
      const raw=JSON.stringify({sceneIndex:0,dialogueIndex,revision:'r',branch,choices,show:{bg:'outside'}});
      return restoreSceneCues(scene,readScriptProgress(raw,'r',[scene])!);
    };
    expect(restore([0,0])).toEqual([{bg:'dock'},{illustration:'boat'},{illustration:'clear'}]);
    expect(restore([0,1])).toEqual([{bg:'dock'},{illustration:'boat'},{illustration:'wave'}]);
    expect(restore([1])).toEqual([{bg:'dock'},{bg:'island'}]);
    expect(restore([0,1],[{via:0,index:0},{via:1,index:0}],0)).toEqual([{bg:'dock'},{illustration:'boat'}]);
    expect(restore([0,1],[{via:0,index:0},{via:0,index:0}],0)).toBeNull();
    for(const path of [undefined,[],[0],[1,0],[-1],[3],['1']]) expect(restore(path)).toBeNull();
  });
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
