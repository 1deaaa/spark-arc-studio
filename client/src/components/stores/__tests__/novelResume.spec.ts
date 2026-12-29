import { beforeEach, expect, it, vi } from 'vitest';
import { createPinia, setActivePinia } from 'pinia';
import { setUserId } from '@/services/apiClient';
import { useStoryFileOptions } from '@/composables/useStoryFileOptions';
import { useFileStore } from '../fileStore';
import { useProjectStore } from '../projectStore';
import { useSceneStore } from '../sceneStore';
import { mount } from '@vue/test-utils';
import PenReturn from '@/components/dlg-editor/PenReturn.vue';
import { penKey, readPen, rememberChapter } from '@/utils/novelResume';

vi.mock('vue-i18n', async () => ({
  ...await vi.importActual<typeof import('vue-i18n')>('vue-i18n'), useI18n: () => ({ t: (key: string) => key }),
}));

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

it('目录确认前保留缓存顺序，同卷拖动后不闪回旧序，切到另一部不沿用旧树',async()=>{
  const rows=['第二章','第一章'].map((name,i)=>({name,path:name,type:'folder',children:[i?other:target]}));
  api.fetchFileTree.mockResolvedValue(rows);
  await enter().loadFileTree(novel,'novel');
  const files=enter();
  const {flatOptions,groupedOptions}=useStoryFileOptions(()=>'');
  const loading=files.loadFileTree(novel,'novel');
  expect(flatOptions.value.map(row=>row.value)).toEqual([target.path,other.path]);
  expect(groupedOptions.value.map(row=>row.label)).toEqual(['第二章','第一章']);
  expect(files.confirmedTree).toBeNull();
  await loading;
  files.fileTree=[...files.fileTree].reverse();
  api.fetchFileTree.mockResolvedValue([...rows].reverse());
  const refresh=files.loadFileTree(novel,'novel');
  expect(flatOptions.value[0].value).toBe(other.path);
  await refresh;
  const fresh=enter();
  const reopen=fresh.loadFileTree(novel,'novel');
  expect(fresh.fileTree[0].name).toBe('第一章');
  await reopen;
  api.fetchFileTree.mockResolvedValue([]);
  const changed=fresh.loadFileTree('其他作品','novel');
  expect(fresh.fileTree).toEqual([]);
  await changed;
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

it('停笔记录随章节身份移动，正文变化、同名替换、切换账号后都不显示旧位置', async () => {
  const files = enter();
  api.fetchFileTree.mockResolvedValue([{...target,unit_id:'chapter'}]);
  await files.loadFileTree(novel,'novel');
  const editor=document.createElement('div');
  editor.innerHTML='雨夜<br>🌧灯还亮着';
  document.body.append(editor);
  const body='雨夜\n🌧灯还亮着';
  const props={project:novel,path:target.path,body,editor,frame:editor};
  const first=mount(PenReturn,{props});
  window.getSelection()!.collapse(editor.lastChild!,3);
  first.vm.capture(body);
  window.getSelection()!.collapse(editor.firstChild!,1);
  first.unmount();
  const key=penKey(novel,'chapter');
  expect((await readPen(key,body))?.caret.start).toBe(5);
  expect(localStorage.getItem('spark_cache_'+key)).not.toContain('雨夜');
  api.fetchFileTree.mockResolvedValue([{...other,unit_id:'chapter'},{...target,unit_id:'new'}]);
  await files.loadFileTree(novel,'novel');
  rememberChapter(novel,target.path,'new');
  expect(files.resumeChapter(novel)?.path).toBe(target.path);
  expect(files.resumeChapter(novel,'written')?.path).toBe(other.path);
  const view=mount(PenReturn,{props:{...props,path:other.path}});
  await vi.waitFor(()=>expect(view.text()).toContain('雨夜🌧灯'));
  await view.setProps({body:'晴天\n🌧灯还亮着'});
  expect(view.text()).toBe('');
  expect(await readPen(key,'晴天\n🌧灯还亮着')).toBeNull();
  expect(await readPen(penKey(novel,'new'),body)).toBeNull();
  setUserId('10');
  expect(files.resumeChapter(novel,'written')).toBeNull();
  expect(await readPen(penKey(novel,'chapter'),body)).toBeNull();
  view.unmount();
  editor.remove();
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
