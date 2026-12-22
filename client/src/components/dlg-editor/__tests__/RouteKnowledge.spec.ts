import { beforeEach, expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { useSceneStore } from '../../stores/sceneStore';
import { useProjectStore } from '../../stores/projectStore';
import RouteKnowledge from '../RouteKnowledge.vue';

const send = vi.hoisted(() => vi.fn());
vi.mock('@/services/apiClient', async () => ({
  ...await vi.importActual<typeof import('@/services/apiClient')>('@/services/apiClient'), fetchWithAuth: send,
}));
vi.mock('vue-i18n', async () => ({
  ...await vi.importActual<typeof import('vue-i18n')>('vue-i18n'), useI18n: () => ({ t: (k: string) => k }),
}));

const props = { revision: 'one', steps: [null], index: 1,
  cursors: [0, 1].map(index => ({ scene: 0, frames: [{ index }] })) };

beforeEach(() => {
  setActivePinia(createPinia());
  localStorage.clear();
  send.mockReset();
  useProjectStore()._currentProject = 'demo';
  useSceneStore().currentFilePath = 'story.arc';
});

async function annotate() {
  const view = mount(RouteKnowledge, { props });
  const fields = view.findAll('input');
  await fields[0].setValue('南星');
  await fields[1].setValue('口令');
  const click = (label: string) => view.findAll('button').find(b => b.text().includes(label))!.trigger('click');
  await click('routeKnowledge.add');
  return { view, click };
}

it('显式检查后才发送标注，结果可定位证据且跨版本隔离', async () => {
  const { view, click } = await annotate();
  expect(send).not.toHaveBeenCalled();
  send.mockResolvedValueOnce(Response.json({
    revision: 'one', state: 'line', next_offset: null, conflicts: 1, unknowns: 0,
    stops: [{ step: 1, address: [0, 1], observations: [
      { character: '南星', fact: '口令', result: 'conflict', evidence_step: 0, basis: '在栈桥' },
    ] }],
  }));
  await click('routeKnowledge.run');
  await flushPromises();
  const sent = JSON.parse(send.mock.calls[0][1].body);
  expect(sent.notes).toEqual([{ address: [0, 1], kind: 'requires', character: '南星', fact: '口令', basis: '' }]);
  expect(view.text()).toContain('在栈桥');
  await click('routeKnowledge.source');
  expect(view.emitted('seek')).toEqual([[0]]);
  view.unmount();
  const same = mount(RouteKnowledge, { props });
  expect(same.text()).toContain('南星');
  same.unmount();
  const next = mount(RouteKnowledge, { props: { ...props, revision: 'two' } });
  expect(next.text()).not.toContain('南星');
  next.unmount();
});

it('存储写入失败仍保留本次标注并明确提示', async () => {
  const quota = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('quota'); });
  try {
    const { view } = await annotate();
    expect(view.text()).toContain('fogHarbor.unavailable');
    expect(view.text()).toContain('南星');
    view.unmount();
  } finally {
    quota.mockRestore();
  }
});
