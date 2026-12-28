import {mount,flushPromises} from '@vue/test-utils';
import {expect,it,vi} from 'vitest';
import OutlineExport from '../OutlineExport.vue';

const download=vi.hoisted(()=>vi.fn());
vi.mock('@/utils/downloadBlob',()=>({downloadBlob:download}));
const send=vi.hoisted(()=>vi.fn());
vi.mock('@/services/storyService',()=>({exportOutlineToFiles:send}));
vi.mock('vue-i18n',()=>({useI18n:()=>({t:(k:string)=>k})}));

it('小说初次打开只预览，默认只补缺，改变选择后须重新确认已有正文',async()=>{
  const proto=window.HTMLDialogElement.prototype;
  const prior=[proto.showModal,proto.close] as const;
  proto.showModal=function(){this.open=true;};
  proto.close=function(){this.open=false;};
  const files=[{filename:'灯塔.md',revision:'one'},{filename:'车站.md',revision:''}];
  send.mockResolvedValueOnce({success:true,base:'v',files}).mockResolvedValueOnce({success:true,base:'v',draft:'新稿'}).mockResolvedValueOnce({success:true,files:[files[1]]});
  const view=mount(OutlineExport,{props:{mode:'novel',project:'冬',prepare:async()=>'v'}});
  try {
    await flushPromises();
    expect(send).toHaveBeenCalledWith('冬',{base:'v',format:'novel',check_only:true});
    const [old,fresh]=view.findAll('section input');
    expect(old.element).toMatchObject({checked:false});
    expect(fresh.element).toMatchObject({checked:true});
    await view.get('details button').trigger('click');
    await flushPromises();
    expect(send).toHaveBeenLastCalledWith('冬',{base:'v',format:'novel',check_only:true,download:'灯塔.md'});
    expect(download).toHaveBeenCalledWith(expect.any(Blob),'SparkArc-灯塔.md');
    expect(old.element).toMatchObject({checked:false});
    await old.setValue(true);
    await view.get('footer input').setValue(true);
    await fresh.setValue(false);
    expect(view.get('footer button').attributes('disabled')).toBeDefined();
    await fresh.setValue(true);
    await old.setValue(false);
    await view.get('footer button').trigger('click');
    await flushPromises();
    expect(send).toHaveBeenLastCalledWith('冬',{format:'novel',base:'v',overwrite:false,targets:{'车站.md':''}});
  } finally {view.unmount();[proto.showModal,proto.close]=prior;}
});
