import { expect, it, vi } from 'vitest';
import { mount } from '@vue/test-utils';
import { reconcileSessionHistory } from '@/components/stores/chatDomain';
import { shouldRenderMessage } from '../render';
import DeliveryReceipt from '../DeliveryReceipt.vue';

vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));

it('已收到交付结果时保留同任务回执，不把正在运行的快照当成终态', () => {
  const delivery = { kind: 'partial', writes: [{ tool_name: 'patch_outline' }],
    versions: [{ revision: 'a'.repeat(64) }], children: [{ runId: 'child' }] };
  const metadata = { task_id: 't', stream_status: 'error', delivery };
  const local = { role: 'assistant', id: 8, content: '', metadata };
  const running = { ...local, metadata: { ...metadata, stream_status: 'running' } };
  expect(shouldRenderMessage(running)).toBe(false);
  const merged = reconcileSessionHistory([running], local, [local]);
  expect(merged).toHaveLength(1);
  expect(shouldRenderMessage(merged[0])).toBe(true);
  const view = mount(DeliveryReceipt, { props: { metadata: merged[0].metadata } });
  expect(view.text()).toContain('delivery.partial');
  expect(view.text()).toContain('child');
  expect(view.text()).toContain('a'.repeat(64));
  view.unmount();
  const other = { ...running, metadata: { ...running.metadata, task_id: 'other' } };
  expect(reconcileSessionHistory([other], null, [local])[0].metadata.stream_status).toBe('running');
});

it('仅凭合法提案编号进入审阅，不显示提交版本', async () => {
  const id = 'native-' + 'b'.repeat(32);
  const metadata = { stream_status: 'completed', delivery: {
    kind: 'review_pending', proposals: [{ request_id: id }, { request_id: '无效编号' }],
  } };
  const view = mount(DeliveryReceipt, { props: { metadata } });
  expect(view.text()).toContain('delivery.review_pending');
  expect(view.findAll('button')).toHaveLength(1);
  await view.get('button').trigger('click');
  expect(view.emitted('review')).toEqual([[id]]);
  expect(view.text()).not.toContain('delivery.version');
  view.unmount();
});
