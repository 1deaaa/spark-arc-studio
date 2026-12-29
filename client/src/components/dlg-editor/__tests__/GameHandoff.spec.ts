import { mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import {fetchWithAuth} from '@/services/apiClient';
import { downloadBlob } from '@/utils/downloadBlob';
import GameHandoff from '../GameHandoff.vue';
import { eventEntrances } from '@/services/gamePackage';
import { compareHostRecords, gameBaseline, parseGameReport } from '@/services/gameReport';
import { flushPromises } from '@vue/test-utils';
import { compileExcerpt, type StageBranch } from '@/services/excerptScene';
import { branchStops, parseProposals, proposedBranches } from '@/services/gameProposal';

vi.mock('@/services/apiClient',()=>({fetchWithAuth:vi.fn()}));
vi.mock('@/utils/downloadBlob', () => ({ downloadBlob: vi.fn() }));
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string,params:unknown) =>
  ['gameRecovery.task','gameRecovery.eventTask','gameExport.checkId'].includes(key) ? JSON.stringify(params) : key }) }));

it('按本地交接单显示宿主位置之前的选择与信号，不泄露后续走法',async()=>{
  const arc='启航\n停泊';
  const routes=[{id:'a',choices:['登船','秘密结局'],events:['arrive','later'],ending:'到港'}];
  const sample={route:0,step:2,choices:1,events:1};
  const make=(samples:unknown)=>({format:'sparkarc.replay.v1',engines:['Unity'],routes:1,baseline,note:'',
    host:{Unity:[{line:2,kind:'state',count:1,samples}]}});
  const baseline=await gameBaseline(arc,routes,'');
  for (const invalid of [[sample,sample],[{...sample,step:0}],[{...sample,route:1}],[{...sample,events:3}],null]) {
    expect(()=>parseGameReport(JSON.stringify(make(invalid)),arc,routes)).toThrow();
  }
  const view=mount(GameHandoff,{props:{arc,routes,canJump:true,labels:{events:{arrive:'抵达港口'}}}});
  const picker=view.get('input[type=file]');
  Object.defineProperty(picker.element,'files',{value:[{size:1024,text:async()=>JSON.stringify(make([sample]))}]});
  await picker.trigger('change');
  await vi.waitFor(()=>expect(view.text()).toContain('gameHost.sampleTitle'));
  const panel=view.getComponent({name:'HostRoutes'});
  expect(panel.text()).toContain('登船');
  expect(panel.text()).not.toContain('秘密结局');
  expect(panel.text()).not.toContain('later');
  await panel.get('button').trigger('click');
  expect(view.emitted('jump')).toEqual([[{...sample,line:2,kind:'line'}]]);
  view.unmount();
});

it('同版独立回执只并读实测字段，错误文件保留首份，换稿同时失效', async()=>{
  const arc='开门';
  const routes=[{id:'A',choices:[],ending:'入场'}];
  const baseline=await gameBaseline(arc,routes,'');
  const first={format:'sparkarc.replay.v1',engines:['Unity'],routes:1,baseline,note:'甲方附言',
    recovery:{Unity:'memory'},host:{Unity:[{line:1,kind:'state',count:1}]}};
  const second={...first,engines:['Godot'],note:'乙方附言',recovery:{Godot:'restart'},
    host:{Godot:[{line:1,kind:'state',count:2}]}};
  const view=mount(GameHandoff,{props:{arc,routes}});
  async function load(data:unknown,i:number,expected:string) {
    const picker=view.findAll('input[type=file]')[i];
    Object.defineProperty(picker.element,'files',{configurable:true,value:[{size:512,text:async()=>JSON.stringify(data)}]});
    await picker.trigger('change');
    await vi.waitFor(()=>expect(view.text()).toContain(expected));
  }
  await load(first,0,'甲方附言');
  await load(first,1,'gameHost.needOther');
  await load({...second,baseline:'f'.repeat(64)},1,'gameExport.outdated');
  expect(view.text()).toContain('甲方附言');
  await load(second,1,'gameHost.quantity');
  expect(view.text()).toContain('gameRecovery.memory');
  expect(view.text()).toContain('gameRecovery.restart');
  expect(view.text()).not.toContain('乙方附言');
  await view.findAll('.sources button').find(b=>b.text()==='Godot')!.trigger('click');
  expect(view.text()).toContain('乙方附言');
  expect(view.text()).not.toContain('甲方附言');
  await load({},0,'gameHost.retained');
  expect(view.text()).toContain('gameHost.quantity');
  await view.findAll('.sources button').at(-1)!.trigger('click');
  expect(view.text()).not.toContain('gameHost.quantity');
  expect(view.text()).toContain('乙方附言');
  await load(first,1,'gameHost.quantity');
  await view.setProps({arc:'关门'});
  expect(view.text()).not.toMatch(/甲方附言|乙方附言|gameHost.quantity/);
  view.unmount();
});

