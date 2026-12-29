import { compileExcerpt } from '@/services/excerptScene';
import { compareOpenings, openingProfiles } from '@/services/playOpening';
import { flushPromises, mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import { fetchWithAuth } from '@/services/apiClient';
import { reviewDraft, reviewName, trialMoments } from '@/services/gameTrial';
import { gameBaseline, replayOutcomes } from '@/services/gameReport';
import crossing from '@/services/__tests__/trialBookmark.json';
import {bookmarkFile, createBookmark, readBookmark, matchesBookmark} from '@/services/trialBookmark';
import {playedPassage, decisionCopy, agentPrediction, decisionBrief} from '@/services/decisionReading';
import type { GameTrial } from '@/services/gameTrial';
import QuestComparison from '../../dlg-editor/QuestComparison.vue';
import TrialDialogue from '../TrialDialogue.vue';
import GameTrialDesk from '../GameTrialDesk.vue';

vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));
vi.mock('@/services/apiClient', () => ({ fetchWithAuth: vi.fn() }));

it('同句按角色选定实际落点，隐藏之后的选择，改稿时清除走法',async()=>{
  const send=vi.mocked(fetchWithAuth);
  send.mockReset().mockResolvedValueOnce(Response.json({
    arrivals:[{route:0,line:8,step:2,choices:1,events:0}],invalid:[1],
  }));
  const trial={package:{
    lines:['甲','乙'].map(speaker=>({scene:'岸',speaker,text:'等我。',choices:[],actions:[]})),
    source_map:{locations:[{line:3},{line:8}]},
  }} satisfies Pick<GameTrial,'package'>;
  const view=mount(TrialDialogue,{props:{trial,source:'旧稿',intent:'私密说明',disabled:false,displayScene:name=>name,
    routes:[{id:'boat',choices:['上船','未来选项']},{id:'lost',choices:[]}]}});
  try {
    const details=view.get('details');
    (details.element as HTMLDetailsElement).open=true;
    await details.trigger('toggle');
    await view.get('input').setValue('乙');
    expect(send).not.toHaveBeenCalled();
    await view.get('section button').trigger('click');
    await flushPromises();
    expect(JSON.parse(String(send.mock.calls[0][1]?.body)).at).toBe(1);
    expect(view.text()).toContain('上船');
    expect(view.text()).not.toContain('未来选项');
    expect(view.text()).toContain('findLine.invalid');
    await vi.waitFor(()=>expect(view.text()).toContain('findLine.copy'));
    await view.findAll('.paths button').find(button=>button.text().includes('上船'))!.trigger('click');
    expect(view.emitted('jump')?.[0][0]).toEqual({route:'boat',line:8,scene:'岸',step:2,choices:1,events:0});
    await view.setProps({source:'新稿'});
    expect(view.text()).not.toContain('上船');
  } finally { view.unmount(); send.mockReset(); }
});

it('复测定位按实际访问次数校验选择与事件，不把私信发给试玩服务',async()=>{
  const focus={route:'a',scene:'码头',line:2,step:1,choices:1,events:1};
  const input={
    format:'sparkarc.handoff.v1',reader_review:{focus,evidence:['私人回信']},
    files:{'story.arc':'钟声','routes.json':[{id:'a',choices:['上船'],events:['到港']}]},
  };
  expect(()=>reviewDraft({...input,reader_review:{focus:{...focus,choices:2}}})).toThrow();
  const view=mount(GameTrialDesk,{props:{draft:reviewDraft(input)}});
  try {
    let count=0;
    vi.mocked(fetchWithAuth).mockImplementation(async(_,options)=>{
      expect(JSON.parse(String(options?.body))).toEqual({source:'钟声',initial:{},choices:['上船'],events:['到港']});
      return Response.json({
        package:{lines:[{scene:'码头',speaker:'我',text:'又回来了',actions:[],choices:[]}],source_map:{locations:[{line:2}]}},
        visits:[{at:0,choices:0,events:0},{at:0,choices:1,events:count++}],status:'end',counters:{},
      });
    });
    const seek=async()=>{
      await view.findAll('button').find(b=>b.text().includes('routeReview.jump'))!.trigger('click');
      await flushPromises();
    };
    await seek();
    expect(view.text()).toContain('storyReview.mismatch');
    await seek();
    expect(view.text()).toContain('又回来了');
    expect(view.text()).not.toContain('storyReview.mismatch');
  } finally {view.unmount();}
});

