import { flushPromises, mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import ChatActivityList from '../ChatActivityList.vue';
import { getChatActivity, stopChatActivity } from '@/services/chatService';

vi.mock('vue-i18n', () => ({ useI18n: () => ({ locale: { value: 'zh-CN' }, t: (key: string) => key }) }));
vi.mock('@/services/chatService', () => ({ getChatActivity: vi.fn(), stopChatActivity: vi.fn() }));
vi.mock('@/composables/useAgentRegistry', () => ({ useAgentRegistry: () => ({ getAgentName: () => '导演' }) }));

it('只停止作者确认的任务，重连后不会沿用之前的确认', async () => {
  const row = { taskId: 'one', agentId:'agent_director', startedAt:1, status:'running' } as const;
  const list = vi.mocked(getChatActivity);
  list.mockResolvedValueOnce([row]);
  const view = mount(ChatActivityList, { props: { project: '雨' }, global: { stubs: { AgentAvatar: true } } });
  const click = (key: string) => view.findAll('button').find(b => b.text() === 'chatActivity.' + key)!.trigger('click');
  await flushPromises();
  await click('stop');
  expect(stopChatActivity).not.toHaveBeenCalled();
  list.mockResolvedValueOnce([{ ...row, taskId:'two' }]);
  window.dispatchEvent(new Event('online'));
  await flushPromises();
  expect(view.text()).not.toContain('chatActivity.confirm');
  await click('stop');
  vi.mocked(stopChatActivity).mockResolvedValueOnce({ success:true });
  list.mockResolvedValueOnce([{ ...row, taskId:'two', status:'stopping' }]);
  await click('confirm');
  await flushPromises();
  expect(stopChatActivity).toHaveBeenCalledWith('雨','two');
  expect(view.text()).toContain('chatActivity.stopping');
  view.unmount();
  window.dispatchEvent(new Event('online'));
  expect(list).toHaveBeenCalledTimes(3);
  expect(list.mock.calls[0][1].aborted).toBe(true);
});
