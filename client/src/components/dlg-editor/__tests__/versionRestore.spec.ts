import { computed, defineComponent, h, ref } from 'vue';
import { mount, flushPromises } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import { useVersionRestore } from '../useVersionRestore';

const api = vi.hoisted(() => ({
  fetch: vi.fn(), warning: vi.fn(), success: vi.fn(), error: vi.fn(), dialog: vi.fn(),
}));
vi.mock('@/services/api', () => ({ fetchWithAuth: api.fetch }));
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));
vi.mock('@/components/controls', () => ({ useMessage: () => api, useDialog: () => ({ warning: api.dialog }) }));

it('预览后只提交用户看到的基线，项目切换令旧确认失效', async () => {
  const project = ref('甲');
  let restore!: ReturnType<typeof useVersionRestore>;
  api.fetch.mockResolvedValueOnce(Response.json(null));
  const view = mount(defineComponent({
    setup() {
      restore = useVersionRestore(computed(() => project.value));
      return () => h('div');
    },
  }));
  await flushPromises();
  api.fetch.mockReset();
  const version = { id: 'one', version_name: '第一稿' };
  api.fetch.mockResolvedValueOnce(Response.json({ token: 'plan', presentation: true }));
  await restore.preview(version);
  expect(api.fetch).toHaveBeenCalledTimes(1);
  expect(api.dialog.mock.calls[0][0].content).toBe('components.versionManager.confirmRestore');
  api.fetch.mockResolvedValueOnce(Response.json({ success: true }))
    .mockResolvedValueOnce(Response.json({ id: 'point', state: 'installed' }));
  await api.dialog.mock.calls[0][0].onPositiveClick();
  expect(api.fetch.mock.calls[1][1].body).toBe('{"token":"plan"}');
  expect(restore.point.value?.id).toBe('point');
  restore.undo();
  api.fetch.mockResolvedValueOnce(Response.json(null));
  project.value = '乙';
  await flushPromises();
  await api.dialog.mock.calls[1][0].onPositiveClick();
  expect(restore.point.value).toBeNull();
  expect(api.fetch.mock.calls.filter(([, args]) => args?.method === 'POST')).toHaveLength(1);
  view.unmount();
});
