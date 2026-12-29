import {mount} from '@vue/test-utils';
import {expect,it,vi} from 'vitest';
import {compileExcerpt,excerptFrames,excerptRows,type ExcerptShot} from '@/services/excerptScene';
import ExcerptStoryboard from '../ExcerptStoryboard.vue';
import ImageTrial from '../ImageTrial.vue';
import FrameCrop from '../FrameCrop.vue';
import ExcerptImageBoard from '../ExcerptImageBoard.vue';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));

it('分镜按实际可见画面合并，被插图遮住的立绘不切镜，缺图和待复核可单独定位',async()=>{
  const text='岸边\n\n信封\n秘密\n离港\n风停了';
  const shots=[
    {line:0,caption:'岸边',bg:'day'},
    {line:2,caption:'信封',illustration:'letter'},
    {line:3,caption:'秘密',sprite:'person'},
    {line:4,caption:'出港',illustration:'clear'},
    {line:5,caption:'风停了',bg:'lost'},
  ];
  const assets={day:{id:'day',type:'background',url:'/day.png'},
    letter:{id:'letter',type:'scene_illustration',url:'/letter.png'},
    person:{id:'person',type:'character_sprite',position:'left',url:'/person.png'}};
  const lines=compileExcerpt('来信','青',text,[],undefined,shots)!.scenes[0].dia;
  const view=mount(ExcerptStoryboard,{props:{lines,rows:excerptRows(text),shots,current:0,active:true,
    payload:{manifest:{assets}}}});
  try {
    expect(view.find('img').exists()).toBe(false);
    const drawer=view.get('details');
    (drawer.element as HTMLDetailsElement).open=true;
    await drawer.trigger('toggle');
    expect(view.findAll('.strip button')).toHaveLength(4);
    expect(view.find('img[src="/person.png"]').exists()).toBe(false);
    await view.get('.next').trigger('click');
    await view.setProps({current:3});
    await view.get('.next').trigger('click');
    expect(view.emitted('seek')).toEqual([[3],[4]]);
    await view.get('img[src="/letter.png"]').trigger('error');
    expect(view.find('img[src="/person.png"]').exists()).toBe(true);
  } finally {view.unmount();}
});

it('本机候选沿用同一条路线和台词，切换图片不改已有清单',async()=>{
  const rows=excerptRows('来信');
  const shots=[{line:0,caption:'来信',bg:'day'}];
  const assets={day:{id:'day',type:'background',url:'/day.png'}};
  const preview=vi.fn((track:ExcerptShot[])=>compileExcerpt('夜','青','来信',
    [{label:'读信',outcome:'信里有雪。'}],undefined,track)?.scenes);
  const rehearsal={current:preview(shots),preview,payload:{manifest:{assets}},
    captions:{main:[],branches:[[{translation:'Snow in the letter.',duration_ms:null}]]}};
  const view=mount(ImageTrial,{props:{rows,current:0,rehearsal,locks:[],original:excerptFrames(rows,shots),
    proposed:[{...shots[0],bg:'local'}],track:'bg',local:{id:'local',url:'blob:first'}}});
  expect(preview).toHaveBeenCalledTimes(1);
  view.element.setAttribute('open','');
  await view.trigger('toggle');
  expect(view.get('img').attributes('src')).toBe('blob:first');
  await view.findAll('button').find(b=>b.text()==='读信')!.trigger('click');
  const changeFormat = (mode:string) => view.findAll('button').find(b=>b.text()==='imageTrial.'+mode)!.trigger('click');
  await changeFormat('portrait');
  expect(view.text()).toContain('Snow in the letter.');
  await view.get('select').setValue('150');
  await view.get('input[type=checkbox]').setValue(false);
  expect(view.text()).not.toContain('Snow in the letter.');
  expect(view.text()).toContain('信里有雪。');
  await view.setProps({local:{id:'local',url:'blob:second',focus:{x:0.2,y:0.6}}});
  expect(view.text()).toContain('信里有雪。');
  expect(view.get('img').attributes('src')).toBe('blob:second');
  expect(preview).toHaveBeenCalledTimes(2);
  await view.findAll('button').find(b=>b.text()==='frameBoard.before')!.trigger('click');
  await changeFormat('wide');
  expect((view.get('select').element as HTMLSelectElement).value).toBe('150');
  await view.get('input[type=checkbox]').setValue(true);
  expect(view.text()).toContain('Snow in the letter.');
  expect(view.text()).toContain('信里有雪。');
  expect(view.get('img').attributes('src')).toBe('/day.png');
  await changeFormat('read');
  expect(view.text()).toContain('信里有雪。');
  expect(Object.keys(assets)).toEqual(['day']);
  view.unmount();
});

