import {it,expect,vi} from 'vitest';
import {mount,flushPromises} from '@vue/test-utils';
import OutlineHistoryReview from '../OutlineHistoryReview.vue';

const {restore,read}=vi.hoisted(()=>({restore:vi.fn(),read:vi.fn()}));
vi.mock('@/services/storyService',()=>({getOutlineSource:read,restoreOutlineFromHistory:restore}));
vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));

it('预览不恢复，明确恢复时绑定打开时的版本，冲突不替换编辑区',async()=>{
  const proto=window.HTMLDialogElement.prototype;
  const previous=[proto.showModal,proto.close] as const;
  proto.showModal=function(){this.open=true;};
  proto.close=function(){this.open=false;};
  read.mockResolvedValue({markup:'## Chapter 1: 码头\n退潮了',revision:'one'});
  restore.mockRejectedValue(new Error('outline_conflict'));
  const view=mount(OutlineHistoryReview,{props:{
    project:'甲',title:'初稿',id:42,markup:'## Chapter 1: 码头\n涨潮了',prepare:()=>true,
  }});
  try {
    await flushPromises();
    expect(view.text()).toContain('退潮了');
    expect(view.text()).toContain('涨潮了');
    expect(restore).not.toHaveBeenCalled();
    await view.findAll('button').at(-1)!.trigger('click');
    await flushPromises();
    expect(restore).toHaveBeenCalledWith('甲',42,'one');
    expect(view.text()).toContain('outlineEditor.historyChanged');
    expect(view.emitted('restored')).toBeUndefined();
  } finally {
    view.unmount();
    [proto.showModal,proto.close]=previous;
  }
});
