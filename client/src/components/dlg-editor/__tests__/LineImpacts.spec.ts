import {mount} from '@vue/test-utils';
import {expect,it,vi} from 'vitest';
import {nextTick} from 'vue';
import type {SavedExcerpt} from '@/services/excerptDrafts';
import LineImpacts from '../LineImpacts.vue';
import {pacePlan} from '@/services/rehearsalPace';
import ExcerptStage from '../ExcerptStage.vue';
import {compileExcerpt} from '@/services/excerptScene';
import RecordingDesk from '../RecordingDesk.vue';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key,locale:{value:'zh-CN'}})}));

it('画面切换与对白停顿可叠加，保护已录时长和待核对译文',()=>{
  const rows=['天黑了。','谁？','别走……','等等？'].map((source,line)=>({
    source,line,speaker:'青',key:'cue'+line,take:undefined,stale:line===3,
  }));
  const shots=[{line:0,caption:'天黑了。',bg:'night'},{line:1,caption:'谁？',bg:'day'}];
  const changes={cue2:{actor:'青',translation:'',pronunciation:'',duration_ms:8140}};
  const plan=pacePlan(rows,changes,shots,'main');
  expect(plan.points).toMatchObject([{index:1,reasons:['cut','question'] }]);
  expect(plan.fixed).toBe(2);
  expect(pacePlan(rows,changes,shots,'choice').points.map(p=>p.reasons)).toEqual([['arrival'],['question']]);
});

it('预演在指定句结束，最后一句也完整停留，不替作者进入下段',async()=>{
  vi.useFakeTimers();
  const draft=compileExcerpt('车站','青','一。\n二。\n三。',[])!;
  const stage=mount(ExcerptStage,{props:{scenes:draft.scenes,
    captions:{main:[300,500,900].map(duration_ms=>({duration_ms,translation:''})),branches:[]}}});
  try {
    stage.vm.rehearse(0,1,null);
    await nextTick();
    await vi.advanceTimersByTimeAsync(300);
    expect(stage.text()).toContain('二。');
    await vi.advanceTimersByTimeAsync(499);
    expect(stage.emitted('rehearsed')).toBeUndefined();
    await vi.advanceTimersByTimeAsync(1);
    expect(stage.emitted('rehearsed')).toHaveLength(1);
    expect(stage.text()).not.toContain('三。');
  } finally { stage.unmount(); vi.useRealTimers(); }
});

it('试播不产生改稿，采纳后经录制单独立保存',async()=>{
  const item={id:'demo',version:1,text:'风。\n你听见了吗？',speaker:'青',branches:[],fork:false,
    cues:[0,1].map(line=>({line,key:'id'+line,takes:{}}))} as unknown as SavedExcerpt;
  const desk=mount(RecordingDesk,{props:{item,current:0,project:'demo',busy:false,visible:true,blocked:false},
    global:{stubs:{LocalRecording:true,VoiceLookup:true}}});
  try {
    const drawer=desk.get('details');
    (drawer.element as HTMLDetailsElement).open=true;
    await drawer.trigger('toggle');
    const click=(key:string)=>desk.findAll('button').find(b=>b.text()===key)!.trigger('click');
    await click('paceStudy.after');
    expect(desk.emitted('rehearse')).toEqual([[0,1,null]]);
    expect(desk.vm.dirty).toBe(false);
    const ms=desk.vm.captions?.main[1]?.duration_ms;
    expect(ms).toBeGreaterThan(1800);
    await click('paceStudy.before');
    expect(desk.vm.captions?.main[1]).toBeUndefined();
    await click('paceStudy.apply');
    expect(desk.emitted('save')).toBeUndefined();
    await click('recording.save');
    expect(desk.emitted('save')?.[0][0]).toMatchObject({edits:[{key:'id1',duration_ms:ms}]});
  } finally {desk.unmount();}
});

