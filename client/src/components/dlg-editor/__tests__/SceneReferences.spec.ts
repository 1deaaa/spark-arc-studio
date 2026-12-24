import { flushPromises, mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import SceneReferences from '../SceneReferences.vue';

vi.mock('@/components/controls', () => ({ UiButton: { template: '<button><slot/></button>' } }));
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));
const query = vi.hoisted(() => vi.fn());
vi.mock('@/services/sceneReferences', () => ({ sceneReferences: query }));

it('按需查看保存的声明，翻页时项目切换不展示旧结果', async () => {
  let finish!: (page: object) => void;
  const item = { path: 'a.arc', display_path: '旧稿', kind: 'jump', source_scene: '邮局', line: 8, local_titles: 0 };
  const page = { items: [item], scanned: 1, skipped: ['损坏.arc'], next_cursor: '1:0' };
  query.mockResolvedValueOnce(page).mockReturnValueOnce(new Promise(resolve => { finish = resolve; }))
    .mockRejectedValueOnce(new Error('offline'));
  const view = mount(SceneReferences, { props: { project: '甲', scene: '塔门' } });
  expect(query).not.toHaveBeenCalled();
  await view.get('button').trigger('click');
  await flushPromises();
  expect(view.text()).toContain('旧稿 · 8');
  expect(view.text()).toContain('邮局 → 塔门');
  expect(view.text()).toContain('sceneRename.matches');
  expect(view.text()).toContain('损坏.arc');
  await view.findAll('button')[1].trigger('click');
  expect(query).toHaveBeenLastCalledWith('甲', '塔门', '1:0');
  await view.setProps({ project: '乙' });
  finish(page);
  await flushPromises();
  expect(view.text()).not.toContain('旧稿');
  await view.get('button').trigger('click');
  await flushPromises();
  expect(view.get('[role="alert"]').text()).toBe('sceneRename.failed');
  view.unmount();
});
