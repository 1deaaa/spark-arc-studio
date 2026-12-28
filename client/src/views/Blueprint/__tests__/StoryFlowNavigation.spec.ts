import {it,expect,vi} from 'vitest';
import {mount,flushPromises} from '@vue/test-utils';
import StoryFlow from '../StoryFlow.vue';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));
vi.mock('@/components/stores/sceneStore',()=>({useSceneStore:()=>({})}));
vi.mock('@/services/storyService',()=>({
  fetchStoryFile:async (_project:string,file:string)=>{
    if (file==='2.arc') throw new Error('missing');
    return {content:'# 入口'+file+'\n[甲]\n出发\n@next 山顶\n# 山顶\n[甲]\n到了'};
  },
}));

it('跨折叠剧本搜索并追溯来源，保留文件内顺序，部分失败不报全书无匹配',async()=>{
  const files=Array.from({length:14},(_,i)=>({name:String(i),path:i+'.arc'}));
  const view=mount(StoryFlow,{attachTo:document.body,props:{project:'例',files}});
  try {
    await flushPromises();
    expect(view.findAll('article')).toHaveLength(2);
    await view.get('[aria-label="studio.flowFind"]').trigger('click');
    const query=view.get('input[type=search]');
    await query.setValue('未收录');
    expect(view.text()).toContain('studio.flowPartial');
    expect(view.text()).not.toContain('studio.flowMiss');
    await query.setValue('入口13');
    await view.get('.finder button').trigger('click');
    await flushPromises();
    const book=view.get('[data-book="13"]');
    const [start,end]=book.findAll('article');
    expect(document.activeElement).toBe(start.element);
    await start.get('.branch button').trigger('click');
    expect(document.activeElement).toBe(end.element);
    await end.get('details button').trigger('click');
    expect(document.activeElement).toBe(start.element);
    await view.get('.return').trigger('click');
    expect(document.activeElement).toBe(end.element);
    expect(view.emitted('open')).toBeUndefined();
  } finally {view.unmount();}
});