it('从游戏报告试走后对照离开台词时的状态，继续阅读即撤下记录',async()=>{
  const arc='过门\n天明';
  const routes=[{id:'a',choices:[],ending:'天明'}];
  const draft=reviewDraft({format:'sparkarc.handoff.v1',files:{'story.arc':arc,'routes.json':routes},
    review_labels:{counters:{tickets:'船票'}}});
  const samples=[{route:0,step:0,choices:0,events:0}];
  const report={format:'sparkarc.replay.v1',baseline:await gameBaseline(arc,routes,''),note:'',
    engines:['Godot'],routes:1,host:{Godot:[{line:1,kind:'state',count:1,samples}]}};
  vi.mocked(fetchWithAuth).mockImplementation(async()=>Response.json({
    package:{lines:['过门','天明'].map(text=>({scene:'渡口',text,actions:[],choices:[]})),
      source_map:{locations:[{line:1},{line:2}]}},
    visits:[0,1].map(at=>({at,choices:0,events:0,counters:{tickets:1-at}})),status:'end',counters:{tickets:0},
  }));
  const view=mount(GameTrialDesk,{props:{draft}});
  try{
    const click=async(key:string)=>{
      await view.findAll('button').find(b=>b.text().includes(key))!.trigger('click');
      await flushPromises();
    };
    await click('gameTrial.start');
    await click('trialTrail.deliver');
    const picker=view.get('.handoff input[type=file]');
    Object.defineProperty(picker.element,'files',{value:[{size:400,text:async()=>JSON.stringify(report)}]});
    await picker.trigger('change');
    await vi.waitFor(()=>expect(view.text()).toContain('gameHost.tryStep'));
    await click('gameHost.tryStep');
    const text=view.get('aside.host-note').text();
    expect(text).toContain('Godot');
    expect(text).toContain('船票');
    expect(text).toContain('1 → 0');
    await click('gameTrial.next');
    expect(view.text()).not.toContain('gameHost.afterLine');
  }finally{view.unmount();}
});

it('从回执按原稿行号选择重复经过的步骤，不重跑路线或误选同文台词', async () => {
  const arc = '回来了\n回来了';
  const routes = [{id:'a',choices:[]}];
  const draft = reviewDraft({format:'sparkarc.handoff.v1',files:{'story.arc':arc,'routes.json':routes}});
  const report = {format:'sparkarc.replay.v1',baseline:await gameBaseline(arc,routes,''),note:'',
    engines:['Unity'],routes:1,host:{Unity:[{line:2,kind:'action',count:1}]}};
  const run = vi.fn(async () => Response.json({
    package:{lines:['车站','渡口'].map(scene=>({scene,text:'回来了',actions:[],choices:[]})),
      source_map:{locations:[{line:1},{line:2}]}},
    visits:[0,1,1].map(at=>({at,choices:0,events:0})), status:'end',counters:{},
  }));
  vi.mocked(fetchWithAuth).mockImplementation(run);
  const view=mount(GameTrialDesk,{props:{draft}});
  try {
    for (const key of ['gameTrial.start','trialTrail.deliver']) {
      await view.findAll('button').find(b=>b.text().includes(key))!.trigger('click');
      await flushPromises();
    }
    const picker=view.get('.handoff input[type=file]');
    Object.defineProperty(picker.element,'files',{value:[{size:400,text:async()=>JSON.stringify(report)}]});
    await picker.trigger('change');
    await vi.waitFor(()=>expect(view.text()).toContain('gameHost.context'));
    const context=view.findAll('details').find(d=>d.find('summary').exists() && d.get('summary').text()==='gameHost.context')!;
    context.element.open=true;
    await context.trigger('toggle');
    const select=context.get('select');
    expect(select.findAll('option').map(item=>item.element.value)).toEqual(['','1','2']);
    await select.setValue('2');
    expect(view.get('.top strong').text()).toBe('渡口');
    expect(run).toHaveBeenCalledTimes(1);
  } finally { view.unmount(); }
});