it('从第 3 行的批注进入第 2 句录制，定位旧译文且不自动确认',async()=>{
  const item={id:'test',version:2,text:'风。\n\n雪。',speaker:'青',branches:[],fork:false,
    cues:[{line:2,key:'snow',takes:{ja:{speaker:'青',source:'雨。',actor:'',translation:'雨です。',pronunciation:'',duration_ms:null}}}],
  } as unknown as SavedExcerpt;
  const list=mount(LineImpacts,{props:{item,text:item.text,saved:true,targets:[2]}});
  await list.get('button').trigger('click');
  const [index,language]=list.emitted('visit')![0] as [number,string];
  expect([index,language]).toEqual([1,'ja']);
  const desk=mount(RecordingDesk,{props:{item,current:index,project:'sample',busy:false,visible:true,blocked:false},
    global:{stubs:{LocalRecording:true,VoiceLookup:true}}});
  desk.vm.inspectLanguage(language);
  await nextTick();
  expect(desk.text()).toContain('雨。');
  expect(desk.text()).toContain('雪。');
  expect(desk.emitted('save')).toBeUndefined();
  desk.unmount();
  list.unmount();
});

it('跨语言核对只列已启用的旧录制依据，进入后续时定位分支内的实际播放序号',async()=>{
  const take={speaker:'',source:'旧约定',actor:'甲',translation:'待改',pronunciation:'',duration_ms:3000};
  const item={id:'trial',version:2,text:'等车',speaker:'青',fork:true,
    branches:[{label:'上车',outcome:'坐下\n\n关门',consequence:{text:'拂晓\n\n出发'}},{label:'走路',outcome:'撑伞'}],
    cues:[{key:'choice',line:0,track:'choice:上车',takes:{en:{...take,source:'坐下'}}},
      {key:'first',line:0,track:'after:上车',takes:{}},
      {key:'late',line:2,track:'after:上车',takes:{ja:take,ko:{...take,actor:'乙'}}},
      {key:'orphan',line:null,takes:{fr:take}},{key:'other',line:2,track:'choice:旧路',takes:{fr:take}}],
  } as unknown as SavedExcerpt;
  const desk=mount(RecordingDesk,{props:{item,current:0,project:'sample',busy:false,visible:true,blocked:false},
    global:{stubs:{LocalRecording:true,VoiceLookup:true}}});
  try {
    for (const selector of ['.recording','.review-list']) {
      const drawer=desk.get(selector);
      (drawer.element as HTMLDetailsElement).open=true;
      await drawer.trigger('toggle');
    }
    const list=desk.get('.review-list');
    expect(list.findAll('button')).toHaveLength(2);
    await list.get('select').setValue('ko');
    expect(list.get('button').text()).toContain('乙');
    await list.get('button').trigger('click');
    expect(desk.emitted('seek')).toEqual([[3,0]]);
    expect(desk.get('textarea').element.value).toBe('待改');
    await desk.get('textarea').setValue('出发了');
    expect(list.get('button').attributes('disabled')).toBeDefined();
    expect(desk.emitted('save')).toBeUndefined();
  } finally {desk.unmount();}
});

it('连播字幕只追踪选中的路线，能跳过共用开场去补后续时长',async()=>{
  const item={id:'trial',version:1,text:'等车',speaker:'青',fork:true,
    branches:[{label:'上车',outcome:'坐下',consequence:{text:'出发'}},{label:'走路',outcome:'撑伞'}],
    cues:[undefined,'choice:上车','after:上车'].map((track,i)=>({
      key:String(i),track,line:0,takes:{en:{source:['等车','坐下','出发'][i],speaker:i?'':'青',
        translation:'Line',duration_ms:i===2?null:2000}},
    }))} as unknown as SavedExcerpt;
  const desk=mount(RecordingDesk,{props:{item,current:0,project:'sample',busy:false,visible:true,blocked:false},
    global:{stubs:{LocalRecording:true,VoiceLookup:true}}});
  try {
    desk.vm.inspectLanguage('en');
    await desk.get('details').trigger('toggle');
    const options=desk.findAll('details').find(d=>d.text().includes('captionDesk.title')&&d.element!==desk.element)!;
    options.element.open=true;
    await options.trigger('toggle');
    await options.get('select').setValue('上车');
    expect(options.text()).toContain('captionDesk.missingTime');
    await options.get('button').trigger('click');
    expect(desk.emitted('seek')).toEqual([[1,0]]);
    expect(desk.emitted('save')).toBeUndefined();
  } finally {desk.unmount();}
});