it('按需叠加当前未保存台词与候选背景，切换分支不改稿，受保护时仍能预演',async()=>{
  const text='来信。\n\n未保存的台词。';
  const rows=excerptRows(text);
  const shots=[{line:0,caption:'来信。',bg:'day'}];
  const assets=['night','day'].map(id=>({id,type:'background',url:'/'+id+'.png'}));
  function preview(track:ExcerptShot[]) {
    return compileExcerpt('夜','青',text,[{label:'读信',outcome:'信里有雪。'}],undefined,track)?.scenes;
  }
  const rehearsal={current:preview(shots),preview:vi.fn(preview),payload:{manifest:{assets:{day:assets[1],night:assets[0]}}}};
  const view=mount(ExcerptImageBoard,{props:{rows,shots,locks:[2],current:1,busy:false,fork:true,assets,rehearsal}});
  const click=(key:string)=>view.findAll('button').find(button=>button.text().includes(key))!.trigger('click');
  await click('frameBoard.title');
  expect(rehearsal.preview).not.toHaveBeenCalled();
  const trial=view.get('details.trial');
  trial.element.setAttribute('open','');
  await trial.trigger('toggle');
  expect(trial.text()).toContain('未保存的台词。');
  expect(trial.text()).toContain('imageTrial.stop');
  expect(trial.get('img').attributes('src')).toBe('/night.png');
  await click('读信');
  expect(trial.text()).toContain('信里有雪。');
  expect(trial.text()).toContain('imageTrial.inherit');
  await trial.findAll('button').find(b=>b.text()==='frameBoard.before')!.trigger('click');
  expect(trial.get('img').attributes('src')).toBe('/day.png');
  expect(trial.text()).toContain('信里有雪。');
  expect(view.emitted('change')).toBeUndefined();
  expect(view.emitted('seek')).toBeUndefined();
  expect(shots).toEqual([{line:0,caption:'来信。',bg:'day'}]);
  view.unmount();
});

it('只更新本句之后未锁定的画面，整批回退沿用原挂点',async()=>{
  const rows=excerptRows('台阶\n桥面\n回忆\n摸黑');
  const shots=[{line:0,caption:'台阶',bg:'day'}];
  const view=mount(ExcerptImageBoard,{props:{rows,shots,locks:[2],current:1,busy:false,fork:false,
    assets:['night','day'].map(id=>({id,type:'background',url:'/'+id+'.png'}))}});
  const click=(key:string)=>view.findAll('button').find(button=>button.text().includes(key))!.trigger('click');
  await click('frameBoard.title');
  await click('shotSeries.here');
  await click('shotSeries.apply');
  const batch=view.emitted('change')![0][0] as ExcerptShot[];
  expect(excerptFrames(rows,batch).map(frame=>frame.bg)).toEqual(['day','night','day','night']);
  await view.setProps({shots:batch});
  await click('frameBoard.undo');
  expect(view.emitted('change')![1][0]).toEqual(shots);
  view.unmount();
});

it('固定构图点后原本被竖屏裁掉的线索重新出现，居中时可清除标记',async()=>{
  const view=mount(FrameCrop,{props:{src:'/港.png',name:'邮筒',editable:true}});
  try {
    const panel=view.get('details');
    panel.element.open=true;
    await panel.trigger('toggle');
    const image=view.get('img');
    Object.defineProperties(image.element,{naturalWidth:{value:2496},naturalHeight:{value:1664}});
    await image.trigger('load');
    for(let i=0;i<17;i++)await view.get('button').trigger('keydown',{key:'ArrowRight'});
    expect(view.get('figure b').text()).toBe('frameBoard.outside');
    await view.get('details .pin').trigger('click');
    const focus=view.emitted('focusChange')![0][0] as {x:number;y:number};
    expect(focus.x).toBeCloseTo(.84);
    await view.setProps({focus});
    expect(view.get('figure b').text()).toBe('frameBoard.inside');
    await view.get('.pinned button').trigger('click');
    expect(view.emitted('focusChange')![1][0]).toBeUndefined();
  } finally {view.unmount();}
});

it('按原图坐标判断三种居中裁切，收起后不显示旧的警告',async()=>{
  const view=mount(FrameCrop,{props:{src:'/海.png',name:'海',compact:true}});
  try {
    const panel=view.get('details');
    panel.element.open=true;
    await panel.trigger('toggle');
    const image=view.get('img');
    Object.defineProperties(image.element,{naturalWidth:{value:1600},naturalHeight:{value:900}});
    await image.trigger('load');
    const statuses=()=>view.findAll('figure b').map(row=>row.text());
    expect(statuses()).toEqual(Array(3).fill('frameBoard.inside'));
    const pin=view.get('button');
    for(let i=0;i<7;i++)await pin.trigger('keydown',{key:'ArrowLeft'});
    expect(statuses()).toEqual(['frameBoard.edge','frameBoard.inside','frameBoard.inside']);
    await pin.trigger('keydown',{key:'ArrowLeft'});
    expect(statuses()[0]).toBe('frameBoard.outside');
    panel.element.open=false;
    await panel.trigger('toggle');
    expect(statuses()).toEqual([]);
  } finally {view.unmount();}
});
