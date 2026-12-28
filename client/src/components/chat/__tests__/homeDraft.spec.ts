import { defineComponent } from 'vue';
import { mount, flushPromises } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import { useHomeLogic } from '@/composables/useHomeLogic';
import { createInspiration } from '@/services/storyService';
import { getUserId } from '@/services/apiClient';

vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));
vi.mock('@/services/apiClient', () => ({ getUserId: vi.fn(() => 'original') }));
vi.mock('@/components/stores/chatStore', () => ({ useChatStore: () => ({}) }));
vi.mock('@/components/stores/projectStore', () => ({ useProjectStore: () => ({}) }));
vi.mock('@/services/storyService', () => ({
  createInspiration: vi.fn(),
  getInspirations: vi.fn(async () => ({ inspirations: [] })),
}));

it('保存中的再次点击不会重复建稿，旧回执不清空新文字或新账号输入', async () => {
  const wrapper = mount(defineComponent({ setup: () => useHomeLogic(), render: () => null }));
  await flushPromises();
  for (const changeAccount of [false, true]) {
    let done!: () => void;
    vi.mocked(createInspiration).mockImplementationOnce(() => new Promise(resolve => {
      done = () => resolve({ success: true });
    }));
    wrapper.vm.draft = '一封信';
    const saving = wrapper.vm.saveAsMuse();
    expect(await wrapper.vm.saveAsMuse()).toBe(false);
    if (changeAccount) vi.mocked(getUserId).mockReturnValue('other');
    else wrapper.vm.draft = '第二封信';
    done();
    expect(await saving).toBe(!changeAccount);
    expect(wrapper.vm.draft).toBe(changeAccount ? '一封信' : '第二封信');
  }
  expect(createInspiration).toHaveBeenCalledTimes(2);
  wrapper.unmount();
});
