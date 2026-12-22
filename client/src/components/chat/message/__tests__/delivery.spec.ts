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
