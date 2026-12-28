import { compareExcerpt, suggestNovelMerge } from '@/services/storyComparison';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { createPinia, setActivePinia } from 'pinia';

const mocks = vi.hoisted(() => ({
  absorbStoryMemory: vi.fn(),
  fetchFileTree: vi.fn(),
  fetchStoryFile: vi.fn(),
  fetchStoryRevision: vi.fn(),
  mergeStoryDialogue: vi.fn(),
  saveStory: vi.fn(),
}));

vi.mock('@/services/api', async () => {
  const actual = await vi.importActual<typeof import('@/services/api')>('@/services/api');
  return {
    ...actual,
    absorbStoryMemory: mocks.absorbStoryMemory,
    fetchFileTree: mocks.fetchFileTree,
    fetchStoryFile: mocks.fetchStoryFile,
    fetchStoryRevision: mocks.fetchStoryRevision,
    mergeStoryDialogue: mocks.mergeStoryDialogue,
    saveStory: mocks.saveStory,
    getProjectWorkspaceMode: vi.fn(async () => 'script'),
  };
});

import { useProjectStore } from '../projectStore';
import { useSceneStore } from '../sceneStore';
import { useFileStore } from '../fileStore';


function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => {
    resolve = done;
  });
  return { promise, resolve };
}


