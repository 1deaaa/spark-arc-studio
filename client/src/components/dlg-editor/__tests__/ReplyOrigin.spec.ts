import { flushPromises, mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import { checkExcerptSources, type SavedExcerpt, type SourceCheck } from '@/services/excerptDrafts';
import { type ReviewedReply } from '@/services/readingBatch';
import ReplyOrigin from '../ReplyOrigin.vue';
import ReplyMargins from '../ReplyMargins.vue';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));
vi.mock('@/services/excerptDrafts',()=>({checkExcerptSources:vi.fn()}));

const hit={path:'a',display_path:'第一章',offset:0,revision:'r',line:1,column:1,
  matched:'整段',before:'前文',after:'后文'};
const item:SavedExcerpt={id:'1',version:1,hit,text:'来信\n\n 夜深 ',speaker:'灯',fork:false,branches:[],
  line_sources:{2:{...hit,matched:'单句出处'}}};
const props={item,project:'夜',line:1,quote:'夜深',busy:false};
const base:SourceCheck={line:null,status:'verified',display_path:'第一章'};
const check=vi.mocked(checkExcerptSources);

it('核对时按物理行号追溯新位置，原段与单句不可互换',async()=>{
  const view=mount(ReplyOrigin,{props});
  expect(check).not.toHaveBeenCalled();
  const current={...hit,matched:'单句出处',line:7};
  check.mockResolvedValueOnce([base,{...base,line:2,status:'intact',current}]);
  await view.get('button').trigger('click');
  await flushPromises();
  expect(view.text()).toContain('前文单句出处后文');
  expect(view.text()).not.toContain('整段');
  await view.findAll('button')[1].trigger('click');
  expect(view.emitted('source')).toEqual([[current]]);
  await view.setProps({line:0,quote:'来信'});
  check.mockResolvedValueOnce([base]);
  await view.get('button').trigger('click');
  await flushPromises();
  expect(view.text()).toContain('sourceAudit.passage');
  expect(view.text()).toContain('整段');
  view.unmount();
});

it('候选、错句与晚到的旧版核对均不能打开原稿',async()=>{
  const view=mount(ReplyOrigin,{props});
  check.mockResolvedValueOnce([base,{...base,line:2,status:'candidate',current:hit}]);
  const click=async()=>{await view.get('button').trigger('click');await flushPromises();};
  await click();
  expect(view.text()).toContain('sourceAudit.candidate');
  expect(view.findAll('button')).toHaveLength(1);
  await view.setProps({quote:'不同'});
  check.mockResolvedValueOnce([base,{...base,line:2}]);
  await click();
  expect(view.text()).not.toContain('单句出处');
  await view.setProps({quote:'夜深'});
  let finish!:(checks:SourceCheck[])=>void;
  check.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));
  await click();
  await view.setProps({item:{...item,version:2}});
  finish([base,{...base,line:2}]);
  await flushPromises();
  expect(view.text()).not.toContain('单句出处');
  expect(check.mock.calls.at(-1)?.[2].aborted).toBe(true);
  view.unmount();
});

it('旁批先扣掉前言，前言和分支同文也不冒认开场来源',()=>{
  const copy={speaker:'灯',lead:['夜深'],lines:['夜深'],pause:1,branches:[{label:'走',lines:['夜深'],changes:[]}]};
  const reply={branch:0,margins:[0,1,2].map(at=>({at,comment:'?',suggestion:''}))} as ReviewedReply;
  const view=mount(ReplyMargins,{props:{copy,reply},slots:{origin:({line,quote})=>'出处'+line+quote}});
  expect(view.text().match(/出处\d夜深/g)).toEqual(['出处0夜深']);
  view.unmount();
});
