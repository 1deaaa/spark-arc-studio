import {mount} from '@vue/test-utils';
import {it,expect,vi} from 'vitest';
import {compareReadingRoutes} from '@/services/readingRoutes';
import {checkedCopy,serializeBatch} from '@/services/readingBatch';
import {letterVersion,replyFormat} from '@/services/readingLetter';
import {downloadBlob} from '@/utils/downloadBlob';
import {reviewDraft} from '@/services/gameTrial';
import {letterEdition} from '@/services/readingLetter';
import ReadingLetter from '../ReadingLetter.vue';

vi.mock('@/utils/downloadBlob',()=>({downloadBlob:vi.fn()}));
vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key,locale:{value:'zh-CN'}})}));

function route(first:string,second:string,lines=['到站。','夜深了。','雨停。']) {
  return {label:first+' → '+second,turns:[{label:first,at:0},{label:second,at:1}],lines,changes:[]};
}
const copy=(...branches:ReturnType<typeof route>[])=>({speaker:'',pause:1,lines:['来信。'],branches});

it('分岔前选项改动影响同前缀路线，改名不把旧稿批注挂到新路线',()=>{
  const old=copy(route('进','按铃'),route('进','离开'),route('等','离开'));
  const now=copy(route('进','敲门'),route('进','离开'),route('等','离开'));
  expect(compareReadingRoutes(old,now)).toMatchObject({added:[0],removed:[0],unchanged:1,
    changed:[{index:1,kind:'choices',turn:1,old:['按铃','离开'],now:['敲门','离开']}]});
  expect(compareReadingRoutes(old,copy())?.removed).toEqual([0,1,2]);
  expect(compareReadingRoutes(copy(route('进 → 出','等')),copy(route('进','出 → 等'))))
    .toMatchObject({added:[0],removed:[0],unchanged:0});
});

it('同一条路线换序也提示，删掉末句只定位到还存在的上一句',()=>{
  const a=route('进','开门'), b=route('等','开门');
  expect(compareReadingRoutes(copy(a,b),copy(b,a))?.changed.map(r=>r.turn)).toEqual([0,0]);
  expect(compareReadingRoutes(copy(a),copy({...a,lines:a.lines.slice(0,2)}))?.changed)
    .toMatchObject([{kind:'text',line:1,old:['雨停。'],now:[]}]);
});

it('只发第二条时，读入留存稿后回到原作对应的位置，旧回信仍归旧版',async()=>{
  const before=checkedCopy(copy(route('等','回家')));
  const version=await letterVersion(before);
  const raw=serializeBatch({title:'旧信',question:'',version,copy:before,replies:[
    {id:'d'.repeat(32),version,format:replyFormat,question:'',branch:0,line:null,before:'',after:'给旧版的意见'},
  ]});
  const current=copy(route('进','开门'),route('等','回家',['到站。','夜深了。','雪停。']));
  const view=mount(ReadingLetter,{props:{active:true,passage:current}});
  try {
    await view.get('select').setValue('only:等 → 回家');
    const press=(label:string)=>view.findAll('button').find(b=>b.text()===label)!.trigger('click');
    await press('postDesk.compare');
    const file=view.get('input[type=file]');
    Object.defineProperty(file.element,'files',{value:[{size:raw.length,text:async()=>raw}]});
    await file.trigger('change');
    await vi.waitFor(()=>expect(view.text()).toContain('给旧版的意见'));
    expect(view.text()).not.toContain('batch.merge');
    const viewer=view.get<HTMLDialogElement>('dialog[aria-label="letter.preview"]');
    viewer.element.showModal=vi.fn();
    await press('letter.revisit');
    const page=viewer.get('iframe').element.srcdoc;
    expect(page).toContain('雨停。');
    expect(page).not.toContain('雪停。');
    expect(page).not.toContain('给旧版的意见');
    await viewer.trigger('close');
    await press('routeReview.play');
    expect(view.emitted('locate')).toEqual([[2,1]]);
  } finally {view.unmount();}
});