describe('sceneStore 并发契约', () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    localStorage.clear();
    mocks.fetchFileTree.mockReset();
    mocks.fetchStoryFile.mockReset();
    mocks.fetchStoryRevision.mockReset();
    mocks.mergeStoryDialogue.mockReset();
    mocks.saveStory.mockReset();
    mocks.absorbStoryMemory.mockReset();
    useProjectStore()._currentProject = 'demo';
  });

  it('仅建议分开的段落改动，同一处插入与特殊排版交给作者', () => {
    const base = '潮水\n\n雾港\n\n归航';
    const remote = base.replace('潮水', '潮落');
    const draft = base.replace('归航', '返航');
    expect(suggestNovelMerge(base, remote, draft)).toBe('潮落\n\n雾港\n\n返航');
    expect(suggestNovelMerge(base, '甲\n' + base, '乙\n' + base)).toBeNull();
    expect(suggestNovelMerge(base, remote + '<!-- 保留 -->', draft)).toBeNull();
    expect(compareExcerpt(base, draft).line).toBe(5);
  });

  it('合稿使用对照时的版本，如再发生冲突保留合稿，重试成功后能撤回到原草稿', async () => {
    const store = useSceneStore();
    mocks.fetchStoryFile.mockResolvedValueOnce({ content: '原文', revision: 'first' });
    await store.loadStory('合稿.md');
    store.scriptData = '本地';
    store.scheduleStorySave();
    mocks.saveStory.mockRejectedValueOnce({ code: 'revision_conflict', current: { content: '远端', revision: 'second' } })
      .mockRejectedValueOnce({ code: 'revision_conflict', current: { content: '又改', revision: 'third' } })
      .mockResolvedValue({ revision: 'final' });
    await store.flushStorySave();
    await store.resolveConflict('apply', '<!-- 不应静默丢失 -->');
    expect(store.scriptData).toBe('本地');
    await store.resolveConflict('apply', '合稿一');
    expect(mocks.saveStory).toHaveBeenLastCalledWith('demo', '合稿.md', '合稿一', 'second');
    expect(store.conflict).toMatchObject({ draft: '合稿一', current: { revision: 'third' } });
    await store.resolveConflict('apply', '合稿二');
    expect(mocks.saveStory).toHaveBeenLastCalledWith('demo', '合稿.md', '合稿二', 'third');
    expect(store.savedStoryRevision()).toBe('final');
    await store.undoStoryEdit();
    expect(store.scriptData).toBe('合稿一');
    await store.undoStoryEdit();
    expect(store.scriptData).toBe('本地');
    await store.flushStorySave();
  });

  it('从回执打开须同时匹配文件身份和版本，迟到的读取不能盖掉编辑中的稿件', async () => {
    const store = useSceneStore();
    const files = useFileStore();
    const target = { path: '终章.md', unitId: 'u2', revision: 'v2' };
    const node = { path: target.path, name: '终章', unit_id: target.unitId, type: 'story' };
    const saved = { content: '终章内容', unit_id: target.unitId, revision: target.revision };
    const signal = new AbortController().signal;
    files.activeFormatFilter = 'novel';
    mocks.fetchStoryFile.mockResolvedValueOnce({ content: '开场', revision: 'v1' });
    await store.loadStory('开场.md');
    mocks.fetchFileTree.mockResolvedValueOnce([node, { ...node, unit_id: 'other' }]).mockResolvedValue([node]);
    expect(await files.openVerifiedManuscript('demo', target, signal)).toBe(false);
    expect(mocks.fetchStoryFile).toHaveBeenCalledTimes(1);
    mocks.fetchStoryFile.mockResolvedValueOnce({ ...saved, revision: 'v3' });
    expect(await files.openVerifiedManuscript('demo', target, signal)).toBe(false);
    expect(store.currentFilePath).toBe('开场.md');
    const job = deferred<typeof saved>();
    const started = deferred<boolean>();
    mocks.fetchStoryFile.mockImplementationOnce(() => { started.resolve(true); return job.promise; });
    const opening = files.openVerifiedManuscript('demo', target, signal);
    await started.promise;
    store.scriptData = '刚写的开场';
    job.resolve(saved);
    expect(await opening).toBe(false);
    expect(store.scriptData).toBe('刚写的开场');
    expect(files.selectedFile).toBeNull();
    mocks.saveStory.mockResolvedValueOnce({ revision: 'v1b' });
    mocks.fetchStoryFile.mockResolvedValueOnce(saved);
    expect(await files.openVerifiedManuscript('demo', target, signal)).toBe(true);
    expect(files.selectedFile?.path).toBe(target.path);
    expect(store.scriptData).toBe('终章内容');
    expect(mocks.saveStory).toHaveBeenCalledWith('demo', '开场.md', '刚写的开场', 'v1');
  });

  it('外部版本只提示，稍后再看不改稿，明确载入才替换且不回写', async () => {
    const store = useSceneStore();
    mocks.fetchStoryFile.mockResolvedValueOnce({ content: '原文', revision: 'v1' })
      .mockResolvedValue({ content: '外部修订', revision: 'v2' });
    mocks.fetchStoryRevision.mockResolvedValueOnce('v2');
    await store.loadStory('改稿.md');
    await store.checkStoryVersion();
    expect(store.saveProgress?.newer).toBe(true);
    expect(store.conflict).toBeNull();
    await store.checkStoryVersion(true);
    expect(store.conflict?.preview).toBe(true);
    await store.resolveConflict('apply');
    await store.resolveConflict('later');
    expect(store.scriptData).toBe('原文');
    await store.checkStoryVersion(true);
    await store.resolveConflict('discard');
    expect(store.scriptData).toBe('外部修订');
    expect(store.savedStoryRevision()).toBe('v2');
    expect(mocks.saveStory).not.toHaveBeenCalled();
  });

  it('检查过程中输入或切换文件，较慢响应不能把编辑器切回旧稿', async () => {
    const store = useSceneStore();
    const job = deferred<{ content: string; revision: string }>();
    mocks.fetchStoryFile.mockResolvedValueOnce({ content: '旧稿', revision: 'a' })
      .mockReturnValueOnce(job.promise).mockResolvedValueOnce({ content: '第二章', revision: 'b' });
    await store.loadStory('检查.md');
    const checking = store.checkStoryVersion(true);
    store.scriptData = '本地输入';
    store.scheduleStorySave();
    job.resolve({ content: '新稿', revision: 'other' });
    await checking;
    expect(store.conflict).toBeNull();
    expect(store.scriptData).toBe('本地输入');
    mocks.saveStory.mockResolvedValueOnce({ revision: 'a2' });
    await store.flushStorySave();
    const delayed = deferred<string>();
    mocks.fetchStoryRevision.mockReturnValueOnce(delayed.promise);
    const second = store.checkStoryVersion();
    await store.loadStory('检查2.md');
    delayed.resolve('a3');
    await second;
    expect(store.saveProgress?.newer).toBeFalsy();
    expect(store.scriptData).toBe('第二章');
  });

  it('先完成正文保存再提交同一版本的记忆，入队结果不能覆盖下一版草稿', async () => {
    const store = useSceneStore();
    mocks.fetchStoryFile.mockResolvedValueOnce({ content: '原文', revision: 'v1' });
    await store.loadStory('进度.md');
    expect(store.saveProgress?.phase).toBe('saved');
    store.scriptData = '修订';
    store.scheduleStorySave();
    expect(store.saveProgress?.phase).toBe('local');
    const job = deferred<{ queued: boolean; revision: string }>();
    mocks.saveStory.mockResolvedValueOnce({ revision: 'v2' }).mockResolvedValueOnce({ revision: 'v3' });
    mocks.absorbStoryMemory.mockReturnValueOnce(job.promise).mockResolvedValueOnce({ queued: true, revision: 'v3' });
    const first = store.queueCurrentStoryMemory('进度.md');
    await vi.waitFor(() => expect(mocks.absorbStoryMemory).toHaveBeenCalledWith('demo', '进度.md', 'v2'));
    expect(store.saveProgress).toMatchObject({ phase: 'saved', memory: 'pending' });
    store.scriptData = '定稿';
    store.scheduleStorySave();
    job.resolve({ queued: true, revision: 'v2' });
    await first;
    expect(store.saveProgress?.phase).toBe('local');
    await store.queueCurrentStoryMemory('进度.md');
    expect(mocks.absorbStoryMemory).toHaveBeenLastCalledWith('demo', '进度.md', 'v3');
    expect(store.saveProgress).toMatchObject({ phase: 'saved', memory: 'queued' });
  });

  it('保存失败保留本机草稿提示，手动重试成功不会自动更新记忆', async () => {
    const store = useSceneStore();
    mocks.fetchStoryFile.mockResolvedValueOnce({ content: '原文', revision: 'v1' });
    await store.loadStory('重试.md');
    store.scriptData = '离线修改';
    mocks.saveStory.mockRejectedValueOnce(new Error('离线')).mockResolvedValueOnce({ revision: 'v2' });
    await expect(store.queueCurrentStoryMemory('重试.md')).rejects.toThrow();
    expect(store.saveProgress).toMatchObject({ phase: 'failed', cached: true });
    expect(await store.flushStorySave()).toBe(true);
    expect(store.saveProgress).toMatchObject({ phase: 'saved', memory: 'pending' });
    expect(mocks.absorbStoryMemory).not.toHaveBeenCalled();
  });

  it('审批后只刷新对应基线，保留作者并行修改', async () => {
    const store = useSceneStore();
    mocks.fetchStoryFile.mockResolvedValueOnce({ content: '开头', revision: 'start' });
    await store.loadStory('review.md');
    await store.refreshReviewedStory('other');
    expect(mocks.fetchStoryFile).toHaveBeenCalledTimes(1);
    mocks.fetchStoryFile.mockResolvedValueOnce({ content: '已采纳', revision: 'next' });
    await store.refreshReviewedStory('start');
    expect(store.scriptData).toBe('已采纳');
    store.scriptData = '作者新稿';
    mocks.fetchStoryFile.mockResolvedValueOnce({ content: '再次采纳', revision: 'last' });
    await store.refreshReviewedStory('next');
    expect(store.scriptData).toBe('作者新稿');
  });

  it('跳过扩展指令后仍能打开场景，加载不会触发改写', async () => {
    const store = useSceneStore();
    const content = '# 序幕\n[旁白]\n开场\n@custom 旧格式';
    mocks.fetchStoryFile.mockResolvedValueOnce({ content, editor_content: content.split('@')[0], revision: 'base', edit_issue: { line: 4, code: 'unknown' } });
    await store.loadStory('扩展.arc');
    expect(store.arcWarnings?.items).toEqual([{ line: 4, code: "unknown" }]);
    expect(store.currentFilePath).toBe('扩展.arc');
    await store.flushStorySave();
    expect(mocks.saveStory).not.toHaveBeenCalled();
    useProjectStore()._currentProject = 'other';
    expect(store.arcWarnings?.key).not.toBe(store._currentStoryIdentity()?.key);
  });

  it('快速切换文件时忽略较早请求的迟到响应', async () => {
    const first = deferred<string>();
    const second = deferred<string>();
    mocks.fetchStoryFile.mockImplementation((_project: string, filePath: string) => (
      filePath === 'A.md' ? first.promise : second.promise
    ));

    const store = useSceneStore();
    const loadA = store.loadStory('A.md');
    const loadB = store.loadStory('B.md');
    second.resolve('正文 B');
    await loadB;
    first.resolve('正文 A');
    await loadA;

    expect(store.currentFilePath).toBe('B.md');
    expect(store.scriptData).toBe('正文 B');
  });

  it('刷新和过期保存都保留本地修改，重新批准绑定最新版本', async () => {
    const store = useSceneStore();
    mocks.fetchStoryFile.mockResolvedValueOnce({ content: '初稿', revision: 'r1' })
      .mockResolvedValueOnce({ content: '他人修改', revision: 'r2' })
      .mockResolvedValueOnce({ content: '再次修改', revision: 'r3' });
    await store.loadStory('比较.md');
    store.scriptData = '草稿';
    await store.loadStory('比较.md');
    expect(store.scriptData).toBe('草稿');
    mocks.saveStory.mockRejectedValueOnce({ code: 'revision_conflict', current: { content: '他人修改', revision: 'r2' } })
      .mockResolvedValueOnce({ revision: 'r4' })
      .mockResolvedValueOnce({ revision: 'r5' });
    expect(await store.flushStorySave()).toBe(false);
    expect(mocks.saveStory).toHaveBeenCalledWith('demo', '比较.md', '草稿', 'r1');
    expect(store.conflict).toMatchObject({ base: '初稿', draft: '草稿', current: { content: '他人修改' } });
    await store.resolveConflict('compare');
    expect(store.conflict?.current?.revision).toBe('r3');
    await store.resolveConflict('apply');
    expect(mocks.saveStory).toHaveBeenLastCalledWith('demo', '比较.md', '草稿', 'r3');
    store.scriptData = '定稿';
    await store.flushStorySave();
    expect(mocks.saveStory).toHaveBeenLastCalledWith('demo', '比较.md', '定稿', 'r4');
  });

  it('ARC 合稿预览不替换草稿，提交失败保留现场，成功载入实际投影且不重复保存', async () => {
    const store = useSceneStore();
    const base = '# 夜\n[旁白]\n雨落';
    const current = base.replace('雨落', '起风');
    mocks.fetchStoryFile.mockResolvedValueOnce({ content: base, revision: 'v1' });
    await store.loadStory('合稿剧本');
    store.currentScene!.dia[0].txt = '下雪';
    mocks.saveStory.mockRejectedValueOnce({ code: 'revision_conflict', current: { revision: 'v2', content: current } });
    await store.flushStorySave();
    const rows = [{ index: 0, conflict: true }];
    mocks.mergeStoryDialogue.mockResolvedValueOnce({ rows }).mockRejectedValueOnce(new Error('stale'))
      .mockResolvedValueOnce({ content: current + '\n@plugin wind', editor_content: current, revision: 'v3' });
    expect(await store.mergeConflictDialogue()).toEqual(rows);
    await expect(store.mergeConflictDialogue({ 0: 'draft' })).rejects.toThrow('stale');
    expect(store.currentScene!.dia[0].txt).toBe('下雪');
    await store.mergeConflictDialogue({ 0: 'current' });
    expect(store.currentScene!.dia[0].txt).toBe('起风');
    expect(store.conflict).toBeNull();
    expect(store.savedStoryRevision()).toBe('v3');
    await store.flushStorySave();
    expect(mocks.saveStory).toHaveBeenCalledTimes(1);
  });

  it('局部改句按落盘原文恢复比较基线，不为排版差异重复提交', async () => {
    const store = useSceneStore();
    const content = '# 序幕\n@meta hidden:no\n@meta priority:0\n[旁白]\n  初稿\n@act progress:door';
    const savedContent = content.replace('初稿', '二稿');
    mocks.fetchStoryFile.mockResolvedValueOnce({ content, revision: 'initial' });
    mocks.saveStory.mockResolvedValueOnce({ revision: 'next', savedContent })
      .mockRejectedValueOnce({ code: 'revision_conflict', current: { revision: 'other', content } });
    await store.loadStory('局部编辑');
    if (!Array.isArray(store.scriptData)) throw Error('应为剧本');
    store.scriptData[0].dia[0].txt = '二稿';
    expect(await store.flushStorySave()).toBe(true);
    expect(store.replayRevision()).toBe('next');
    await store.flushStorySave();
    expect(mocks.saveStory).toHaveBeenCalledTimes(1);
    store.scriptData[0].dia[0].txt = '三稿';
    expect(await store.flushStorySave()).toBe(false);
    expect(store.conflict?.base).toBe(savedContent);
  });

  it('重开后找回保存失败的草稿，丢弃时不覆盖远端', async () => {
    mocks.fetchStoryFile.mockResolvedValueOnce({ content: '初稿', revision: 'v1' })
      .mockResolvedValue({ content: '最新稿', revision: 'v2' });
    mocks.saveStory.mockRejectedValueOnce(new Error('离线'));
    const first = useSceneStore();
    await first.loadStory('恢复.md');
    first.scriptData = '修改';
    expect(await first.flushStorySave()).toBe(false);
    setActivePinia(createPinia());
    useProjectStore()._currentProject = 'demo';
    const second = useSceneStore();
    await second.loadStory('恢复.md');
    expect(second.conflict?.draft).toBe('修改');
    await second.resolveConflict('discard');
    expect(second.scriptData).toBe('最新稿');
    expect(mocks.saveStory).toHaveBeenCalledTimes(1);
  });

  it('同一文件的并发保存按调用顺序串行落盘', async () => {
    const first = deferred<void>();
    const persisted: string[] = [];
    mocks.saveStory.mockImplementation(async (_project: string, _filePath: string, content: string) => {
      persisted.push(content);
      if (persisted.length === 1) await first.promise;
    });

    const store = useSceneStore();
    store.currentFilePath = '章节.md';
    store.fileFormat = 'novel';
    store.scriptData = '第一版';
    const saveFirst = store._saveStory();
    store.scriptData = '第二版';
    const saveSecond = store._saveStory();
    await vi.waitFor(() => expect(persisted).toEqual(['第一版']));
    first.resolve();
    await Promise.all([saveFirst, saveSecond]);
    expect(persisted).toEqual(['第一版', '第二版']);
  });

  it('连续文本输入合并为一次撤销并支持重做', async () => {
    mocks.saveStory.mockResolvedValue(undefined);
    const store = useSceneStore();
    store.currentFilePath = '章节.md';
    store.fileFormat = 'novel';
    store.scriptData = '初稿';
    store._resetStoryHistory();

    store.scriptData = '初稿一';
    store.scheduleStorySave();
    store.scriptData = '初稿一二';
    store.scheduleStorySave();

    expect(store.canUndo).toBe(true);
    await store.undoStoryEdit();
    expect(store.scriptData).toBe('初稿');
    expect(store.canRedo).toBe(true);

    await store.redoStoryEdit();
    expect(store.scriptData).toBe('初稿一二');
    await store.flushStorySave();
    expect(mocks.saveStory).toHaveBeenLastCalledWith('demo', '章节.md', '初稿一二');
  });

  it('编剧树节点变化作为独立历史步骤撤销并保持选择', async () => {
    mocks.saveStory.mockResolvedValue(undefined);
    const store = useSceneStore();
    store.currentFilePath = '第一章.arc';
    store.fileFormat = 'arc';
    store.scriptData = [{
      scene: '开场',
      guide: '',
      intro: '',
      thought: '',
      dia: [{ id: 1, chr: '旁白', speaker: '旁白', txt: '原句' }],
      __sid: 'scene-1',
    }];
    store._resetStoryHistory();

    const scenes = store.scriptData;
    if (!Array.isArray(scenes)) throw new Error('测试场景必须是结构化剧本');
    store.currentScene = scenes[0];
    store.selectDialogue(scenes[0].dia[0]);
    scenes[0].dia[0].txt = '第一句';
    store.scheduleStorySave({ boundary: true });
    await store.undoStoryEdit();

    expect(Array.isArray(store.scriptData) && store.scriptData[0].dia?.[0]?.txt).toBe('原句');
    expect(store.selectionType).toBe('dialogue');
    expect(store.currentNode?.id).toBe(1);
    await store.redoStoryEdit();
    expect(Array.isArray(store.scriptData) && store.scriptData[0].dia?.[0]?.txt).toBe('第一句');
    expect(store.selectionType).toBe('dialogue');
    expect(store.currentNode?.id).toBe(1);
  });
});