it('多处插入只突出未配对位置，重复访问不猜测，原始委托保留首差与真实编号',async()=>{
  const a={line:1,kind:'action' as const,count:1};
  const b={line:2,kind:'state' as const,count:2};
  const c={line:3,kind:'rejected' as const,count:0,secret:'玩家资料'};
  const engines:('Unity'|'Godot')[]=['Unity','Godot'];
  const compare=(Unity:(typeof a|typeof b|typeof c)[],Godot:(typeof a|typeof b|typeof c)[])=>
    compareHostRecords({engines,host:{Unity,Godot}}).alignment;
  expect(compare([a,a,b],[a,b])).toEqual({engine:'Unity',ambiguous:true});
  expect(compare([a,b,c],[b,a])).toBeUndefined();
  expect(compare([a,c,b],[a,{...b,count:3}])).toBeUndefined();
  expect(compare([a,b],[c,a,c,b])).toMatchObject({engine:'Godot',unmatched:[{position:1},{position:3}]});
  const arc='登船\n靠岸\n拒绝';
  const routes=[{id:'A',choices:[],ending:'抵达'}];
  const baseline=await gameBaseline(arc,routes,'');
  const report={format:'sparkarc.replay.v1',engines,routes:1,baseline,note:'',host:{Unity:[a,c,b],Godot:[a,b]}};
  const view=mount(GameHandoff,{props:{arc,routes}});
  const picker=view.get('input[type=file]');
  Object.defineProperty(picker.element,'files',{value:[{size:512,text:async()=>JSON.stringify(report)}]});
  await picker.trigger('change');
  await vi.waitFor(()=>expect(view.text()).toContain('gameHost.offset'));
  const host=view.getComponent({name:'HostReceipt'});
  expect(host.text()).toContain('Unity #2');
  expect(host.text()).not.toContain('gameHost.state');
  await host.findAll('button').find(button=>button.text()==='gameHost.raw')!.trigger('click');
  expect(host.text()).toContain('gameHost.state');
  const task=host.findAll('details').find(d=>d.get('summary').text()==='outcome.delegate')!;
  (task.element as HTMLDetailsElement).open=true;
  await task.trigger('toggle');
  const text=host.get<HTMLTextAreaElement>('textarea').element.value;
  expect(JSON.parse(text.split('\n\n').at(-1)!)).toMatchObject({position:2,
    alignment:{engine:'Unity',unmatched:[{position:2,line:3,kind:'rejected'}]}});
  expect(text).not.toContain('玩家资料');
  view.unmount();
});