it('主动开始才发送剧本，从旧分岔改选时只保留已发生的信号', async () => {
  const draft = reviewDraft({
    format: 'sparkarc.handoff.v1', intent: '作者的说明', review_labels: { events: { 到港: '轮船靠岸' } },
    files: {
      'story.arc': '钟声', 'notes': '未发布的小说',
      'routes.json': [{ id: 'a', choices: ['上船', '下船'], events: ['到港', '离港'] }],
    },
  });
  const requests: unknown[] = [];
  vi.mocked(fetchWithAuth).mockImplementation(async (_, options) => {
    requests.push(JSON.parse(String(options?.body)));
    return Response.json({
      package: {
        lines: [{ scene: '码头', text: '听见了吗', actions: [], choices: [{ label: '上船' }, { label: '留下' }] }],
        source_map: { locations: [{ line: 2 }] },
      },
      visits: [{ at: 0, choices: 0, events: requests.length === 2 ? 1 : 0 }],
      status: 'choice',
    });
  });
  const view = mount(GameTrialDesk, { props: { draft }, global: { stubs: { GameHandoff: true } } });
  const click = async (label: string) => {
    const button = view.findAll('button').find(item => item.text().includes(label))!;
    expect(button.element.disabled).toBe(false);
    await button.trigger('click');
    await flushPromises();
  };
  expect(requests).toHaveLength(0);
  await click('gameTrial.start');
  await click('上船 → 下船');
  expect(reviewName(draft.labels, 'events', '到港')).toBe('轮船靠岸');
  expect(reviewName(draft.labels, 'events', 'constructor')).toBe('constructor');
  await click('留下');
  expect(requests).toEqual([
    { source: '钟声', initial: {}, choices: [], events: [] },
    { source: '钟声', initial: {}, choices: ['上船', '下船'], events: ['到港', '离港'] },
    { source: '钟声', initial: {}, choices: [1], events: ['到港'] },
  ]);
  view.unmount();
});

it('离场才结算，区分零与移除，保留无结局的阻塞回执', () => {
  const visits = [
    { at: 0, events: 0, choices: 0, counters: { ticket: 1 } },
    { at: 1, events: 0, choices: 0, mark: 'paid' },
    { at: 2, events: 0, choices: 0, counters: { ticket: 0 } },
  ];
  const moments = trialMoments({ visits, counters: {} });
  expect(moments[1]).toEqual({ counters: { ticket: 1 }, changes: [], mark: undefined });
  expect(moments[2].mark).toBe('paid');
  expect(moments[2].changes).toEqual([{ key: 'ticket', from: 1, to: 0 }]);
  expect(moments[3].changes).toEqual([{ key: 'ticket', from: 0, to: undefined }]);
  expect(replayOutcomes([{ choices: ['进门'], stop: 'blocked', stop_scene: '公会' }], undefined))
    .toMatchObject([{ choice: '进门', stop: 'blocked', scene: '公会' }]);
});

