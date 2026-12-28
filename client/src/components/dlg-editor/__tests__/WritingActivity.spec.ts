import { flushPromises, mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import { readAutoWriteState } from '@/services/autoWriteStatus';
import WritingActivity from '../WritingActivity.vue';

import { createI18n } from 'vue-i18n';
import zhCN from '@/i18n/locales/zh-CN';
vi.mock('@/services/autoWriteStatus', () => ({ readAutoWriteState: vi.fn() }));

it('只展示本轮末次有效回执，主动核对才显示版本变化，关闭时断开观察', async () => {
  const read = vi.mocked(readAutoWriteState);
  const row = { chapterIndex: 0, sceneIndex: 1, filename: '雾港', chars: 120, revision: 'a'.repeat(64) };
  const state = { runId: 'sample', status: 'interrupted', savedScenes: [
    row, { ...row, filename: '旧版本', revision: 'b'.repeat(64) }, row,
  ], streamingPreview: '不应展示的预览', completedScenes: 99 };
  read.mockResolvedValueOnce(state).mockResolvedValueOnce({ ...state,
    sceneFiles: [{ chapterIndex: 0, sceneIndex: 1, recovery: 'changed' }] });
  const i18n = createI18n({ legacy: false, locale: 'zh-CN', messages: { 'zh-CN': zhCN } });
  const view = mount(WritingActivity, { props: { project: '测试作品' }, global: { plugins: [i18n] } });
  await flushPromises();
  expect(view.text()).toContain(zhCN.chatActivity.interrupted);
  expect(view.text()).not.toContain(state.streamingPreview);
  expect(view.findAll('li')).toHaveLength(1);
  expect(view.get('li').text()).toContain('雾港');
  expect(view.get('li').text()).toContain(zhCN.writeRecovery.unchecked);
  await view.get('button').trigger('click');
  await flushPromises();
  expect(read.mock.calls.map(([project, verify]) => [project, verify])).toEqual([['测试作品', false], ['测试作品', true]]);
  expect(view.text()).toContain(zhCN.writeRecovery.changed);
  const checked = { ...state, savedScenes: [row, { ...row, sceneIndex: 2, filename: '新港' }],
    sceneFiles: [
      { chapterIndex: 0, sceneIndex: 1, recovery: 'changed' },
      { chapterIndex: 0, sceneIndex: 2, recovery: 'verified',
        openTarget: { path: '新港', revision: row.revision, unitId: 'new' } },
    ] };
  read.mockResolvedValueOnce(checked);
  await view.setProps({ writer: true });
  await view.get('button').trigger('click');
  await flushPromises();
  expect(view.findAll('li button')).toHaveLength(1);
  await view.get('input').setValue(true);
  expect(view.findAll('li')).toHaveLength(1);
  expect(view.get('li').text()).toContain('雾港');
  expect(view.find('li button').exists()).toBe(false);
  view.unmount();
  expect(read.mock.calls[0][2]?.aborted).toBe(true);
});
