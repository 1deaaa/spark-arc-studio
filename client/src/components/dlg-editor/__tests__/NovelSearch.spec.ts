import { beforeEach, expect, it, vi } from 'vitest';
import { flushPromises, mount } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { useProjectStore } from '../../stores/projectStore';
import { useSceneStore } from '../../stores/sceneStore';
import { useFileStore } from '../../stores/fileStore';
import { locateNovelHit, passageReference, resolveNovelHit } from '@/services/novelSearch';
import { excerptOffset } from '@/services/excerptDrafts';
import NovelSearch from '../NovelSearch.vue';

const send = vi.hoisted(() => vi.fn());
vi.mock('@/services/apiClient', async () => ({
  ...await vi.importActual<typeof import('@/services/apiClient')>('@/services/apiClient'), fetchWithAuth: send,
}));
vi.mock('vue-i18n', async () => ({
  ...await vi.importActual<typeof import('vue-i18n')>('vue-i18n'), useI18n: () => ({ t: (k: string) => k }),
}));

const hit = { path: '卷二/开头.md', offset: 4, display_path: '卷二/开头.md', revision: 'v2', line: 3, column: 2,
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

it('从改编草稿回到重命名章节，等待定位时若作者已切稿则不再接管导航', async () => {
  const scene = useSceneStore();
  const files = useFileStore();
  scene.currentFilePath = '起点.md';
  const moved = '卷三/新章.md';
  files.fileTree = [{ type: 'story', name: '新章.md', path: moved, unit_id: 'u' }];
  vi.spyOn(scene, 'flushStorySave').mockResolvedValue(true);
  const open = vi.spyOn(files, 'setCurrentFile').mockResolvedValue(undefined);
  const view = mount(NovelSearch, { props: { editor: null, frame: null } });
  const saved = { ...hit, unit_id: 'u', body_digest: 'd' };
  const result = { ...hit, status: 'verified', unit_id: 'u', path: moved, display_path: moved };
  send.mockImplementationOnce(async () => {
    scene.currentFilePath = '作者新选.md';
    return Response.json(result);
  });
  await view.vm.openSource(saved);
  expect(send).toHaveBeenCalledOnce();
  expect(open).not.toHaveBeenCalled();
  send.mockResolvedValueOnce(Response.json(result));
  await view.vm.openSource(saved);
  expect(open).toHaveBeenCalledWith('demo', moved, true);
  view.unmount();
});

it('选段引用仅携带身份、正文摘要与码点范围，改稿后不能沿用旧坐标', async () => {
  const saved = { ...hit, unit_id: 'u', body_digest: 'd', matched: '雨\n🌧灯塔' };
  expect(passageReference(saved)).toEqual({ unit_id: 'u', body_digest: 'd', offset: 4, length: 5 });
  expect(await resolveNovelHit('demo', hit)).toBe(hit);
  expect(send).not.toHaveBeenCalled();
  send.mockResolvedValueOnce(Response.json({ status: 'verified', unit_id: 'u', path: '新卷/夜.md',
    display_path: '新卷/夜.md', revision: 'v3', line: 1, column: 1 }));
  expect(await resolveNovelHit('demo', saved)).toMatchObject({ display_path: '新卷/夜.md', revision: 'v3' });
  expect(JSON.parse(send.mock.calls[0][1].body)).toEqual(passageReference(saved));
  send.mockResolvedValueOnce(Response.json({ status: 'changed', unit_id: 'u' }));
  expect(await resolveNovelHit('demo', saved)).toBeNull();
  expect(saved).toMatchObject({ display_path: hit.display_path, revision: 'v2' });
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

it('批注冲突后保留内容，重新选句仅上传新定位与作者输入', async () => {
  const view = mount(NovelSearch, { props: { editor: null, frame: null }, global: { stubs: { teleport: true } } });
  const click = async (label: string) => {
    await view.findAll('button').find(b => b.text() === label)!.trigger('click');
    await flushPromises();
  };
  const find = async (revision: string) => {
    send.mockResolvedValueOnce(Response.json({ items: [{ ...hit, revision }], scanned: 1, skipped: [] }));
    await view.get('input').setValue('灯塔');
    await view.get('form').trigger('submit');
    await flushPromises();
  };
  await click('novelSearch.open');
  await find('v2');
  await click('notes.add');
  await view.get('textarea').setValue('谁点的灯');
  send.mockResolvedValueOnce(new Response(null, { status: 409 }));
  await click('notes.save');
  expect(view.get('[role="alert"]').text()).toBe('notes.conflict');
  await click('notes.rebind');
  await find('v3');
  await click('notes.choose');
  expect(view.get('textarea').element.value).toBe('谁点的灯');
  const note = { id: 'demo', text: '谁点的灯', kind: 'comment', resolved: false, version: 1, hit: { ...hit, revision: 'v3' } };
  send.mockResolvedValueOnce(Response.json(note)).mockResolvedValueOnce(Response.json({ items: [note] }));
  await click('notes.save');
  const writes = send.mock.calls.filter(([, init]) => init.method === 'PUT');
  expect(writes[1][0]).toBe(writes[0][0]);
  expect(JSON.parse(writes[1][1].body)).toEqual({
    version: 0, text: note.text, kind: 'comment', resolved: false,
    anchor: { path: hit.path, matched: '灯塔', offset: 4, revision: 'v3' },
  });
  expect(view.get('article').text()).toContain(note.text);
  await click('notes.edit');
  await view.get('[role="checkbox"]').trigger('click');
  send.mockResolvedValueOnce(Response.json(note)).mockResolvedValueOnce(Response.json({ items: [note] }));
  await click('notes.save');
  expect(JSON.parse(send.mock.calls.at(-2)![1].body)).toMatchObject({ version: 1, resolved: true, anchor: null });
  view.unmount();
});

it('跨段选中第二处重复台词，按码点存储并还原选区', () => {
  const editor = document.createElement('div');
  editor.innerHTML = '灯塔<br>🌧灯塔<br>雨停';
  const content = '灯塔\n🌧灯塔\n雨停';
  const matched = '灯塔\n雨停';
  const range = locateNovelHit(editor, content, { ...hit, line: 2, matched });
  expect(range?.startContainer).toBe(editor.childNodes[2]);
  expect(range?.toString()).toBe('灯塔雨停');
  expect(excerptOffset(editor, content, range!, matched)).toBe(4);
  expect(excerptOffset(editor, content, range!, '灯塔')).toBe(-1);
});

it('查前文跨章后，保存成功才返回原章并选中第二处同名词', async () => {
  const scene = useSceneStore();
  const files = useFileStore();
  const start = '写作.md';
  const draft = '灯塔🌧灯塔';
  scene.currentFilePath = start;
  scene.scriptData = draft;
  const frame = document.createElement('div');
  frame.scrollTop = 210;
  const editor = document.createElement('div');
  document.body.append(editor);
  editor.innerHTML = '灯塔🌧<b>灯塔</b>';
  const range = document.createRange();
  range.selectNodeContents(editor.lastChild!);
  window.getSelection()!.removeAllRanges();
  window.getSelection()!.addRange(range);
  const flush = vi.spyOn(scene, 'flushStorySave').mockResolvedValue(true);
  vi.spyOn(scene, 'savedStoryRevision').mockImplementation(() => scene.currentFilePath === start ? 'v1' : hit.revision);
  const open = vi.spyOn(files, 'setCurrentFile').mockImplementation(async (_, path) => {
    scene.currentFilePath = path;
    scene.scriptData = path === start ? draft : body;
    editor.textContent = scene.scriptData;
    frame.scrollTop = 0;
  });
  const view = mount(NovelSearch, { props: { editor, frame }, global: { stubs: { teleport: true } } });
  await view.get('button').trigger('pointerdown');
  await view.get('button').trigger('click');
  await flushPromises();
  send.mockResolvedValueOnce(Response.json({ items: [hit], scanned: 1, skipped: [], next_cursor: null }));
  await view.get('input').setValue('灯塔');
  await view.get('form').trigger('submit');
  await flushPromises();
  await view.get('.hit').trigger('click');
  await flushPromises();
  expect(scene.currentFilePath).toBe(hit.display_path);
  const back = view.findAll('button').find(button => button.text() === 'novelSearch.return')!;
  flush.mockResolvedValueOnce(false);
  await back.trigger('click');
  await flushPromises();
  expect(open).toHaveBeenCalledTimes(1);
  await back.trigger('click');
  await flushPromises();
  expect(scene.currentFilePath).toBe(start);
  expect(window.getSelection()?.toString()).toBe('灯塔');
  expect(window.getSelection()?.anchorOffset).toBe(4);
  expect(frame.scrollTop).toBe(210);
  view.unmount();
  editor.remove();
});
