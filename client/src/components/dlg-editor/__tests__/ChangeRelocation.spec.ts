import { mount, flushPromises } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import { locateChange } from '@/services/changes';
import ChangeRelocation from '../ChangeRelocation.vue';

vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key:string) => key }) }));
vi.mock('@/services/changes', () => ({ locateChange: vi.fn() }));

it('重句没有默认选择，重定位只送出作者选中的位置，基线改变时禁止继续', async () => {
  const item = {
    request_id:'first', digest:'old', source:'author', status:'pending',
    proposal:{ path:'港.arc', base:'previous', edits:[{search:'等我',replacement:'走吧'}] },
  } as const;
  const hits = ['灯塔','旅客'].map((previous, i) => ({
    previous, offset: 15 + i * 6, line: i + 1, before:'',after:'',following:'',
  }));
  vi.mocked(locateChange).mockResolvedValueOnce({base:'latest',hits,next:30})
    .mockResolvedValueOnce({base:'changed',hits,next:null});
  const wrapper = mount(ChangeRelocation, {
    props:{ project:'夏', item:{...item, proposal:{...item.proposal, edits:[...item.proposal.edits]}},revision:'latest',busy:false },
  });
  const click = (key:string) => wrapper.findAll('button').find(b=>b.text().includes(key))!.trigger('click');
  await click('relocation.find');
  await flushPromises();
  expect(wrapper.text()).not.toContain('relocation.send');
  await click('旅客');
  await click('relocation.send');
  expect(wrapper.emitted('send')).toEqual([[[{ index:0, offset:21 }]]]);
  await click('relocation.more');
  await flushPromises();
  expect(wrapper.text()).toContain('relocation.changed');
  expect(wrapper.findAll('button').find(b=>b.text().includes('relocation.send'))!.element.disabled).toBe(true);
  wrapper.unmount();
});
