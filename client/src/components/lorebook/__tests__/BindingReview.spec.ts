import { flushPromises, mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import { createPinia } from 'pinia';
import BindingReview from '../BindingReview.vue';
import { applyActionManifest, reviewActionManifest } from '@/services/storyService';

vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key:string)=>key }) }));
vi.mock('@/services/storyService',()=>({applyActionManifest:vi.fn(),reviewActionManifest:vi.fn()}));
vi.mock('@/services/api',()=>({}));

it('清单预览只预选新增项，换项目丢弃待确认的选择', async()=>{
  vi.mocked(reviewActionManifest).mockResolvedValue({
    revision:'rev',references:{},scanned:1,skipped:0,
    rows:['added','method','removed'].map((key,i)=>({name:key,reasons:[key],before:[],after:[],selectable:i<2})),
  });
  vi.mocked(applyActionManifest).mockResolvedValue({applied:1,bindings:[]});
  const view = mount(BindingReview,{props:{project:'港口'},global:{plugins:[createPinia()]}});
  const input = view.get('input[type=file]');
  Object.defineProperty(input.element,'files',{value:[{text:async()=>'{}'}]});
  await input.trigger('change');
  await flushPromises();
  expect(applyActionManifest).not.toHaveBeenCalled();
  expect(view.findAll('input[type=checkbox]')).toHaveLength(2);
  await view.get('footer button:last-child').trigger('click');
  await flushPromises();
  expect(applyActionManifest).toHaveBeenCalledWith('港口',{},'rev',['added']);
  await input.trigger('change');
  await flushPromises();
  await view.setProps({project:'灯塔'});
  expect(view.find('input[type=checkbox]').exists()).toBe(false);
});