it('双端报告保留重复访问，指出顺序、数量或尾部差异，开发委托只带定位数据',async()=>{
  const arc='渡船\n未公开的结局';
  const routes=[{id:'A',choices:[],ending:'抵达'}];
  const action={line:1,kind:'action' as const,count:1,private:'玩家资料'};
  const state={line:2,kind:'state' as const,count:2};
  const engines=['Unity','Godot'] as ('Unity'|'Godot')[];
  const pair=(Godot:typeof state[]|typeof action[])=>compareHostRecords({engines,host:{Unity:[action,action],Godot}});
  expect(pair([action]).first).toMatchObject({at:1,difference:'short'});
  expect(pair([state]).first?.difference).toBe('sequence');
  expect(pair([action,action]).first).toBeUndefined();
  expect(compareHostRecords({engines,host:{Unity:[action]}}).missing).toEqual(['Godot']);
  const baseline=await gameBaseline(arc,routes,'');
  const result={format:'sparkarc.replay.v1',engines,routes:1,baseline,note:'私密备注',
    host:{Unity:[action,state],Godot:[action,{...state,count:1,private:'玩家资料'}]}};
  const view=mount(GameHandoff,{props:{arc,routes}});
  const picker=view.get('input[type=file]');
  Object.defineProperty(picker.element,'files',{value:[{size:512,text:async()=>JSON.stringify(result)}]});
  await picker.trigger('change');
  await vi.waitFor(()=>expect(view.text()).toContain('gameHost.quantity'));
  const host=view.getComponent({name:'HostReceipt'});
  expect(host.text()).toContain('未公开的结局');
  expect(host.text()).not.toContain('gameHost.action');
  const task=host.findAll('details').find(d=>d.text().includes('outcome.delegate') && d.get('summary').text()==='outcome.delegate')!;
  (task.element as HTMLDetailsElement).open=true;
  await task.trigger('toggle');
  const text=host.get<HTMLTextAreaElement>('textarea').element.value;
  expect(JSON.parse(text.split('\n\n').at(-1)!)).toMatchObject({baseline,position:2,Unity:{count:2},Godot:{count:1}});
  expect(text).not.toMatch(/玩家资料|私密备注|未公开/);
  view.unmount();
});

it('同版回执在本地定位缺测台词，补测委托只提供版本',async()=>{
  const arc='岸边\n船已靠岸';
  const routes=[{id:'A',choices:[],ending:'下船'}];
  const result={format:'sparkarc.replay.v1',engines:['Godot'],recovery:{Godot:'restart'},routes:1,
    baseline:await gameBaseline(arc,routes,''),note:'',event_coverage:{total:2,paired:1,examples:[{line:2,missing:'waiting'}]}};
  expect(parseGameReport(JSON.stringify(result)).host).toBeUndefined();
  const refused={line:1,kind:'rejected',count:0};
  for(const host of [{Unity:[refused]}, {Godot:[]}, {Godot:[{...refused,count:1}]}, {Godot:[{...refused,line:3}]}]){
    expect(()=>parseGameReport(JSON.stringify({...result,host}),arc)).toThrow();
  }
  for(const lost_ack of [['Unity'], ['Godot','Godot'], 'Godot', []]){
    expect(()=>parseGameReport(JSON.stringify({...result,host:{Godot:[refused]},lost_ack}),arc)).toThrow();
  }
  const observed={...result,lost_ack:['Godot'],host:{Godot:[refused,{line:1,kind:'state',count:2}]}};
  const gap=result.event_coverage.examples[0];
  for(const invalid of [{paired:3},{paired:2},{paired:0,examples:[gap,gap]},
    {examples:[{...gap,line:0}]},{examples:[{...gap,missing:'unknown'}]}]){
    expect(()=>parseGameReport(JSON.stringify({...result,event_coverage:{...result.event_coverage,...invalid}}))).toThrow();
  }
  const view=mount(GameHandoff,{props:{arc,routes}});
  const picker=view.get('input[type=file]');
  Object.defineProperty(picker.element,'files',{value:[{size:512,text:async()=>JSON.stringify(observed)}]});
  await picker.trigger('change');
  await vi.waitFor(()=>expect(view.text()).toContain('gameRecovery.waiting'));
  expect(view.text()).toContain('船已靠岸');
  expect(view.text()).toContain('gameHost.lostAck');
  expect(view.text()).toMatch(/gameHost.rejected.*岸边.*gameHost.state/);
  expect(JSON.parse((view.get('textarea[readonly]').element as HTMLTextAreaElement).value)).toEqual({baseline:result.baseline});
  await view.setProps({arc:'另一个版本'});
  expect(view.text()).not.toContain('gameRecovery.waiting');
  expect(view.text()).not.toContain('gameHost.state');
  view.unmount();
});

