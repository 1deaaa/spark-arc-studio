import {mount} from '@vue/test-utils';
import {expect,it,vi} from 'vitest';
import {nextTick} from 'vue';
import type {SavedExcerpt} from '@/services/excerptDrafts';
import LineImpacts from '../LineImpacts.vue';
import RecordingDesk from '../RecordingDesk.vue';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key,locale:{value:'zh-CN'}})}));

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