it('选择前只给可见对白，模拟回信必须匹配版本和选项，确认后才推进',async()=>{
  const lines=[
    {scene:'后台名',speaker:'姊',text:'灯在哪？',choices:[{label:'递给她',to:1},{label:'藏在包里',to:2}],actions:[]},
    {scene:'后续',speaker:'妹',text:'别放在窗前。',choices:[],actions:[]},
    {scene:'后续',speaker:'姊',text:'包怎么亮了？',choices:[],actions:[]},
  ];
  const first={package:{lines,source_map:{locations:[{line:3},{line:6},{line:11}]}},visits:[{at:0,choices:0,events:0,counters:{secret:2}}],status:'choice'};
  const copy=decisionCopy({...first,visits:[...first.visits,{at:2}]} as unknown as GameTrial,0,4)!;
  const brief=decisionBrief(copy,'123456789abc','读题');
  expect(brief).not.toMatch(/后台名|后续|窗前|怎么亮|secret|"to"/);
  const answer={page:'123456789abc',choice:1,reason:'她在找灯',expect:'她会接过去'};
  expect(()=>agentPrediction(JSON.stringify(answer),'different',copy)).toThrow();
  expect(()=>agentPrediction(JSON.stringify({...answer,choice:3}),answer.page,copy)).toThrow();
  const fetch=vi.mocked(fetchWithAuth);
  fetch.mockClear();
  fetch.mockResolvedValueOnce(Response.json(first)).mockResolvedValueOnce(Response.json({
    ...first,visits:[...first.visits,{at:1,choices:1,events:0}],status:'end',
  }));
  const view=mount(GameTrialDesk,{props:{draft:reviewDraft('灯')},global:{stubs:{GameHandoff:true}}});
  const click=async(key:string)=>{
    await view.findAll('button').find(b=>b.text().includes(key))!.trigger('click');
    await flushPromises();
  };
  await click('gameTrial.start');
  await click('trialTrail.read');
  const reading=view.get('details.reading');
  (reading.element as HTMLDetailsElement).open=true;
  await reading.trigger('toggle');
  await flushPromises();
  await vi.waitFor(()=>expect(view.text()).toContain('decision.agent'));
  await click('decision.agent');
  const request=(reading.get('textarea[readonly]').element as HTMLTextAreaElement).value;
  const page=JSON.parse(request.split('\n').at(-1)!).page;
  await reading.get('textarea:not([readonly])').setValue(JSON.stringify({...answer,page}));
  expect(fetch).toHaveBeenCalledTimes(1);
  await click('decision.follow');
  expect(JSON.parse(String(fetch.mock.calls[1][1]?.body)).choices).toEqual([0]);
  expect(reading.text()).toContain(answer.expect);
  expect(reading.text()).toContain('别放在窗前。');
  view.unmount();
});

it('试玩接续只带入声明的物件，走到结局后才可保留结算', async () => {
  const branches = [{label:'登船',outcome:'雾散了',consequence:{
    cost:'船票',owned:true,reward:'信',event:'',text:'抵岸。'
  }}];
  const scene = compileExcerpt('海港','船夫','请出示船票',branches)!;
  const {presets,carried,quests,titles}=openingProfiles(scene,branches,{船票:2,旧钥匙:4});
  expect(presets[0].initial).toEqual({船票:1});
  expect(carried).toEqual({船票:2});
  const result={船票:1,信:1};
  vi.mocked(fetchWithAuth).mockResolvedValueOnce(Response.json({
    package:{lines:[],source_map:{locations:[]}},visits:[],status:'end',counters:result
  }));
  const view=mount(GameTrialDesk,{props:{draft:reviewDraft(scene.arc),opening:{initial:carried,quests,titles}}});
  await flushPromises();
  expect(JSON.parse(String(vi.mocked(fetchWithAuth).mock.calls.at(-1)?.[1]?.body)).initial).toEqual(carried);
  expect(view.emitted('carry')).toBeUndefined();
  await view.findAll('button').find(btn=>btn.text()==='walkIn.keep')!.trigger('click');
  expect(view.emitted('carry')).toEqual([[result]]);
  view.unmount();
});