it('同名事件按编译入口对应台词，不合并场景或猜原文行号',()=>{
  const pack={entry:0,lines:['候船','到岸','江心'].map(text=>({text,choices:[]})),
    rules:[{event:'',scene:'渡口',entry:0},{event:'靠岸',scene:'甲',entry:2},{event:'靠岸',scene:'乙',entry:1}]};
  expect(eventEntrances(pack).map(row=>[row.scene,row.text,row.line])).toEqual([
    ['甲','江心',undefined],['乙','到岸',undefined],
  ]);
});

it('下载后可交给指定引擎，委托只绑定本次版本，改走法后清除',async()=>{
  const routes=[{id:'A',choices:['点灯'],ending:'有人来接',events:['靠岸']}];
  const view=mount(GameHandoff,{props:{arc:'夜晚',idea:'灵感私稿',routes}});
  try {
    expect(view.text()).not.toContain('有人来接');
    const preview=view.get('details');
    preview.element.open=true;
    await preview.trigger('toggle');
    expect(view.text()).toContain('有人来接');
    expect(view.text()).not.toContain('idea.txt');
    await view.get('input[type=checkbox]').setValue(true);
    expect(view.text()).toContain('idea.txt');
    await view.setProps({idea:'新灵感'});
    expect(view.text()).not.toContain('idea.txt');
    await view.get('button').trigger('click');
    await vi.waitFor(()=>expect(view.find('select').exists()).toBe(true));
    await view.get('select').setValue('Godot');
    const brief=(view.get('textarea[readonly]').element as HTMLTextAreaElement).value;
    expect(brief).toContain('Godot');
    expect(brief).toContain('gameExport.eventTask');
    expect(brief).not.toContain('靠岸');
    expect(brief).toContain(await gameBaseline('夜晚',routes,''));
    expect(brief).not.toMatch(/夜晚|灵感私稿|新灵感|点灯|有人来接/);
    await view.setProps({routes:[{id:'B',choices:['离开']}]});
    expect(view.find('textarea[readonly]').exists()).toBe(false);
  } finally {view.unmount();}
});

it('只采纳选中的分支，保留灯光绑定，拒绝旧稿、重名和额外动作', async () => {
  const branches = [{ label: '进门', outcome: '有光', lightMain: true }, { label: '离开', outcome: '天黑' }];
  const routes = [{ id: '1' }, { id: '2' }];
  const view = mount(GameHandoff, { props: { arc: '雨夜', routes, branches } });
  const data = { format: 'sparkarc.proposal.v1', baseline: await gameBaseline('雨夜', routes, ''),
    changes: branches.map(b => ({ choice: b.label, label: b.label, reason: '让玩家看到变化',
      outcome: b.outcome + '。', consequence: { cost: '票', reward: '信', event: '', text: '回家' } })) };
  const edits = parseProposals(data, branches);
  expect(proposedBranches(branches, edits, [0, 1])?.[1].outcome).toBe('天黑。');
  edits[0].next.label = '离开';
  expect(proposedBranches(branches, edits, [0])).toBeNull();
  expect(() => parseProposals({ ...data, changes: [{ ...data.changes[0], act: '任意动作' }] }, branches)).toThrow();
  const picker = view.get('input[type=file]');
  Object.defineProperty(picker.element, 'files', { value: [{ size: 512, text: async () => JSON.stringify(data) }] });
  await picker.trigger('change');
  await vi.waitFor(() => expect(view.text()).toContain('让玩家看到变化'));
  expect(view.emitted('update:branches')).toBeUndefined();
  await view.get('input[type=checkbox]').setValue(true);
  await view.get('.rules input').setValue(true);
  await view.findAll('button').find(b => b.text() === 'gameExport.adopt')!.trigger('click');
  expect(view.emitted('update:branches')).toEqual([[[
    { ...branches[0], outcome: '有光。', consequence: data.changes[0].consequence }, branches[1],
  ]]]);
  await view.setProps({ arc: '晴天' });
  await picker.trigger('change');
  await vi.waitFor(() => expect(view.text()).toContain('gameExport.staleProposal'));
});

