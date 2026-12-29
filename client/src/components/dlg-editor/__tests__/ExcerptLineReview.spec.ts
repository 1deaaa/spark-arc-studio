import { mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import type { SavedExcerpt } from '@/services/excerptDrafts';
import { excerptPairs } from '@/services/excerptPairs';
import ExcerptLineReview from '../ExcerptLineReview.vue';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));
vi.mock('../LineImpacts.vue',()=>({default:{template:'<div />'}}));
vi.mock('../ExcerptStage.vue',()=>({default:{template:'<div />',methods:{showLine:vi.fn()}}}));

const hit={unit_id:'chapter',matched:'开门\n旧信\n落雪',revision:'1',path:'夜.md',
  display_path:'夜',line:1,column:1,before:'',after:'',offset:0};
const item:SavedExcerpt={id:'a',version:1,hit,text:'开门\n\n旧信\n落雪',speaker:'灯',fork:false,branches:[]};
const anchor={unit_id:'chapter',matched:'开门\n新信\n落雪',revision:'2',path:'夜.md',offset:0};

it('只有原文、新稿与舞台都能定位的原句才可建议',()=>{
  expect(excerptPairs(item,anchor)).toEqual([{source:1,target:2,at:1,from:'旧信',to:'新信'}]);
  for(const patch of [{locked_lines:[2]},{locked_frames:[2]},{line_sources:{2:hit}},
    {text:'开门\n手改\n落雪'},{text:'旧信\n'+item.text},{text:'开门\n旧信\n落雪\n开门'},
    {hit:{...hit,matched:'旧信'}}]){
    expect(excerptPairs({...item,...patch},anchor)).toEqual([]);
  }
  for(const patch of [{unit_id:'other'},{matched:'开门\n新信\n加句\n落雪'},
    {matched:'开门\n新信\n落雪\n新信'},{matched:'开门\n落雪'}]){
    expect(excerptPairs(item,{...anchor,...patch})).toEqual([]);
  }
});

it('可先撤回试演，再单独确认同步，提交原文和台词各自的物理行',async()=>{
  const view=mount(ExcerptLineReview,{props:{item,anchor,busy:false}});
  const pair=view.get('.suggestions button');
  await pair.trigger('click');
  expect(pair.attributes('aria-pressed')).toBe('true');
  await pair.trigger('click');
  expect(pair.attributes('aria-pressed')).toBe('false');
  await pair.trigger('click');
  expect(view.emitted('apply')).toBeUndefined();
  await view.get('.submit').trigger('click');
  expect(view.emitted('apply')).toEqual([[{action:'lines',anchor,pairs:[{source:1,target:2}]}]]);
  view.unmount();
});
