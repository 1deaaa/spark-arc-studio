import { flushPromises, mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import { ownedLetter, ownLinks, type LinkSnapshot } from '@/services/readingLinks';
import ReadingLinks from '../ReadingLinks.vue';
import ReadingSnapshot from '../ReadingSnapshot.vue';
import { letterVersion, replyFormat } from '@/services/readingLetter';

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

it('过期留存稿只带入匹配正文与原问题的本地回信，对读不写回当前稿', async () => {
  const passage={speaker:'',lines:['旧桥边。'],branches:[],pause:1};
  const version=await letterVersion(passage);
  const sent={title:'等车',question:'她为什么走？',passage,color:'#223344',version};
  vi.mocked(ownedLetter).mockResolvedValueOnce(sent);
  const view=mount(ReadingSnapshot,{props:{id:'old',current:{...sent,question:'后来呢？'}}});
  try {
    await flushPromises();
    const reply={id:'a'.repeat(32),format:replyFormat,question:sent.question,version,line:0,
      branch:null,before:'',after:'我会追过去。'};
    const files=[reply,reply,{...reply,question:'后来呢？'},{...reply,version:'b'.repeat(64)},{}]
      .map(data=>({size:512,text:async()=>JSON.stringify(data)}));
    const picker=view.get('input[type=file]');
    Object.defineProperty(picker.element,'files',{value:files});
    await picker.trigger('change');
    await vi.waitFor(()=>expect(view.text()).toContain('mailLink.matched'));
    await view.findAll('button').find(b=>b.text()==='mailLink.compare')!.trigger('click');
    await vi.waitFor(()=>expect(view.emitted('compare')?.[0][0]).toMatchObject({
      version,copy:passage,question:sent.question,replies:[{id:reply.id,after:reply.after}],
    }));
  } finally {view.unmount();}
});
