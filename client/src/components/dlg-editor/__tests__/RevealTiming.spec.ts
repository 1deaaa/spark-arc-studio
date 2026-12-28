import { mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import { compileExcerpt, deferOutcome, type StageBranch } from '@/services/excerptScene';
import RevealTiming from '../RevealTiming.vue';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));

it('只挪后半段，新事件进入交付路线，撤销保留原始换行',async()=>{
  const branch={label:'开门',outcome:'她拿出钥匙。\r\n\r\n门开了。\r\n屋里没人。',lightMain:true};
  const view=mount(RevealTiming,{props:{branch}});
  try {
    const button=(text:string)=>view.findAll('button').find(item=>item.text()===text)!;
    await button('consequence.defer').trigger('click');
    await view.get('select').setValue('1');
    expect(button('consequence.applyMove').element.disabled).toBe(true);
    await view.get('input').setValue('锁已解开');
    expect(view.emitted('change')).toBeUndefined();
    await button('consequence.applyMove').trigger('click');
    const moved=view.emitted('change')![0][0] as StageBranch;
    const draft=compileExcerpt('旧屋','','黄昏。',[moved])!;
    expect(draft.scenes[0].dia[0].opt![0].dia.map(line=>line.txt)).toEqual(['她拿出钥匙。']);
    expect(draft.scenes[1].dia.map(line=>line.txt)).toEqual(['门开了。','屋里没人。']);
    expect(draft.routes).toHaveLength(1);
    expect(draft.handoffRoutes).toMatchObject([
      {events:['锁已解开'],ending:'屋里没人。'}, {stop:'event',ending:'她拿出钥匙。',actions:[],stop_scene:'branch_1'},
    ]);
    await view.setProps({branch:moved});
    await button('consequence.undoMove').trigger('click');
    expect(view.emitted('change')![1][0]).toEqual(branch);
  } finally {view.unmount();}
});

it('已有后续与条件保持原序，拒绝移空开场和过长的合并',()=>{
  const consequence={event:'靠岸',cost:'船票',reward:'回信',owned:true,text:'天亮了。'};
  const branch={label:'乘船',outcome:'出发。\n到岸。',consequence};
  expect(deferOutcome(branch,1,'换事件')?.consequence).toEqual({...consequence,text:'到岸。\n天亮了。'});
  expect(deferOutcome(branch,0,'')).toBeNull();
  expect(deferOutcome({...branch,consequence:{...consequence,text:'浪'.repeat(2048)}},1,'')).toBeNull();
});
