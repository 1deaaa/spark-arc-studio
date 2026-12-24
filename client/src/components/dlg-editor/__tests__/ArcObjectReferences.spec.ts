import { flushPromises, mount } from '@vue/test-utils';
import { h, reactive, type Slots } from 'vue';
import { expect, it, vi } from 'vitest';
import ArcObjectReferences from '../ArcObjectReferences.vue';

const mocks = vi.hoisted(() => ({ save: vi.fn(), load: vi.fn(), preview: vi.fn() }));
const state = reactive({ key: 'a', revision: 'r1' });
vi.mock('@/components/stores/sceneStore', () => ({ useSceneStore: () => ({
  fileFormat: 'arc', loadStory: mocks.load, replayRevision: () => state.revision,
  _currentStoryIdentity: () => ({ key: state.key, filePath: state.key, projectName: 'demo' }),
}) }));
vi.mock('@/services/sceneReferences', () => ({ previewObjects: mocks.preview, enableObjects: mocks.save }));
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));
vi.mock('@/components/controls', () => ({
  UiModal: (props: { show?: boolean }, { slots }: { slots: Slots }) =>
    props.show ? h('div', [slots.default?.(), slots.footer?.()]) : null,
  UiButton: 'button', UiSpin: 'section', UiEllipsis: 'span', UiAlert: 'aside',
}));

it('从首页跳到有问题的素材引用，显示原始标识和核对结果', async () => {
  const page = { total: 51, pending: 0, asset_issues: 1, first_asset_issue: 50, items: [] };
  mocks.preview.mockResolvedValueOnce(page).mockResolvedValueOnce({ ...page, items: [
    { kind: 'show', line: 101, name: 'bg', asset: { status: 'ambiguous', reference: 'night' } },
  ] });
  const view = mount(ArcObjectReferences);
  await view.get('button').trigger('click');
  await flushPromises();
  await view.findAll('button').find(button => button.text().includes('arcRefs.locate'))!.trigger('click');
  await flushPromises();
  expect(mocks.preview).toHaveBeenLastCalledWith(expect.anything(), 50);
  expect(view.text()).toContain('arcRefs.asset.ambiguous');
  expect(view.text()).toContain('night');
  view.unmount();
});

it('版本不一致不能补齐，保存期间换稿不重载旧稿', async () => {
  mocks.preview.mockResolvedValue({ unit_id: 'u', revision: 'r2', total: 1, pending: 1, items: [] });
  const view = mount(ArcObjectReferences);
  await view.get('button').trigger('click');
  await flushPromises();
  const apply = view.findAll('button')[1];
  expect(apply.attributes('disabled')).toBeDefined();
  state.revision = 'r2';
  await view.vm.$nextTick();
  expect(apply.attributes('disabled')).toBeUndefined();
  let finish!: () => void;
  mocks.save.mockImplementation(() => new Promise(resolve => { finish = () => resolve({ revision: 'r3' }); }));
  await apply.trigger('click');
  expect(mocks.save).toHaveBeenCalledWith(expect.objectContaining({ key: 'a' }), 'u', 'r2');
  state.key = 'b';
  finish();
  await flushPromises();
  expect(mocks.load).not.toHaveBeenCalled();
  expect(view.text()).not.toContain('arcRefs.apply');
  view.unmount();
});
