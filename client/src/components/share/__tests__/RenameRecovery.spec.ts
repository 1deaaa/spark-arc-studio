import { beforeEach, expect, it, vi } from 'vitest';
import { flushPromises, mount } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { useProjectStore } from '../../stores/projectStore';
import { useFileStore } from '../../stores/fileStore';
import RenameRecovery from '../RenameRecovery.vue';

const send = vi.hoisted(() => vi.fn());
vi.mock('@/services/apiClient', async () => ({
  ...await vi.importActual<typeof import('@/services/apiClient')>('@/services/apiClient'),
  fetchWithAuth: send, getUserId: () => '7',
}));
vi.mock('vue-i18n', async () => ({
  ...await vi.importActual<typeof import('vue-i18n')>('vue-i18n'), useI18n: () => ({ t: (key: string) => key }),
}));

beforeEach(() => {
  setActivePinia(createPinia());
  useProjectStore()._currentProject = '样书';
  send.mockReset();
  localStorage.clear();
});

it('目录中断后由作者明确恢复，冲突时保留入口，成功后重读目录', async () => {
  const files = useFileStore();
  const view = mount(RenameRecovery, { global: { stubs: { teleport: true } } });
  const receipt = { id: 'abc', count: 3 };
  send.mockResolvedValueOnce(Response.json({ error: 'rename_pending', recovery: receipt }, { status: 409 }));
  await files.loadFileTree('样书');
  await flushPromises();
  expect(send).toHaveBeenCalledTimes(1);
  expect(files.recovery?.receipt).toEqual(receipt);
  const recover = () => view.findAll('button').find(b => b.text() === 'renameRecovery.recover')!.trigger('click');
  send.mockResolvedValueOnce(new Response(null, { status: 409 }));
  await recover();
  await flushPromises();
  expect(view.get('[role="alert"]').text()).toBe('renameRecovery.failed');
  expect(send.mock.calls[1]).toEqual(['/api/story-files/' + encodeURIComponent('样书') + '/recover/abc', { method: 'POST' }]);
  send.mockResolvedValueOnce(Response.json({ success: true, result: 'restored' }))
    .mockResolvedValueOnce(Response.json([{ name: '雨', path: '雨.md', type: 'story' }]));
  await recover();
  await flushPromises();
  expect(files.recovery).toBeNull();
  expect(files.fileTree[0].path).toBe('雨.md');
  view.unmount();
});

it('其他账号或项目不展示旧恢复点', async () => {
  const files = useFileStore();
  const view = mount(RenameRecovery, { global: { stubs: { teleport: true } } });
  files.recovery = { owner: '8', project: '样书', receipt: { id: 'old', count: 1 } };
  await flushPromises();
  expect(view.find('button').exists()).toBe(false);
  files.recovery = { owner: '7', project: '其他', receipt: { id: 'old', count: 1 } };
  await flushPromises();
  expect(view.find('button').exists()).toBe(false);
  view.unmount();
});