it('保存只包含改动和明确核对过的句子，未核对的编辑可追溯',async()=>{
  const item={id:'test',version:1,text:'风。\n雪。',speaker:'青',branches:[],fork:false,
    cues:['风。','雨。'].map((source,line)=>({line,key:'cue'+line,takes:{
      en:{source,speaker:'青',actor:'',translation:'',pronunciation:'',duration_ms:null},
    }})),
  } as unknown as SavedExcerpt;
  const desk=mount(RecordingDesk,{props:{item,current:0,project:'sample',busy:false,visible:true,blocked:false},
    global:{stubs:{LocalRecording:true,VoiceLookup:true}}});
  try {
    desk.vm.inspectLanguage('en');
    await nextTick();
    const button=(key:string)=>desk.findAll('button').find(b=>b.text()===key)!;
    await desk.get('textarea').setValue('Wind');
    await desk.setProps({current:1});
    await button('recording.save').trigger('click');
    expect(desk.emitted('save')![0][0]).toMatchObject({edits:[{key:'cue0',translation:'Wind'}]});
    await desk.get('textarea').setValue('Snow');
    await desk.setProps({current:0});
    expect(button('recording.save').element.disabled).toBe(true);
    await button('recording.pending').trigger('click');
    expect(desk.emitted('seek')).toEqual([[1,null]]);
    await desk.setProps({current:1});
    await desk.get('input[type=checkbox]').setValue(true);
    await desk.setProps({current:0});
    await button('recording.save').trigger('click');
    expect(desk.emitted('save')![1][0]).toMatchObject({edits:[{key:'cue0'},{key:'cue1',translation:'Snow'}]});
  } finally {desk.unmount();}
});

it('跨轨道找回旧录制时先定位再确认，已有语言不能覆盖，空行不计入播放步数',async()=>{
  const take={source:'等等。',speaker:'青',translation:'Wait.',actor:'甲',pronunciation:'',duration_ms:2800};
  const item={id:'trial',version:1,text:'等等。',speaker:'青',fork:true,
    branches:[{label:'上车',outcome:'出门\n到站',consequence:{text:'天黑。\n\n等等。\n别走。'}}],
    cues:[{key:'occupied',line:0,takes:{en:take}},{key:'old',line:null,takes:{en:take,ja:{...take,speaker:''}}}],
  } as unknown as SavedExcerpt;
  const desk=mount(RecordingDesk,{props:{item,current:0,project:'sample',busy:false,visible:true,blocked:false},
    global:{stubs:{LocalRecording:true,VoiceLookup:true}}});
  for (const selector of ['.recording','.detached']) {
    const drawer=desk.get(selector);
    (drawer.element as HTMLDetailsElement).open=true;
    await drawer.trigger('toggle');
  }
  const panel=desk.get('.detached');
  const matches=panel.findAll('[aria-pressed]');
  expect(matches).toHaveLength(2);
  const bind=()=>panel.findAll('button').find(btn=>btn.text().includes('recording.bind'))!;
  expect(bind().attributes('disabled')).toBeDefined();
  expect(matches[1].text()).toContain('天黑。');
  expect(matches[1].text()).toContain('别走。');
  await matches[1].trigger('click');
  expect(desk.emitted('seek')).toEqual([[3,0]]);
  expect(desk.emitted('save')).toBeUndefined();
  await bind().trigger('click');
  expect(desk.emitted('save')![0][0]).toMatchObject({track:'after:上车',rebind:'old',target:2,edits:[]});
  desk.unmount();
});

it('试演在保存前并排核对原句和新句，可定位空行后的舞台，不触发录音编辑',async()=>{
  const item:SavedExcerpt={id:'draft',version:2,speaker:'青',text:'入夜\n\n等船。',fork:false,branches:[],
    hit:{path:'a',revision:'1',offset:0,line:1,column:1,display_path:'夜',matched:'入夜',before:'',after:''},
    shots:[{line:0,bg:'pier',illustration:'rain',caption:'入夜'},{line:2,sprite:'blue',caption:'等船。'}]};
  const list=mount(LineImpacts,{props:{item,text:'入夜\n\n不等了。',targets:[2],trial:true}});
  expect(list.text()).toContain('lineImpact.planned');
  expect(list.text()).toContain('等船。');
  expect(list.text()).toContain('不等了。');
  expect(list.text()).toContain('lineImpact.direct');
  expect(list.text()).toContain('lineImpact.inherit');
  expect(list.text()).toContain('lineImpact.covered');
  await list.get('button').trigger('click');
  expect(list.emitted('seek')).toEqual([[1]]);
  expect(list.emitted('visit')).toBeUndefined();
  list.unmount();
});
