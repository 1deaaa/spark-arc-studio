import { expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { useSceneStore } from '../../stores/sceneStore';
import { useProjectStore } from '../../stores/projectStore';
import RouteKnowledge from '../RouteKnowledge.vue';
import RouteReplay from '../RouteReplay.vue';

const api = vi.hoisted(() => ({ fetchStoryFile: vi.fn(), saveStory: vi.fn() }));
vi.mock('@/services/api', async () => ({
  ...await vi.importActual<typeof import('@/services/api')>('@/services/api'), ...api,
}));
vi.mock('vue-i18n', async () => ({
  ...await vi.importActual<typeof import('vue-i18n')>('vue-i18n'), useI18n: () => ({ t: (k: string) => k }),
}));

it('回到选择改走分支，跨入口恢复且不会保存正文或执行动作', async () => {
  setActivePinia(createPinia());
  useProjectStore()._currentProject = 'demo';
  const store = useSceneStore();
  const content = `# 港口
[旁白]
出发吗
<choice>
  <opt text="出发">
    [旁白]
    走
    @act light:main
  </opt>
  <opt text="停留">
    [旁白]
    等待
  </opt>
</choice>`;
  api.fetchStoryFile.mockResolvedValue({ content, revision: 'one' });
  await store.loadStory('回看.arc');
  const open = () => mount(RouteReplay, { global: { stubs: { teleport: true } } });
  let view = open();
  async function click(label: string) {
    const action = view.findAll('button').find(b => b.text() === label);
    expect(action, label).toBeDefined();
    await action!.trigger('click');
    await flushPromises();
  }
  await click('routeReplay.title');
  await click('出发');
  expect(store.currentNode?.txt).toBe('走');
  expect(store.nodeParent).toMatchObject({ optn: '出发' });
  expect(view.text()).toContain('light');
  await click('fogHarbor.previousChoice');
  await click('停留');
  expect(store.currentNode?.txt).toBe('等待');
  view.unmount();
  view = open();
  await click('routeReplay.title');
  expect(store.currentNode?.txt).toBe('等待');
  view.unmount();
  api.fetchStoryFile.mockResolvedValue({ content: content.replace('停留', '离开'), revision: 'changed' });
  await store.loadStory('回看.arc');
  view = open();
  await click('routeReplay.title');
  await click('routeReplay.retest');
  expect(view.text()).toContain('routeReplay.changed');
  expect(view.getComponent(RouteKnowledge).props('retestedFrom')).toBe('');
  expect(store.currentNode?.txt).toBe('出发吗');
  view.unmount();
  api.fetchStoryFile.mockResolvedValue({ content: content.replace('等待', '等到天亮'), revision: 'two' });
  await store.loadStory('回看.arc');
  view = open();
  await click('routeReplay.title');
  expect(store.currentNode?.txt).toBe('出发吗');
  expect(view.text()).toContain('fogHarbor.stale');
  await click('routeReplay.retest');
  expect(view.text()).toContain('routeReplay.retested');
  expect(view.getComponent(RouteKnowledge).props('retestedFrom')).toBe('one');
  expect(store.currentNode?.txt).toBe('等到天亮');
  await click('fogHarbor.previousChoice');
  view.unmount();
  view = open();
  await click('routeReplay.title');
  expect(store.currentNode?.txt).toBe('出发吗');
  expect(view.getComponent(RouteKnowledge).props('retestedFrom')).toBe('one');
  await click('出发');
  expect(view.getComponent(RouteKnowledge).props('retestedFrom')).toBe('');
  expect(api.saveStory).not.toHaveBeenCalled();
  view.unmount();
});
