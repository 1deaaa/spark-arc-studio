import { beforeEach, expect, it, vi } from 'vitest';
import { flushPromises, mount } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { useProjectStore } from '../../stores/projectStore';
import { useSceneStore } from '../../stores/sceneStore';
import { useFileStore } from '../../stores/fileStore';
import { locateNovelHit } from '@/services/novelSearch';
import NovelSearch from '../NovelSearch.vue';

const send = vi.hoisted(() => vi.fn());
vi.mock('@/services/apiClient', async () => ({
  ...await vi.importActual<typeof import('@/services/apiClient')>('@/services/apiClient'), fetchWithAuth: send,
}));
vi.mock('vue-i18n', async () => ({
  ...await vi.importActual<typeof import('vue-i18n')>('vue-i18n'), useI18n: () => ({ t: (k: string) => k }),
}));

const hit = { display_path: '卷二/开头.md', revision: 'v2', line: 3, column: 2,
  before: '灯\n\n🌧', matched: '灯塔', after: '。' };
const body = '灯\n\n🌧灯塔。';
beforeEach(() => {
  setActivePinia(createPinia());
  useProjectStore()._currentProject = 'demo';
  send.mockReset();
});

it('码点列定位到跨 DOM 文本节点的原句，正文不一致时停止定位', () => {
  const editor = document.createElement('div');
  editor.innerHTML = '灯<br><br>🌧灯<span>塔。</span>';
  expect(locateNovelHit(editor, body, hit)?.toString()).toBe('灯塔');
  expect(locateNovelHit(editor, body, { ...hit, column: 3 })).toBeNull();
  expect(locateNovelHit(editor, body + '改动', hit)).toBeNull();
});

it('精确打开时拒绝回退到其他目录下的同名章节', async () => {
  const files = useFileStore();
  files.fileTree = [{ type: 'story', path: '卷一/开头.md', name: '开头.md' }];
  await expect(files.setCurrentFile('demo', hit.display_path, true)).rejects.toThrow();
  expect(files.selectedFile).toBeNull();
});

it('草稿未保存时保留查找面板，不跳转。项目变化后清除旧命中', async () => {
  const scene = useSceneStore();
  scene.currentFilePath = '卷一/开头.md';
  vi.spyOn(scene, 'flushStorySave').mockResolvedValue(false);
  const open = vi.spyOn(useFileStore(), 'setCurrentFile');
  const view = mount(NovelSearch, { props: { editor: null, frame: null }, global: { stubs: { teleport: true } } });
  await view.get('button').trigger('click');
  await flushPromises();
  send.mockResolvedValue(Response.json({ items: [hit], scanned: 1, skipped: [], next_cursor: null }));
  await view.get('input').setValue('灯塔');
  await view.get('form').trigger('submit');
  await flushPromises();
  expect(view.get('mark').text()).toBe('灯塔');
  await view.findAll('button').find(b => b.text().includes(hit.display_path))!.trigger('click');
  await flushPromises();
  expect(open).not.toHaveBeenCalled();
  expect(view.get('[role="alert"]').text()).toBe('novelSearch.unsaved');
  useProjectStore()._currentProject = 'other';
  await flushPromises();
  expect(view.find('mark').exists()).toBe(false);
  view.unmount();
});
