import { flushPromises, mount } from '@vue/test-utils';
import { h, type Slots } from 'vue';
import { expect, it, vi } from 'vitest';
import ArcRecut from '../ArcRecut.vue';
import { readCutPlan } from '@/services/arcRecut';

const send = vi.hoisted(() => vi.fn());
vi.mock('@/services/apiClient', () => ({ fetchWithAuth: send }));
vi.mock('@/components/stores/sceneStore', () => ({ useSceneStore: () => ({
  fileFormat: 'arc', _currentStoryIdentity: () => ({ key: 'demo/a', projectName: 'demo', filePath: '上' }),
}) }));
vi.mock('@/components/stores/fileStore', () => ({ useFileStore: () => ({
  confirmedTree: { project: 'demo', format: 'arc' }, pathsByUnit: new Map([['a', '上'], ['b', '下']]),
}) }));
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));
vi.mock('@/components/controls', () => ({
  UiModal: (props: { show?: boolean }, { slots }: { slots: Slots }) =>
    props.show ? h('div', [slots.default?.(), slots.footer?.()]) : null,
  UiButton: 'button', UiAlert: 'aside',
  UiSelect: { template: '<button @click="$emit(\'update:value\', \'b\')">next</button>' },
}));

it('跨稿选场只提交定位信息，调序后必须重新检查，版本冲突保留选择', async () => {
  const view = mount(ArcRecut);
  const button = (label: string) => view.findAll('button').find(b => b.text() === label)!;
  const row = (unit_id: string, scene: string) => ({ unit_id, scene, scene_index: 0,
    revision: 'v1', start: 1, end: 3, targets: [] });
  send.mockResolvedValueOnce(Response.json([row('a', '夜')]));
  await button('arcCut.title').trigger('click');
  await flushPromises();
  await view.get('input[type=checkbox]').setValue(true);
  send.mockResolvedValueOnce(Response.json([row('b', '岸')]));
  await button('next').trigger('click');
  await flushPromises();
  await view.get('input[type=checkbox]').setValue(true);
  send.mockResolvedValueOnce(Response.json({ digest: 'valid', issues: [] }));
  await button('arcCut.check').trigger('click');
  await flushPromises();
  expect(JSON.parse(send.mock.calls[2][1].body).scenes).toEqual(['a', 'b'].map(unit_id =>
    ({ unit_id, scene_index: 0, revision: 'v1' })));
  expect(button('arcCut.download').attributes('disabled')).toBeUndefined();
  await button('↓').trigger('click');
  expect(button('arcCut.download').attributes('disabled')).toBeDefined();
  send.mockResolvedValueOnce(new Response(null, { status: 409 }));
  await button('arcCut.check').trigger('click');
  await flushPromises();
  expect(JSON.parse(send.mock.calls[3][1].body).scenes[0].unit_id).toBe('b');
  expect(view.text()).toContain('arcCut.stale');
  expect(button('arcCut.plan').attributes('disabled')).toBeUndefined();
  view.unmount();
});

it('只从外部方案提取合法的稿件、版本和下标，忽略伪造的场景预览与下载摘要', async () => {
  const pick = { unit_id: 'a'.repeat(64), revision: 'b'.repeat(64), scene_index: 1 };
  const file = (row: object) => ({ size: 500, text: async () => JSON.stringify({
    scenes: [{ ...row, scene: '外来内容' }], digest: 'unverified',
  }) } as File);
  expect(await readCutPlan(file(pick))).toEqual([pick]);
  await expect(readCutPlan(file({ ...pick, scene_index: -1 }))).rejects.toThrow();
});
