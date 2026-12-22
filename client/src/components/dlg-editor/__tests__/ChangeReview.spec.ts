import { mount, flushPromises } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import ChangeReview from '../ChangeReview.vue';

vi.mock('naive-ui', () => ({
  NModal: { template: '<div v-if="show"><slot/></div>', props: ['show'] },
  NCard: { template: '<div><slot/></div>' },
  NSpace: { template: '<div><slot/></div>' },
  NButton: { template: '<button><slot/></button>' },
  NPagination: { template: '<div/>' },
}));

const api = vi.hoisted(() => ({
  decide: vi.fn(), getInbox: vi.fn(), setAccess: vi.fn(), refresh: vi.fn(),
}));
vi.mock('@/services/changes', () => api);
vi.mock('@/components/stores/sceneStore', () => ({
  useSceneStore: () => ({ refreshReviewedStory: api.refresh }),
}));
vi.mock('vue-i18n', () => ({ useI18n: () => ({
  t: (key: string, params?: object) => key + JSON.stringify(params || {}),
}) }));

it('重复台词按位置展示，组内取消一项后仅提交保留项', async () => {
  const item = {
    request_id: 'undo', digest: 'd', source: 'reverse', status: 'pending',
    proposal: { path: '港口.arc', base: 'v1', edits: [
      { search: '好', replacement: '不同意' }, { search: '好', replacement: '不行' },
    ] },
    locations: [{ line: 5, column: 1 }, { line: 6, column: 1 }],
  };
  const saved = { ...item, status: 'committed', selected: [1] };
  api.getInbox.mockResolvedValueOnce({ items: [item], total: 1 })
    .mockResolvedValueOnce({ items: [saved], total: 1 });
  api.decide.mockResolvedValue(saved);
  const view = mount(ChangeReview, {
    props: { project: '示例' },
  });
  await view.get('button').trigger('click');
  await flushPromises();
  expect(view.text()).toContain('reviewDesk.undoSource');
  expect(view.text()).toContain('"line":6');
  const [group, first, second] = view.findAll('input');
  await group.setValue(true);
  expect(second.element.checked).toBe(true);
  await first.setValue(false);
  expect(group.element.indeterminate).toBe(true);
  await view.findAll('button').find(b => b.text().includes('reviewDesk.apply'))!.trigger('click');
  await flushPromises();
  expect(api.decide).toHaveBeenCalledWith('示例', item, 'apply', [1]);
  expect(api.refresh).toHaveBeenCalledWith('v1');
  expect(view.text()).toContain('reviewDesk.written{"count":1,"total":2}');
  view.unmount();
});