it('同一存档分支试算只补当前门槛，不提前触发事件，能带入试玩或回改',async()=>{
  const change={cost:'',reward:'',event:'',text:'登船。'};
  const quest={name:'渡河',step:'accept' as const,requires:'见过船夫',excludes:''};
  const branches=[
    {label:'过河',outcome:'你招手。',consequence:{...change,quest,event:'靠岸'}},
    {label:'等候',outcome:'风起。',consequence:{...change,quest:{...quest,requires:''}}},
  ];
  const draft=compileExcerpt('渡口','船夫','下一班呢？',branches)!;
  const initial={'quest.渡河':0};
  const view=mount(QuestComparison,{props:{draft,branches,initial,quests:openingProfiles(draft,branches).quests}});
  const press=(name:string)=>view.findAll('button').find(b=>b.text()===name)!.trigger('click');
  const ok={status:'end',text:'登船。',counters:{'quest.渡河':1},key:''};
  vi.mocked(fetchWithAuth).mockResolvedValueOnce(Response.json([
    {status:'missing',text:'你招手。',key:'quest.见过船夫',counters:initial},ok,
  ])).mockResolvedValueOnce(Response.json([
    {status:'event',text:'你招手。',key:'靠岸',counters:initial},ok,
  ]));
  await press('questTrial.check');
  await flushPromises();
  expect(view.text()).toContain('quest.blocked');
  await press('questTrial.retry');
  await flushPromises();
  const edited={...initial,'quest.见过船夫':2};
  expect(JSON.parse(String(vi.mocked(fetchWithAuth).mock.calls.at(-1)?.[1]?.body)).paths).toEqual(
    branches.map(branch=>({initial:edited,choices:[branch.label],events:[]})));
  expect(view.text()).toContain('quest.waiting');
  expect(view.text()).toContain('quest.active');
  await press('differentStart.try');
  expect(view.emitted('play')).toEqual([[edited]]);
  expect(initial).toEqual({'quest.渡河':0});
  await press('questTrial.resume');
  expect(view.emitted('play')?.[1]).toEqual([edited,0]);
  await view.findAll('article')[1].findAll('button').find(btn=>btn.text()==='inventoryTrial.revise')!.trigger('click');
  expect(view.emitted('revise')).toEqual([[1]]);
  await view.get('select').setValue('');
  expect(view.find('article').exists()).toBe(false);
  await press('questTrial.reset');
  expect(view.get('select').element.value).toBe('0');
  view.unmount();
});

it('按选项对照空手与接续开局，不替玩家提前触发剧情，也不重复跑同一份背包', async () => {
  const draft=compileExcerpt('渡口','船夫','你去哪里？',[
    {label:'过河',outcome:'上船。',consequence:{cost:'船票',owned:true,reward:'',event:'靠岸',text:'到了。'}},
    {label:'留下',outcome:'你坐在岸边。'},
  ])!;
  const paths=[
    {initial:{船票:1},choices:['过河'],events:[]},
    {initial:{},choices:['过河'],events:[]},
    {initial:{船票:1},choices:['留下'],events:[]},
    {initial:{},choices:['留下'],events:[]},
  ];
  const options=[{label:'示例',initial:{船票:1}},{label:'空手',initial:{}},{label:'上次',initial:{船票:1}}] as const;
  const request=()=>compareOpenings(draft,[...options],new AbortController().signal);
  vi.mocked(fetchWithAuth).mockResolvedValueOnce(Response.json([
    {status:'event',key:'靠岸'}, {status:'missing',key:'船票'}, {status:'end'}, {status:'end'}
  ]));
  const rows=await request();
  expect(JSON.parse(String(vi.mocked(fetchWithAuth).mock.calls.at(-1)?.[1]?.body))).toEqual({source:draft.arc,paths});
  expect(rows.map(row=>row.outcomes.map(result=>result.status))).toEqual([
    ['event','missing','event'],['end','end','end']
  ]);
  vi.mocked(fetchWithAuth).mockResolvedValueOnce(Response.json([{status:'end'}]));
  await expect(request()).rejects.toThrow('invalid_opening_results');
});

