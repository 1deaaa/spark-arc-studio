import {mount,flushPromises} from '@vue/test-utils';
import {defineComponent,h,ref} from 'vue';
import {expect,vi,it} from 'vitest';
import {workspaceView} from '../../workspaceView';
import FlowCard from '../FlowCard.vue';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));

it('掠过时不启动工具，停留后只挂载一次，离开再回仍保留输入',async()=>{
  vi.stubGlobal('IntersectionObserver',class {});
  vi.useFakeTimers();
  const load=vi.fn(async()=>({default:defineComponent({
    setup(){
      const text=ref('');
      return ()=>h('textarea',{value:text.value,onInput:(e:Event)=>{text.value=(e.target as HTMLTextAreaElement).value;}});
    },
  })}));
  const Editor=workspaceView(load);
  const view=mount(FlowCard,{props:{step:4,title:'大纲',isActive:false},slots:{default:()=>h(Editor)}});
  try {
    expect(load).not.toHaveBeenCalled();
    await view.setProps({isActive:true});
    await view.setProps({isActive:false});
    await vi.advanceTimersByTimeAsync(400);
    expect(load).not.toHaveBeenCalled();
    await view.setProps({isActive:true});
    await vi.advanceTimersByTimeAsync(400);
    await view.get('textarea').setValue('旧车票');
    await view.setProps({isActive:false});
    await view.setProps({isActive:true});
    expect(view.get('textarea').element.value).toBe('旧车票');
    expect(load).toHaveBeenCalledTimes(1);
  } finally {view.unmount();vi.useRealTimers();vi.unstubAllGlobals();}
});

it('加载失败可以只重试所在页，仍获得最新项目',async()=>{
  const load=vi.fn().mockRejectedValueOnce(new Error('offline'))
    .mockResolvedValueOnce({default:defineComponent({props:{project:String},setup:props=>()=>h('p',props.project)})});
  const project=ref('冬');
  const Page=workspaceView(load);
  const view=mount(defineComponent({setup:()=>()=>h(Page,{project:project.value})}),{global:{config:{errorHandler:vi.fn()}}});
  try {
    await flushPromises();
    project.value='春';
    await view.get('button').trigger('click');
    await flushPromises();
    expect(view.text()).toBe('春');
    expect(load).toHaveBeenCalledTimes(2);
  } finally {view.unmount();}
});
