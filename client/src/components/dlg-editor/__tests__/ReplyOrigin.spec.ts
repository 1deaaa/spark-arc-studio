import { flushPromises, mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import { checkExcerptSources, type SavedExcerpt, type SourceCheck } from '@/services/excerptDrafts';
import { type ReviewedReply } from '@/services/readingBatch';
import {h} from 'vue';
import {compileExcerpt,excerptRows,replyLineDraft} from '@/services/excerptScene';
import TrialStage from '../TrialStage.vue';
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

it('建议只能暂存到核对过的未锁定单句，不能覆盖作者草稿或引入控制行',()=>{
  const rows=excerptRows('第一句\n\n 第二句 ');
  const draft=(text:string,locks:number[]=[],existing:Record<number,string>={})=>
    replyLineDraft(rows,1,'第二句',text,locks,existing);
  expect(draft('试改')).toEqual({row:{id:2,text:' 第二句 '},text:'试改'});
  expect(draft('试改',[2])).toBeUndefined();
  expect(draft('试改',[],{2:'手改'})).toBeUndefined();
  expect(draft('甲\n乙')).toBeUndefined();
  expect(draft('@next 另一场')).toBeUndefined();
  expect(replyLineDraft(rows,0,'第二句','错位',[],{})).toBeUndefined();
  expect(rows[1].text).toBe(' 第二句 ');
});

it('原镜试读按分支和前言定位，建议只作文本，不触发命令或改稿',async()=>{
  const scenes=compileExcerpt('渡口','青','门口',[{label:'走',outcome:'出发'},{label:'留',outcome:'等候'}])!.scenes;
  const snapshot=JSON.stringify(scenes);
  const copy={speaker:'青',lead:['序'],lines:['门口'],pause:1,branches:[
    {label:'走',lines:['出发'],changes:[]},{label:'留',lines:['等候'],changes:[]}]};
  const reply={branch:1,margins:[{at:2,comment:'短一点',suggestion:'@next 另一场'}]} as ReviewedReply;
  const view=mount(ReplyMargins,{props:{copy,reply},slots:{stage:({line,branch,quote,text})=>
    h(TrialStage,{scenes,index:line,route:branch ?? -1,replacement:{quote,text}})}});
  expect(view.findComponent(TrialStage).exists()).toBe(false);
  const panel=view.get('details');
  (panel.element as HTMLDetailsElement).open=true;
  await panel.trigger('toggle');
  const trial=view.getComponent(TrialStage);
  expect(trial.text()).toContain('@next 另一场');
  await trial.findAll('button').find(b=>b.text()==='imageTrial.portrait')!.trigger('click');
  await panel.findAll('button').find(b=>b.text()==='letter.tryOriginal')!.trigger('click');
  expect(trial.text()).toContain('等候');
  expect(trial.text()).not.toContain('@next');
  expect(JSON.stringify(scenes)).toBe(snapshot);
  view.unmount();
});

it('旁批先扣掉前言，前言和分支同文也不冒认开场来源',()=>{
  const copy={speaker:'灯',lead:['夜深'],lines:['夜深'],pause:1,branches:[{label:'走',lines:['夜深'],changes:[]}]};
  const reply={branch:0,margins:[0,1,2].map(at=>({at,comment:'?',suggestion:''}))} as ReviewedReply;
  const view=mount(ReplyMargins,{props:{copy,reply},slots:{origin:({line,quote})=>'出处'+line+quote}});
  expect(view.text().match(/出处\d夜深/g)).toEqual(['出处0夜深']);
  view.unmount();
});