it('连演从选中路线实跑到门铃前，保留此前的选择与到场信号',async()=>{
  const route={id:'door',choices:['核对收据','按铃'],events:['到家'],initial:[{key:'收据',value:1}]};
  const snapshot={package:{
    lines:[{scene:'失物处',text:'先核对。',actions:[],choices:[]},{scene:'门口',text:'开门。',choices:[],actions:[]}],
    source_map:{locations:[{line:1},{line:2}]},
  },visits:[{at:0,choices:0,events:0}],status:'event',pending:1,key:'门铃',counters:{旧地址:1}};
  vi.mocked(fetchWithAuth).mockResolvedValueOnce(Response.json(snapshot));
  const view=mount(GameTrialDesk,{props:{
    draft:{source:'两幕',intent:'',routes:[route]},focusRoute:route,linked:true,
    opening:{initial:{收据:1},quests:[],titles:{门口:'第二幕'}},
  }});
  await flushPromises();
  expect(JSON.parse(String(vi.mocked(fetchWithAuth).mock.calls.at(-1)![1]?.body))).toEqual({
    source:'两幕',choices:route.choices,events:['到家'],initial:{收据:1},
  });
  expect(view.get('.paper').text()).toContain('第二幕');
  expect(view.get('.moment').text()).toContain('consequence.simulate');
  expect(view.text()).not.toContain('trialMark.pairSave');
  vi.mocked(fetchWithAuth).mockResolvedValueOnce(Response.json({...snapshot,status:'end',key:'',pending:null,
    counters:{旧地址:0,新地址:1}, visits:[...snapshot.visits,{at:1,choices:2,events:2}]}));
  await view.get('.moment button').trigger('click');
  await flushPromises();
  expect(view.text()).not.toContain('trialMark.pairSave');
  expect(view.text()).not.toContain('signalReview.wait');
  await view.findAll('nav button').find(button=>button.text()==='gameTrial.next')!.trigger('click');
  expect(view.text()).toContain('trialMark.pairSave');
  vi.mocked(fetchWithAuth).mockResolvedValueOnce(Response.json(snapshot));
  const pair = view.get('.signal-review');
  expect(pair.text()).toContain('先核对。');
  expect(pair.text()).toContain('开门。');
  expect(pair.text()).toContain('旧地址1 → 0');
  expect(pair.text()).toContain('新地址sandbox.unset → 1');
  await pair.get('button').trigger('click');
  await flushPromises();
  expect(JSON.parse(String(vi.mocked(fetchWithAuth).mock.calls.at(-1)![1]?.body))).toEqual({
    source:'两幕',choices:route.choices,events:['到家'],initial:{收据:1},
  });
  expect(view.get('.moment').text()).toContain('consequence.simulate');
  expect(view.text()).not.toContain('trialMark.pairSave');
  view.unmount();
});

it('走回同一场时保留两次访问，排除未选路线、门后正文和当前句之后的预演',()=>{
  const trial={
    visits:[{at:0,choices:0,events:0},{at:1,choices:1,events:0},{at:0,choices:1,events:0,mark:'secret'}],
    status:'blocked',pending:2,counters:{key:0},
    package:{lines:[
      {speaker:'青',text:'走吗？',scene:'入口',choices:[{label:'再等等'},{label:'开门'},{label:'支线'}]},
      {speaker:'',text:'雨还在下。',choices:[]},
      {speaker:'门后的人',text:'凶手是我。',choices:[]},
    ]},
  } as unknown as GameTrial;
  const path={initial:{key:0},events:[],choices:[0,'开门']};
  const full=playedPassage(trial,path,0,3)!;
  expect(full.copy).toEqual({speaker:'',branches:[],pause:5,lines:['青 · 走吗？','→ 再等等','雨还在下。','青 · 走吗？','→ 开门']});
  expect(full.offsets).toEqual([0,0,1,2,2]);
  expect(playedPassage(trial,path,1,2)?.copy.lines).toEqual(['雨还在下。','青 · 走吗？']);
  expect(playedPassage(trial,path,0,0)?.copy.lines).toEqual(['青 · 走吗？']);
  expect(playedPassage(trial,path,3,3)).toBeNull();
  expect(playedPassage(trial,{...path,choices:[0,'秘密']},0,3)).toBeNull();
});

