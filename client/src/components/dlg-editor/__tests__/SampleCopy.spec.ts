import { mount, flushPromises } from '@vue/test-utils';
import { beforeEach, expect, it, vi } from 'vitest';
import { diagnose } from '@/services/workspaceCheck';
import SampleCopy from '../SampleCopy.vue';
import { revision } from '@/examples/fog-harbor/manifest.json';

const mocks = vi.hoisted(() => ({
  fetch: vi.fn(), files: { loadFileTree: vi.fn(), setCurrentFile: vi.fn() }, scene: { currentFilePath: '' },
}));

vi.mock('@/services/apiClient', () => ({ fetchWithAuth: mocks.fetch, isAuthError: () => false }));
vi.mock('@/components/stores/fileStore', () => ({ useFileStore: () => mocks.files }));
vi.mock('@/components/stores/sceneStore', () => ({ useSceneStore: () => mocks.scene }));
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));

const plan = { mode: 'novel', revision, display_path: '雾港来信.md', approval: 'sample', writable: true, duplicate: false };
vi.mock('@/components/controls', () => ({
  UiModal: { props: ['show'], template: '<div v-if="show"><slot /></div>' },
  UiButton: { template: '<button><slot /></button>' },
  UiCard: { template: '<div><slot /><slot name="footer" /></div>' },
  UiSpace: { template: '<div><slot /></div>' },
}));

const open = () => mount(SampleCopy, { props: { project: 'demo', mode: 'novel' } });

beforeEach(() => {
  vi.resetAllMocks();
  mocks.scene.currentFilePath = '';
  mocks.fetch.mockImplementation(async () => Response.json(plan));
});

it('预览通过才创建，打开已有稿件时保持编辑位置', async () => {
  mocks.scene.currentFilePath = '草稿.md';
  const view = open();
  await view.get('button').trigger('click');
  await flushPromises();
  expect(mocks.fetch).toHaveBeenCalledTimes(1);
  await view.findAll('button').at(-1)!.trigger('click');
  await flushPromises();
  expect(JSON.parse(mocks.fetch.mock.calls[1][1].body)).toEqual({ approval: 'sample' });
  expect(mocks.files.loadFileTree).toHaveBeenCalledWith('demo', 'novel');
  expect(mocks.files.setCurrentFile).not.toHaveBeenCalled();
  expect(view.text()).toContain('sampleCopy.done');
  view.unmount();
});

it('已复制后打开失败不重复创建', async () => {
  mocks.files.setCurrentFile.mockRejectedValueOnce(new Error());
  const view = open();
  await view.get('button').trigger('click');
  await flushPromises();
  await view.findAll('button').at(-1)!.trigger('click');
  await flushPromises();
  expect(view.text()).toContain('sampleCopy.refresh');
  expect(view.text()).not.toContain('sampleCopy.create');
  view.unmount();
});

it('切换项目时丢弃旧预览', async () => {
  let finish!: (r: Response) => void;
  mocks.fetch.mockReturnValueOnce(new Promise<Response>(resolve => { finish = resolve; }));
  const view = open();
  await view.get('button').trigger('click');
  await view.setProps({ project: 'other' });
  finish(Response.json(plan));
  await flushPromises();
  expect(view.text()).not.toContain(plan.display_path);
  expect(mocks.fetch).toHaveBeenCalledTimes(1);
  view.unmount();
});

it.each([
  [{ ...plan, revision: 'old' }, 'version'],
  [{ ...plan, duplicate: true }, 'duplicate'],
  [{ ...plan, writable: false }, 'access'],
])('不可复制时显示原因并隐藏提交按钮', async (preview, reason) => {
  mocks.fetch.mockResolvedValueOnce(Response.json(preview));
  const view = open();
  await view.get('button').trigger('click');
  await flushPromises();
  expect(view.text()).toContain('sampleCopy.' + reason);
  expect(view.text()).not.toContain('sampleCopy.create');
  view.unmount();
});

it('诊断只保留枚举字段，无效字段值和异常不会进入剪贴板报告', async () => {
  const good = { sample: 'ready', model: 'missing', storage: 'new' };
  mocks.fetch.mockResolvedValueOnce(Response.json({ ...good, name: '私人作品', url: '私人地址' }));
  expect(await diagnose('demo')).toEqual({ service: 'ready', ...good });
  mocks.fetch.mockResolvedValueOnce(Response.json({ ...good, model: '私人配置' }));
  expect(await diagnose('demo')).toEqual({ service: 'unavailable' });
  mocks.fetch.mockRejectedValueOnce(new TypeError('连接失败，含私人地址'));
  expect(await diagnose('demo')).toEqual({ service: 'offline' });
});