it('交接当前稿与作者意图，原著和灵感需要单独勾选', async () => {
  const view = mount(GameHandoff, { props: { arc: '旧稿', novel: '小说原文', idea: '灵感' } });
  const download = async () => {
    await view.get('button').trigger('click');
    const [blob, name] = vi.mocked(downloadBlob).mock.lastCall!;
    expect(name).toBe('SparkArc.handoff.json');
    const text = await new Promise<string>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result));
      reader.onerror = reject;
      reader.readAsText(blob);
    });
    return JSON.parse(text);
  };
  await view.get('textarea').setValue('点灯会暴露藏身处');
  const first = await download();
  expect((view.get('textarea[readonly]').element as HTMLTextAreaElement).value).toContain('gameExport.sourceOnly');
  expect(first.intent).toBe('点灯会暴露藏身处');
  expect(first.files).toEqual({ 'story.arc': '旧稿' });
  await view.setProps({ arc: '新稿' });
  await view.get('input').setValue(true);
  expect((await download()).files).toEqual({
    'story.arc': '新稿', 'novel.md': '小说原文', 'idea.txt': '灵感',
  });
});

it('回执只展示匹配的样例结果，修改设计说明后立即失效', async () => {
  const routes = [{ id: '1', choices: ['推开门'], ending: '雨停了' }];
  const result = { format: 'sparkarc.replay.v1', engines: ['Godot'], routes: 1,
    changes: { added: [], updated: [0], removed: 0, script: true, intent: false, saves: "dialogue",
      first: [{ route: 0, step: 1, line: 4, kind: 'line' }] },
    baseline: await gameBaseline('雨夜', routes, ''), note: '灯已点亮' };
  expect(() => parseGameReport(JSON.stringify({ ...result, changes: { ...result.changes, added: [0] } }))).toThrow();
  expect(() => parseGameReport(JSON.stringify({ ...result, changes: { ...result.changes, updated: [1] } }))).toThrow();
  expect(() => parseGameReport(JSON.stringify({ ...result, engines: ['other'] }))).toThrow();
  expect(() => parseGameReport(JSON.stringify({ ...result, changes: { ...result.changes,
    first: [{ route: 1, step: 0, line: 3, kind: 'line' }] } }))).toThrow();
  for (const recovery of [{Unity:'restart'},{Godot:'unknown'},null,[]]) {
    expect(()=>parseGameReport(JSON.stringify({...result,recovery}))).toThrow();
  }
  expect(parseGameReport(JSON.stringify({...result,recovery:{Godot:'memory'}})).recovery?.Godot).toBe('memory');
  const view = mount(GameHandoff, { props: { arc: '雨夜', routes, canJump: true } });
  const picker = view.get('input[type=file]');
  Object.defineProperty(picker.element, 'files', { value: [{ size: 100, text: async () => JSON.stringify(result) }] });
  await picker.trigger('change');
  await flushPromises();
  await vi.waitFor(() => expect(view.text()).toContain('灯已点亮'));
  expect(view.text()).toContain('gameRecovery.legacy');
  const task=view.get('textarea[readonly]');
  const brief=(task.element as HTMLTextAreaElement).value;
  expect(brief).toContain(result.baseline);
  expect(brief).toContain('Godot');
  expect(brief).not.toContain('Unity');
  expect(brief).not.toContain('灯已点亮');
  expect(brief).not.toContain('推开门');
  await view.get('input[value="Godot"]').setValue(false);
  expect(view.find('textarea[readonly]').exists()).toBe(false);
  Object.assign(result,{recovery:{Godot:'restart'}});
  await picker.trigger('change');
  await vi.waitFor(()=>expect(view.text()).toContain('gameRecovery.restart'));
  expect(view.text()).not.toContain('gameRecovery.delegate');
  expect(view.text()).toContain('推开门');
  expect(view.text()).toContain('雨停了');
  expect(view.text()).toContain('gameExport.routeUpdated');
  expect(view.text()).toContain('saveReview.dialogue');
  await view.findAll('button').find(b => b.text() === 'replayChange.jump')!.trigger('click');
  expect(view.emitted('jump')).toEqual([[result.changes.first[0]]]);
  await view.get('textarea').setValue('不要点灯');
  expect(view.text()).toContain('gameExport.outdated');
  expect(view.text()).not.toContain('灯已点亮');
  expect(view.text()).not.toContain('雨停了');
});

