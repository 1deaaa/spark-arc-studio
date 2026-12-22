import { beforeEach, expect, it, vi } from 'vitest';
import { createPinia, setActivePinia } from 'pinia';
import { useProjectStore } from '../projectStore';
import { useFileStore } from '../fileStore';
import { useSceneStore } from '../sceneStore';
import bus from '@/eventBus';

const api = vi.hoisted(() => ({
  fetchStoryFile: vi.fn(), fetchFileTree: vi.fn(), renameFileOrFolder: vi.fn(), saveStory: vi.fn(),
}));
vi.mock('@/services/api', async () => ({
  ...await vi.importActual<typeof import('@/services/api')>('@/services/api'),
  ...api, getProjectWorkspaceMode: vi.fn(async () => 'novel'),
}));

beforeEach(async () => {
  vi.resetAllMocks();
  localStorage.clear();
  setActivePinia(createPinia());
  useProjectStore()._currentProject = '样书';
  const files = useFileStore();
  files.activeFormatFilter = 'novel';
  files.fileTree = [{ name: '雨', type: 'story', path: '上/雨.md' }];
  api.fetchStoryFile.mockResolvedValueOnce({ content: '旧稿', revision: 'old' });
  await files.setCurrentFile('样书', '上/雨.md');
});

it('按已保存版本改名，重读回执指定的完整小说路径', async () => {
  const files = useFileStore();
  api.renameFileOrFolder.mockResolvedValue({ success: true, filename: '上/夜.md', revision: 'new' });
  api.fetchFileTree.mockResolvedValue([{ name: '夜', type: 'story', path: '上/夜.md' }]);
  api.fetchStoryFile.mockResolvedValueOnce({ content: '旧稿', revision: 'new' });
  const prompt = (event: unknown) => (event as { resolve: (s: string) => void }).resolve('夜');
  bus.on('prompt', prompt);
  try {
    await files.renameSelectedFile();
  } finally {
    bus.off('prompt', prompt);
  }
  expect(api.renameFileOrFolder).toHaveBeenCalledWith('样书', '上/雨.md', '上/夜',
    { type: 'story', expectedRevision: 'old', requestId: expect.stringMatching(/^[a-f0-9]{32}$/) });
  expect(useSceneStore().currentFilePath).toBe('上/夜.md');
  expect(useSceneStore().savedStoryRevision()).toBe('new');
  expect(api.saveStory).not.toHaveBeenCalled();
  const scene = useSceneStore();
  scene.scriptData = '续写';
  api.saveStory.mockResolvedValueOnce({ success: true, revision: 'written' });
  expect(await scene.flushStorySave()).toBe(true);
  expect(api.saveStory).toHaveBeenCalledWith('样书', '上/夜.md', expect.stringContaining('续写'), 'new');
});

it('改名确认期间切换项目时不向任一项目提交', async () => {
  const prompt = (event: unknown) => {
    useProjectStore()._currentProject = '别的书';
    (event as { resolve: (s: string) => void }).resolve('夜');
  };
  bus.on('prompt', prompt);
  try {
    await useFileStore().renameSelectedFile();
  } finally {
    bus.off('prompt', prompt);
  }
  expect(api.renameFileOrFolder).not.toHaveBeenCalled();
});
