import { mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import { prepareLineDrafts, lineDraftText } from '@/services/excerptScene';
import { downloadBlob } from '@/utils/downloadBlob';
import type { SavedExcerpt, SourceCheck } from '@/services/excerptDrafts';
import { readReviewReply, reviewRows, reviewUnit } from '@/services/excerptReviewBrief';
import ExcerptReviewBrief from '../ExcerptReviewBrief.vue';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));
vi.mock('@/utils/downloadBlob',()=>({downloadBlob:vi.fn()}));

const hit={unit_id:'private-manuscript',path:'私有路径',body_digest:'私有版本',display_path:'私有标题',
  matched:'等我。',line:1,column:1,offset:20,revision:'原稿版本',before:'秘密伏笔',after:'大结局'};
const item:SavedExcerpt={id:'private-id',version:2,speaker:'私有人物',text:'旧句\n\n等我。\n回家。\n尾声',
  fork:false,branches:[],hit,line_sources:{2:hit,3:{...hit,matched:'回家。'},4:hit},
  shots:[{line:2,bg:'私有素材',caption:'私有镜头'}],locked_lines:[3]};
const current={...hit,revision:'改稿',matched:'别等了。'};
const checks:SourceCheck[]=[
  {line:null,status:'candidate',display_path:'夜',current},
  {line:2,status:'candidate',display_path:'夜',current},
  {line:3,status:'removed',display_path:'夜'},
  {line:4,status:'changed',display_path:'夜'},
];

it('只送已绑定且作者勾选的一句，助手答复只在试用后送入对应播放位置的编辑框',async()=>{
  const view=mount(ExcerptReviewBrief,{props:{item,checks,busy:false}});
  const panel=view.get('details');
  panel.element.open=true;
  await panel.trigger('toggle');
  const boxes=view.findAll('input');
  expect(boxes).toHaveLength(2);
  expect(view.find('textarea').exists()).toBe(false);
  await boxes[0].setValue(true);
  await vi.waitFor(()=>expect(view.find('.actions').exists()).toBe(true));
  await view.get('button[aria-expanded]').trigger('click');
  const message=view.get<HTMLTextAreaElement>('textarea[readonly]').element.value;
  expect(message).not.toMatch(/private|私有|伏笔|大结局|回家|旧句|尾声/);
  const payload=JSON.parse(message.split('\n\n').at(-1)!);
  const binding=payload.units[0].targets[0];
  expect(binding).toEqual({kind:'dialogue',base:'等我。',current:'等我。',proposed:'别等了。',locked:false,
    target:expect.stringMatching(/^line-[0-9a-f]{24}$/)});
  await view.findAll('button').find(b=>b.text()==='lineBrief.download')!.trigger('click');
  expect(downloadBlob).toHaveBeenCalledWith(expect.any(Blob),'SparkArc.adaptation.json');
  await view.get('textarea:not([readonly])').setValue(JSON.stringify([
    {target:binding.target,reason:'留一点余地',suggestion:'别等我了。'}]));
  expect(view.emitted('draft')).toBeUndefined();
  await view.get('.reply button').trigger('click');
  expect(view.emitted('draft')).toEqual([[[{index:1,quote:'等我。',suggestion:'别等我了。'}]]]);
  expect(view.text()).not.toContain('lineBrief.sync');
  await view.get('textarea:not([readonly])').setValue(JSON.stringify([
    {target:binding.target,reason:'已与原文一致',suggestion:'别等了。'}]));
  await view.findAll('button').find(button=>button.text()==='lineBrief.sync')!.trigger('click');
  expect(view.emitted('compare')).toEqual([[current,2]]);
  expect(view.emitted('draft')).toHaveLength(1);
  view.unmount();
});

it('拒绝错版、重号、锁定改写、消失原文和额外指令',async()=>{
  const [line,removed]=reviewRows(item,checks);
  const key=(await reviewUnit(item,line)).targets[0].target;
  const changed=(await reviewUnit(item,{...line,source:'新版'})).targets[0].target;
  const answer={target:key,reason:'理由',suggestion:'明天走。'};
  const selected=new Map([[key,line]]);
  for(const invalid of [[answer,answer],[{...answer,target:changed}],[{...answer,suggestion:'一\n二'}],
    [{...answer,write:true}]]){
    expect(()=>readReviewReply(JSON.stringify(invalid),item,selected)).toThrow();
  }
  for(const row of [removed,{...line,source:null},{...line,locked:true}]){
    const map=new Map([[key,row]]);
    expect(()=>readReviewReply(JSON.stringify([answer]),{...item,locked_lines:row.locked?[row.line]:[]},map)).toThrow();
    expect(readReviewReply(JSON.stringify([{...answer,suggestion:''}]),item,map)[0].suggestion).toBeUndefined();
  }
  expect(reviewRows(item,checks.map(check=>({...check,status:'candidate',current:{...current,matched:'甲\n乙'}})))).toEqual([]);
});

it('可一次试用多条回信，不带入未选择的台词',async()=>{
  const draft={...item,locked_lines:[]};
  const updates=checks.map(row=>row.line===3 ? {...row,status:'candidate' as const,current} : row);
  const view=mount(ExcerptReviewBrief,{props:{item:draft,checks:updates,busy:false}});
  const panel=view.get('details');
  panel.element.open=true;
  await panel.trigger('toggle');
  for(const box of view.findAll('.choices input')) await box.setValue(true);
  await vi.waitFor(()=>expect(view.find('.actions').exists()).toBe(true));
  const units=await Promise.all(reviewRows(draft,updates).map(row=>reviewUnit(draft,row)));
  const raw=JSON.stringify(units.map((unit,i)=>({target:unit.targets[0].target,reason:'简练',suggestion:'改句'+i})));
  await view.get('textarea:not([readonly])').setValue(raw);
  const choices=view.findAll('.reply input');
  expect(choices).toHaveLength(2);
  await choices[1].setValue(true);
  const apply=view.findAll('button').find(b=>b.text()==='lineBrief.stage')!;
  await apply.trigger('click');
  expect(view.emitted('draft')?.[0]).toEqual([[{index:2,quote:'回家。',suggestion:'改句1'}]]);
  await choices[0].setValue(true);
  await apply.trigger('click');
  expect(view.emitted('draft')?.[1][0]).toHaveLength(2);
  view.unmount();
});

it('试演保留换行，批中有锁定、错位、已有草稿或全文超长则不带入任何一句',()=>{
  const source='灯\r\n\r\n船';
  const changes=[{index:0,quote:'灯',suggestion:'灯灭了'},{index:1,quote:'船',suggestion:'船开了'}];
  const drafts=prepareLineDrafts(source,changes,[],{})!;
  expect(lineDraftText(source,drafts)).toBe('灯灭了\r\n\r\n船开了');
  expect(prepareLineDrafts(source,changes,[2],{})).toBeUndefined();
  expect(prepareLineDrafts(source,changes,[],{2:'手改'})).toBeUndefined();
  expect(prepareLineDrafts(source+'票',changes,[],{})).toBeUndefined();
  expect(prepareLineDrafts(source+'\n'+'字'.repeat(8186),changes,[],{})).toBeUndefined();
});