it('双端委托只收到一端的重启回执，补验默认只选未交付的一端',async()=>{
  const routes=[{id:'A',choices:['点灯'],ending:'有人来接'}];
  const view=mount(GameHandoff,{props:{arc:'夜晚',routes}});
  await view.get('button').trigger('click');
  await vi.waitFor(()=>expect(view.find('select').exists()).toBe(true));
  await view.get('select').setValue('Unity + Godot');
  const result={format:'sparkarc.replay.v1',engines:['Godot'],routes:1,
    recovery:{Godot:'restart'},baseline:await gameBaseline('夜晚',routes,''),note:'通过'};
  const picker=view.get('input[type=file]');
  Object.defineProperty(picker.element,'files',{value:[{size:220,text:async()=>JSON.stringify(result)}]});
  await picker.trigger('change');
  await vi.waitFor(()=>expect(view.text()).toContain('three.pending'));
  const task=(view.get('textarea[readonly]').element as HTMLTextAreaElement).value;
  expect(task).toContain('Unity');
  expect(task).not.toContain('Godot');
  view.unmount();
});

it('采纳前按原主线试走，助手漏传任务字段时默认保留规则，撤选后不沿用上次授权',async()=>{
  const quest={name:'寄信',step:'complete' as const,requires:'见面',excludes:''};
  const consequence={cost:'票',owned:true,event:'靠岸',reward:'回信',quest,text:'旧信'};
  const branches=[{label:'进门',outcome:'有光',lightMain:true,consequence},{label:'离开',outcome:'天黑'}];
  const compileCandidate=(next:StageBranch[])=>compileExcerpt('灯','青','原主线',next);
  const original=compileCandidate(branches)!;
  const routes=original.handoffRoutes;
  expect(branchStops(branches[0],routes)).toEqual([
    {missing_item:'票'},{quest:'寄信',state:'done'},{quest:'寄信',state:'available'},
    {quest:'见面',state:'active'},{waiting_for:'靠岸'},
  ]);
  expect(branchStops(branches[1],routes)).toEqual([]);
  const data={format:'sparkarc.proposal.v1',baseline:await gameBaseline(original.arc,routes,''),
    changes:[{choice:'进门',label:'敲门',outcome:'有光',reason:'试试',
      consequence:{cost:'',event:'',reward:'',text:'新信'}}]};
  const view=mount(GameHandoff,{props:{arc:original.arc,routes,branches,compileCandidate},
    slots:{trial:'<template #trial="{draft}"><pre>{{draft.arc}}</pre></template>'}});
  const picker=view.get('input[type=file]');
  Object.defineProperty(picker.element,'files',{value:[{size:600,text:async()=>JSON.stringify(data)}]});
  await picker.trigger('change');
  await vi.waitFor(()=>expect(view.text()).toContain('试试'));
  const select=view.get('.review label input');
  await select.setValue(true);
  const expected={...branches[0],label:'敲门',consequence:{...consequence,text:'新信'}};
  expect(view.get('pre').text()).toBe(compileCandidate([expected,branches[1]])!.arc.trim());
  await view.get('.rules input').setValue(true);
  expect(view.get('pre').text()).not.toContain('靠岸');
  await select.setValue(false);
  expect(view.find('pre').exists()).toBe(false);
  await select.setValue(true);
  expect(view.emitted('update:branches')).toBeUndefined();
  await view.findAll('button').find(b=>b.text()==='gameExport.adopt')!.trigger('click');
  expect(view.emitted('update:branches')).toEqual([[[expected,branches[1]]]]);
  expect(branches[0].consequence?.text).toBe('旧信');
  const change={choice:'进门',label:'敲门',outcome:'有光',reason:'文字'};
  const short=(value:unknown)=>parseProposals({...data,changes:[value]},branches)[0].next;
  expect(short(change).consequence).toEqual(consequence);
  expect(short({...change,consequence:{text:'新信'}})).toEqual(expected);
  expect(()=>short({...change,choice:'离开',consequence:{text:'插入'}})).toThrow();
  view.unmount();
});