it('书签只保存经过的选择编号与事件，先验稿、再复算门槛，错误不替换正在玩的路线',async()=>{
  const trial={
    receipt:{revision:'trial'},status:'event',key:'到港',pending:2,
    visits:[{at:0,choices:0,events:0,counters:{票:1}},{at:1,choices:1,events:1,counters:{票:0}}],
    package:{lines:[
      {scene:'站台',speaker:'',text:'要上船吗？',choices:[{label:'上船'}],actions:[]},
      {scene:'海上',speaker:'',text:'看海。',choices:[{label:'返航'}],actions:[]},
      {scene:'到港',text:'靠岸。',choices:[],actions:[]},
    ],source_map:{locations:[{line:1},{line:2},{line:3}]}},counters:{票:0},
  } as unknown as GameTrial;
  const path={initial:{票:1},choices:['上船','返航'],events:['开船']};
  const mark=await createBookmark('我的剧本',trial,path,1);
  expect(mark.path).toEqual({initial:{票:1},choices:[0],events:['开船']});
  expect(JSON.stringify(mark)).not.toMatch(/返航|上船|看海|我的剧本/);
  const gate=await createBookmark('我的剧本',trial,path,2);
  expect(await matchesBookmark(trial,gate)).toBe(true);
  expect(await matchesBookmark({...trial,key:'其他事件'},gate)).toBe(false);
  const file=(data:unknown)=>Object.assign(new File([],'book.json'),{text:async()=>JSON.stringify(data)});
  const other=file({...mark,path:{...mark.path,source:'其他剧本',edit:{at:1}}});
  expect(await readBookmark('我的剧本',other)).toEqual(mark);
  await expect(readBookmark('旧稿',other)).rejects.toThrow('bookmark_source');
  const replay={...trial,status:'choice',visits:trial.visits.slice(0,2)};
  vi.mocked(fetchWithAuth).mockReset().mockResolvedValueOnce(Response.json(replay))
    .mockResolvedValueOnce(Response.json({...trial,counters:{票:2}}));
  const view=mount(GameTrialDesk,{props:{draft:reviewDraft('我的剧本')},global:{stubs:{GameHandoff:true}}});
  const input=view.get('.bookmarks input');
  const load=async(f:File)=>{
    Object.defineProperty(input.element,'files',{value:[f],configurable:true});
    await input.trigger('change');
    await vi.waitFor(()=>expect(view.get('.paper').attributes('aria-busy')).toBe('false'));
  };
  await load(other);
  expect(view.get('.paper').text()).toContain('看海。');
  expect(view.get('.trail').text()).toContain('上船');
  expect(view.get('.trail').text()).not.toContain('返航');
  await view.get('.trail .track button').trigger('click');
  expect(view.get('.paper').text()).toContain('要上船吗？');
  await view.findAll('button').find(button=>button.text()==='trialTrail.back')!.trigger('click');
  expect(view.get('.paper').text()).toContain('看海。');
  await load(file(gate));
  expect(view.text()).toContain('trialMark.invalid');
  expect(view.get('.paper').text()).toContain('看海。');
  expect(fetchWithAuth).toHaveBeenCalledTimes(2);
  view.unmount();
});

it('工作台与独立 CLI 共用同一枚停在点灯事件之前的书签',async()=>{
  const trial={status:'event',key:'点灯',pending:2,receipt:{revision:crossing.revision},counters:{},
    visits:[{at:1,choices:0,events:0,counters:{}},{at:0,choices:1,events:0}],
    package:{lines:[{choices:[]},{choices:[{label:'等灯亮'}]}]},
  } as unknown as GameTrial;
  const mark=await createBookmark(crossing.source,trial,{choices:['等灯亮'],initial:{},events:[]},2);
  expect(mark).toEqual(crossing.mark);
  const read = async (blob:Blob) => new Promise<string>((resolve,reject)=>{
    const reader = new FileReader();
    reader.onload=()=>resolve(String(reader.result));
    reader.onerror=reject;
    reader.readAsText(blob);
  });
  expect(JSON.parse(await read(bookmarkFile(mark)))).toEqual(mark);
  const raw=await read(bookmarkFile(mark,crossing.source));
  expect(JSON.parse(raw)).toEqual({format:'sparkarc.trial.case.v1',source:crossing.source,mark});
  const arrived={...trial,status:'end' as const,key:'',pending:null,
    visits:[...trial.visits,{at:2,choices:1,events:1}]};
  const after=await createBookmark(crossing.source,arrived,{choices:['等灯亮'],initial:{},events:['点灯']},3);
  expect(after).toEqual(crossing.after);
  const pair=await read(bookmarkFile(mark,crossing.source,after));
  expect(JSON.parse(pair)).toEqual({format:'sparkarc.trial.pair.v1',source:crossing.source,mark,after});
  expect(await readBookmark(crossing.source,Object.assign(new File([],'both.json'),{text:async()=>pair}))).toEqual(mark);
  const file=Object.assign(new File([],'replay.trial.json'),{text:async()=>raw});
  expect(await readBookmark(crossing.source,file)).toEqual(mark);
  await expect(readBookmark('另一版',file)).rejects.toThrow('bookmark_source');
  expect(()=>bookmarkFile(mark,'海'.repeat(100000))).toThrow('bookmark_size');
});