it('多幕单路回信保留原始事件与结算，默认不交出原话，勾选变化后重新确认',async()=>{
  const passage=checkedCopy(copy(route('进','开门'),route('等','回家')));
  const edition=letterEdition(passage,'only:等 → 回家')!;
  const version=await letterVersion(edition.copy);
  const routes=passage.branches.map((b,i)=>({id:'run-'+i,choices:b.turns!.map(t=>t.label),
    events:['车来了'],initial:[{key:'票',value:1}],counters:[{key:'票',value:0}],ending:'雨停。'}));
  const focus={route:'run-1',step:5,line:7,scene:'门口',choices:2,events:1};
  const positions=new Map([['run-1',[undefined,undefined,undefined,focus]]]);
  const view=mount(ReadingLetter,{props:{active:true,passage,routes,positions,arc:'演出原稿'}});
  const press=(name:string)=>view.findAll('button').find(b=>b.text()===name)!.trigger('click');
  try {
    await view.get('select').setValue('only:等 → 回家');
    await press('postDesk.answers');
    for(const digit of ['a','b']) {
      await press('letter.paste');
      await view.get('textarea[aria-label="letter.paste"]').setValue(JSON.stringify({
        format:replyFormat,id:digit.repeat(32),version,line:null,branch:0,question:'为何',before:'',after:'私人感想',margins:[{at:3,comment:'私下批注',suggestion:''}],
      }));
      await vi.waitFor(()=>expect(view.findAll('button').find(b=>b.text()==='letter.read')?.element.disabled).toBe(false));
      await press('letter.read');
    }
    const picks=view.findAll('label').filter(label=>label.text()==='three.pick');
    await picks[0].get('input').setValue(true);
    const panel=view.getComponent({name:'GameHandoff'});
    const point=view.findAll('label').find(label=>label.text().includes('routeReview.focus'))!.get('select');
    await point.setValue(point.findAll('option')[1].element.value);
    await panel.get('textarea').setValue('复测车票');
    await press('three.send');
    await vi.waitFor(()=>expect(downloadBlob).toHaveBeenCalledOnce());
    const [blob]=vi.mocked(downloadBlob).mock.lastCall!;
    const raw=await new Promise<string>((resolve,reject)=>{
      const reader=new FileReader();
      reader.onload=()=>resolve(String(reader.result));
      reader.onerror=reject;
      reader.readAsText(blob);
    });
    expect(raw).not.toContain('私人感想');
    expect(raw).not.toContain('私下批注');
    expect(reviewDraft(JSON.parse(raw))).toMatchObject({readerFocus:focus,retestOnly:true,routes:[routes[1]]});
    const opt=view.findAll('label').find(label=>label.text()==='routeReview.words')!.get('input');
    await opt.setValue(true);
    expect(panel.props('decision').evidence[0].reaction).toBe('私人感想');
    await picks[1].get('input').setValue(true);
    expect(panel.props('decision').evidence).toEqual([]);
  } finally {view.unmount();}
});


it('作者连续回看同一封信的不同批注，不将私人意见写入试读页面',async()=>{
  const passage=checkedCopy(copy(route('进','开门')));
  const version=await letterVersion(passage);
  const view=mount(ReadingLetter,{props:{active:true,passage}});
  const press=(name:string)=>view.findAll('button').find(b=>b.text()===name)!.trigger('click');
  try {
    await press('postDesk.answers');
    await press('letter.paste');
    await view.get('textarea[aria-label="letter.paste"]').setValue(JSON.stringify({
      format:replyFormat,id:'e'.repeat(32),version,line:null,branch:0,question:'为何',before:'',after:'',
      margins:[{at:0,comment:'第一条私信',suggestion:''},{at:2,comment:'第二条私信',suggestion:'午夜'}],
    }));
    await vi.waitFor(()=>expect(view.findAll('button').find(b=>b.text()==='letter.read')?.element.disabled).toBe(false));
    await press('letter.read');
    const viewer=view.get<HTMLDialogElement>('dialog[aria-label="letter.preview"]');
    viewer.element.showModal=vi.fn();
    await press('letter.revisit');
    const replay=()=>{
      const html=viewer.get('iframe').element.srcdoc;
      expect(html).not.toContain('私信');
      return JSON.parse(new DOMParser().parseFromString(html,'text/html').getElementById('data')!.textContent!).revisit;
    };
    expect(replay().focus).toBe(0);
    await viewer.findAll('nav button')[1].trigger('click');
    expect(replay()).toMatchObject({branch:0,focus:2});
    expect(viewer.text()).toContain('第二条私信');
  } finally {view.unmount();}
});