it('单分支委托不带主线和另一结局，粘贴只允许本次文字，不沿用上一次待采纳的版本',async()=>{
  const branches=[{label:'上船',outcome:'风很大',lightMain:true,consequence:{event:'靠岸',cost:'票',reward:'信',text:'到了'}},
    {label:'等下一班',outcome:'秘密结局'}];
  const routes=[{id:'1',choices:['上船']},{id:'2',choices:['等下一班']}];
  const view=mount(GameHandoff,{props:{arc:'隐私主线',routes,branches,intent:'克制',novel:'秘密小说',
    compileCandidate:next=>compileExcerpt('码头','青','隐私主线',next)}});
  const panel=view.get('.letter');
  (panel.element as HTMLDetailsElement).open=true;
  await panel.trigger('toggle');
  await panel.get('select').setValue('0');
  await vi.waitFor(()=>expect(panel.find('button[aria-expanded]').exists()).toBe(true));
  await panel.get('button[aria-expanded]').trigger('click');
  const brief=panel.get<HTMLTextAreaElement>('textarea[readonly]').element.value;
  expect(brief).toContain('靠岸');
  expect(brief).not.toMatch(/隐私主线|秘密结局|秘密小说|等下一班|lightMain/);
  const response=JSON.parse(brief.split('\n\n').at(-1)!);
  const edit={...response.changes[0],reason:'保留停顿',outcome:'风很大。'};
  async function paste(change:object){
    await panel.get('textarea:not([readonly])').setValue(JSON.stringify({...response,changes:[change]}));
    await panel.findAll('button').find(b=>b.text()==='proposalTrial.review')!.trigger('click');
  }
  await paste(edit);
  await vi.waitFor(()=>expect(view.text()).toContain('保留停顿'));
  expect(view.emitted('update:branches')).toBeUndefined();
  for(const bad of [{...edit,choice:'等下一班'},{...edit,consequence:null},{...edit,consequence:branches[0].consequence}]){
    await paste(bad);
    await vi.waitFor(()=>expect(view.text()).toContain('proposalTrial.invalid'));
    expect(view.find('.review').exists()).toBe(false);
  }
  await view.setProps({arc:'修订稿'});
  expect(panel.find('textarea').exists()).toBe(false);
  view.unmount();
});

