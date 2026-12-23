import { beforeEach, expect, it, vi } from 'vitest';
import { createPinia, setActivePinia } from 'pinia';
import { setUserId } from '@/services/apiClient';
import { useFileStore } from '../fileStore';
import { useProjectStore } from '../projectStore';
import { useSceneStore } from '../sceneStore';

const api = vi.hoisted(() => ({
  fetchStoryFile: vi.fn(), fetchFileTree: vi.fn(), getProjectWorkspaceMode: vi.fn(),
}));
vi.mock('@/services/api', async () => ({
  ...await vi.importActual<typeof import('@/services/api')>('@/services/api'), ...api,
}));

const novel = '长 夜';
const target = { type: 'story', path: '下/雨.md', name: '雨' };
const other = { ...target, path: '上/雨.md' };

function enter(project = novel) {
  setActivePinia(createPinia());
  useProjectStore()._currentProject = project;
  useSceneStore().workspaceMode = 'novel';
  return useFileStore();
}

beforeEach(() => {
  vi.resetAllMocks();
  localStorage.clear();
  setUserId('9');
  api.fetchFileTree.mockResolvedValue([other, target]);
  api.fetchStoryFile.mockResolvedValue({ content: '骤雨', revision: 'r1' });
});

it('重开后按完整章节路径续写，等待服务端目录确认，删除后不跳到同名章节', async () => {
  const files = enter();
  await files.loadFileTree(novel, 'novel');
  await files.setCurrentFile(novel, target.path, true);
  const fresh = enter();
  const request = fresh.loadFileTree(novel, 'novel');
  expect(fresh.resumeChapter(novel)).toBeNull();
  await request;
  expect(fresh.resumeChapter(novel)?.path).toBe(target.path);
  api.fetchFileTree.mockResolvedValue([other]);
  await fresh.loadFileTree(novel, 'novel');
  expect(fresh.resumeChapter(novel)).toBeNull();
});

it('续写跟随移卷改名，拒绝旧路径的替代稿和读取期间的替换', async () => {
  const before = { ...target, unit_id: 'original' };
  api.fetchFileTree.mockResolvedValue([before]);
  api.fetchStoryFile.mockResolvedValue({ content: '原稿', revision: 'v1', unit_id: before.unit_id });
  const files = enter();
  await files.setCurrentFile(novel, before.path, true);
  const fresh = enter();
  const moved = { ...before, path: '新卷/晴.md', name: '晴' };
  const copy = { ...before, unit_id: 'copy' };
  api.fetchFileTree.mockResolvedValue([copy, { name: '新卷', type: 'folder', path: '新卷', children: [moved] }]);
  await fresh.loadFileTree(novel, 'novel');
  expect(fresh.resumeChapter(novel)?.path).toBe(moved.path);
  api.fetchStoryFile.mockResolvedValue({ content: '替代稿', revision: 'v2', unit_id: 'replacement' });
  await fresh.setCurrentFile(novel, moved.path, true);
  expect(useSceneStore().currentFilePath).toBeNull();
  expect(fresh.selectedFile).toBeNull();
  api.fetchFileTree.mockResolvedValue([copy, { ...moved, unit_id: 'replacement' }]);
  await fresh.loadFileTree(novel, 'novel');
  expect(fresh.resumeChapter(novel)).toBeNull();
});

it('续写位置按账号、项目原名及作品格式隔离', async () => {
  const files = enter();
  await files.setCurrentFile(novel, target.path, true);
  const renamed = enter('长_夜');
  await renamed.loadFileTree('长_夜', 'novel');
  expect(renamed.resumeChapter('长_夜')).toBeNull();
  const fresh = enter();
  await fresh.loadFileTree(novel, 'arc');
  expect(fresh.resumeChapter(novel)).toBeNull();
  setUserId('10');
  await fresh.loadFileTree(novel, 'novel');
  expect(fresh.resumeChapter(novel)).toBeNull();
});

it('切换项目清空多选、旧目录与尚未完成的请求', async () => {
  const files = enter();
  await files.loadFileTree(novel, 'novel');
  files.selectSingle(files.fileTree[1]);
  const request = files.loadFileTree(novel, 'novel');
  files.resetProjectTree();
  await request;
  expect(files.fileTree).toEqual([]);
  expect(files.selectedFile).toBeNull();
  expect(files.selectedFiles).toEqual([]);
  expect(files.confirmedTree).toBeNull();
});

it('项目切换后旧创作模式回执不清空新章节', async () => {
  enter();
  const scene = useSceneStore();
  api.getProjectWorkspaceMode.mockResolvedValue('script');
  const pending = scene.loadWorkspaceMode(novel);
  useProjectStore()._currentProject = '新书';
  scene.currentFilePath = '新书.md';
  await pending;
  expect(scene.workspaceMode).toBe('novel');
  expect(scene.currentFilePath).toBe('新书.md');
});
