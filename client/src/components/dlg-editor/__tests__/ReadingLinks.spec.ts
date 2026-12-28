import { flushPromises, mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import { ownedLetter, ownLinks, type LinkSnapshot } from '@/services/readingLinks';
import ReadingLinks from '../ReadingLinks.vue';

vi.mock('vue-i18n', () => ({useI18n: () => ({ t:(key:string)=>key, locale:{value:'zh-CN'} })}));
vi.mock('@/composables/usePlatform', () => ({isLocalTauriShell:{value:false}}));
vi.mock('@/services/readingLinks', () => ({ownLinks:vi.fn(), ownedLetter:vi.fn()}));

it('同名原信按需读取，迟到的旧结果不能覆盖新选择，提问差异也可见', async () => {
  const snapshot:LinkSnapshot = {
    title:'雨',question:'为什么等？',color:'#234567',
    passage:{speaker:'',lines:['等车。'],branches:[],pause:1},
  };
  vi.mocked(ownLinks).mockResolvedValue({disabled:false,review:false,
    links:['a','b'].map(id=>({id,title:'雨',expires:'2027-03-01',expired:false,reviewed:true,revoked:false}))});
  let finish!: (value:LinkSnapshot & {version:string})=>void;
  vi.mocked(ownedLetter).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}))
    .mockResolvedValueOnce({...snapshot,version:'b'});
  const view=mount(ReadingLinks,{props:{snapshot}});
  try {
    const list=view.get('details');
    list.element.open=true;
    await vi.waitFor(()=>expect(view.findAll('button[aria-expanded]')).toHaveLength(2));
    expect(ownLinks).toHaveBeenCalledTimes(1);
    expect(ownedLetter).not.toHaveBeenCalled();
    const buttons=view.findAll('button[aria-expanded]');
    await buttons[0].trigger('click');
    await buttons[1].trigger('click');
    await flushPromises();
    expect(vi.mocked(ownedLetter).mock.calls[0][1].aborted).toBe(true);
    finish({...snapshot,version:'a',question:'旧问题'});
    await flushPromises();
    expect(view.text()).not.toContain('旧问题');
    expect(view.text()).toContain('为什么等？');
    expect(view.text()).toContain('mailLink.same');
    await view.setProps({snapshot:{...snapshot,question:'明天还来吗？'}});
    expect(view.text()).toContain('mailLink.changed');
    expect(ownedLetter).toHaveBeenCalledTimes(2);
  } finally {view.unmount();}
});
