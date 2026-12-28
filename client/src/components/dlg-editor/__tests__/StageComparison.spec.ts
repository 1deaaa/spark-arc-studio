import {mount,DOMWrapper,flushPromises} from '@vue/test-utils';
import {it,expect,vi} from 'vitest';
import {comparisonTrack,pairLines} from '@/services/stageComparison';
import StageComparison from '../StageComparison.vue';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(k:string)=>k})}));
const branches=[{label:'走',outcome:'天亮。'},{label:'留',outcome:'雨停。'}];
const reference={version:2,text:'开门。\n回家。',speaker:'青',fork:true,branches,cues:[
  {key:'a',line:0,takes:{en:{source:'开门。',translation:'Open.',speaker:'青',duration_ms:2300,actor:'A',pronunciation:''}}},
]};
const item={...reference,version:5,id:'test',text:'关门。\n回家。',branches:[...branches].reverse(),reference};

it('仅采信未过期字幕，按同一选项匹配，重句不假装已精确定位',()=>{
  const before=comparisonTrack(reference,'main','en');
  const now=comparisonTrack(item,'main','en');
  expect(before[0].duration).toBe(2300);
  expect(now[0]).toMatchObject({duration:null,stale:true});
  expect(pairLines(before,now).map(i=>i.via)).toEqual(['cue','text']);
  expect(pairLines([before[1],before[1]],[now[1]])[0].via).toBe('ordinal');
  expect(comparisonTrack(item,'choice:走','en')[0].still.route).toBe(1);
  expect(comparisonTrack({...item,fork:false},'choice:走','en')).toEqual([]);
});

it('对照时分支换序仍显示同一条路，不把旧译文贴到新句上',async()=>{
  const view=mount(StageComparison,{props:{item,disabled:false}});
  const dialog=document.body.querySelector('dialog')!;
  dialog.showModal=()=>{dialog.open=true;};
  const desk=new DOMWrapper(dialog);
  await view.findAll('button').find(b=>b.text()==='stagePair.compare')!.trigger('click');
  await flushPromises();
  const sides=desk.findAll('article');
  expect(sides[0].text()).toContain('Open.');
  expect(sides[1].text()).not.toContain('Open.');
  await desk.get('select').setValue('choice:走');
  await flushPromises();
  for(const side of sides){
    expect(side.text()).toContain('天亮。');
    expect(side.text()).not.toContain('雨停。');
  }
  expect(view.emitted('save')).toBeUndefined();
  view.unmount();
});