it('放行前移动交票台词，填好新的即时回应才能试走，不覆写原分支',async()=>{
  const branches=[{label:'上船',outcome:'她递出票。',consequence:{event:'靠岸',cost:'船票',owned:true,reward:'回信',text:'信到了。'}},
    {label:'留下',outcome:'月亮升起来。'}];
  const compileCandidate=(next:StageBranch[])=>compileExcerpt('岸','青','汽笛响了。',next);
  const {arc,handoffRoutes:routes}=compileCandidate(branches)!;
  const data={format:'sparkarc.proposal.v1',baseline:await gameBaseline(arc,routes,''),
    changes:[{choice:'上船',label:'上船',outcome:'她交出船票。',reason:'交付'}]};
  const view=mount(GameHandoff,{props:{arc,routes,branches,compileCandidate},
    slots:{trial:'<template #trial="{draft}"><pre>{{draft.arc}}</pre></template>'}});
  const picker=view.get('input[type=file]');
  Object.defineProperty(picker.element,'files',{value:[{size:500,text:async()=>JSON.stringify(data)}]});
  await picker.trigger('change');
  await vi.waitFor(()=>expect(view.text()).toContain('交付'));
  await view.get('.review input').setValue(true);
  const panel=view.get('.timing');
  expect(panel.text()).toContain('inventoryTrial.before');
  expect(panel.text()).toContain('quest.waiting');
  const adopt=view.findAll('button').find(b=>b.text()==='gameExport.adopt')!;
  await panel.get('button').trigger('click');
  expect(adopt.attributes('disabled')).toBeDefined();
  expect(view.find('pre').exists()).toBe(false);
  await panel.get('textarea').setValue('她往口袋里摸去。');
  const expected={...branches[0],outcome:'她往口袋里摸去。',consequence:{...branches[0].consequence!,text:'她交出船票。\n信到了。'}};
  const updated=compileCandidate([expected,branches[1]])!;
  expect(view.get('pre').text()).toBe(updated.arc.trim());
  vi.mocked(fetchWithAuth).mockResolvedValueOnce(Response.json([
    {status:'blocked',key:'船票',actions:0,counters:{船票:0},text:expected.outcome,pending_scene:'branch_1'},
    {status:'event',key:'靠岸',actions:0,counters:{船票:1},text:expected.outcome,pending_scene:'branch_1'},
    {status:'end',key:'',actions:0,counters:{船票:0,回信:1},text:'信到了。',pending_scene:null},
  ]));
  await panel.findAll('button').find(b=>b.text()==='inventoryTrial.test')!.trigger('click');
  await flushPromises();
  expect(JSON.parse(String(vi.mocked(fetchWithAuth).mock.lastCall?.[1]?.body)).source).toBe(updated.arc);
  expect(panel.text()).toContain('回信 × 1');
  expect(panel.text()).toContain('船票 × 0');
  expect(view.emitted('update:branches')).toBeUndefined();
  await adopt.trigger('click');
  expect(view.emitted('update:branches')).toEqual([[[expected,branches[1]]]]);
  expect(branches[0].consequence?.text).toBe('信到了。');
  view.unmount();
});

it('读者复测只接收被点名的路线，试读仍用完整原作并保留缺票情形',async()=>{
  const branches=[{label:'上船',outcome:'她掏票。',consequence:{event:'靠岸',cost:'票',owned:true,reward:'信',text:'信到了。'}},
    {label:'留下',outcome:'月亮升起来。'}];
  const compileCandidate=(next:StageBranch[])=>compileExcerpt('岸','青','原主线',next);
  const original=compileCandidate(branches)!;
  const routes=original.routes.slice(0,1);
  const decision={version:'本次',routes:[routes[0].id],evidence:[]};
  const view=mount(GameHandoff,{props:{arc:original.arc,routes,branches,compileCandidate,decision},
    global:{stubs:{PlayOpening:{props:{draft:Object,previewOnly:Boolean},template:'<pre v-if="previewOnly">{{draft.arc}}</pre>'}}}});
  const baseline=await gameBaseline(original.arc,routes,'');
  const picker=view.get('input[type=file]');
  const submit=async(choice:string)=>{
    const data={format:'sparkarc.proposal.v1',baseline,changes:[{choice,label:choice,outcome:'她迟疑了。',reason:'缓一缓'}]};
    Object.defineProperty(picker.element,'files',{configurable:true,value:[{size:500,text:async()=>JSON.stringify(data)}]});
    await picker.trigger('change');
  };
  await submit('留下');
  await vi.waitFor(()=>expect(view.text()).toContain('gameExport.invalidFile'));
  expect(view.find('.review').exists()).toBe(false);
  await submit('上船');
  await vi.waitFor(()=>expect(view.find('.review input').exists()).toBe(true));
  await view.get('.review input').setValue(true);
  expect(view.get('.timing').text()).toContain('inventoryTrial.before');
  await vi.waitFor(()=>expect(view.get('pre').text()).toContain('月亮升起来。'));
  expect(view.get('pre').text()).toContain('她迟疑了。');
  expect(view.emitted('update:branches')).toBeUndefined();
});
