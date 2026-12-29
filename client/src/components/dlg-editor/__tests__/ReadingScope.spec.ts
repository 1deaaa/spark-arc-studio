import {DOMWrapper,mount,flushPromises} from '@vue/test-utils';
import {it,expect,vi} from 'vitest';
import {compileExcerpt} from '@/services/excerptScene';
import {letterEdition,letterVersion,readerCopy,replyFormat} from '@/services/readingLetter';
import PlayedLetter from '../../chat/PlayedLetter.vue';
import type {GameTrial} from '@/services/gameTrial';
import ThreadReader from '../ThreadReader.vue';
import ReadingLetter from '../ReadingLetter.vue';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key,locale:{value:'zh-CN'}})}));

it('只寄第二条路，回信在读者稿里是第一项，回原稿与开发复测时仍走第二项',async()=>{
  const draft=compileExcerpt('开场','','雨停了吗？',[
    {label:'出门',outcome:'还没停。'},{label:'等雨',outcome:'等到天明。'},
  ])!;
  const view=mount(ReadingLetter,{props:{active:true,scenes:draft.scenes,routes:draft.routes,arc:draft.arc}});
  const press=(name:string)=>view.findAll('button').find(b=>b.text().startsWith(name))!.trigger('click');
  // 作者目前在全路线视图中，导入第二条路线的回信后再去查看。
  const copy=letterEdition(readerCopy(draft.scenes,1),'only:等雨')!.copy;
  const version=await letterVersion(copy);
  await flushPromises();
  await press('postDesk.answers');
  await press('letter.paste');
  await view.get('textarea[aria-label="letter.paste"]').setValue(JSON.stringify({
    format:replyFormat,id:'f'.repeat(32),question:'等多久？',version,line:null,branch:0,before:'',after:'惊讶',
  }));
  await vi.waitFor(()=>expect(view.findAll('button').find(b=>b.text()==='letter.read')?.element.disabled).toBe(false));
  await press('letter.read');
  expect(view.findComponent({name:'GameHandoff'}).exists()).toBe(false);
  await press('等雨');
  expect(view.emitted('branch')).toBeUndefined();
  await press('等雨');
  expect(view.emitted('branch')).toEqual([[1]]);
  await view.get('input[type=checkbox]').setValue(true);
  expect(view.getComponent({name:'GameHandoff'}).props('decision')).toMatchObject({routes:['2'],evidence:[{route:'2'}]});
  await view.get('select').setValue('opening');
  expect(view.findComponent({name:'GameHandoff'}).exists()).toBe(false);
  view.unmount();
});

it('选取中段发信，批注定位到同一场的第二次访问，回到原信仍可继续处理',async()=>{
  const trial={
    visits:[0,1,2,1].map(at=>({at,choices:0,events:0})),
    package:{lines:['序','还在等吗？','一夜过去。'].map(text=>({speaker:'',text,choices:[]}))},
  } as unknown as GameTrial;
  const view=mount(PlayedLetter,{props:{trial,index:3,path:{initial:{},choices:[],events:[]},disabled:false}});
  const dialog=document.body.querySelector('dialog')!;
  const letter=new DOMWrapper(dialog);
  dialog.showModal=()=>{dialog.open=true;};
  dialog.close=()=>{dialog.open=false;dialog.dispatchEvent(new Event('close'));};
  const press=(name:string)=>letter.findAll('button').find(b=>b.text().startsWith(name))!.trigger('click');
  await view.get('button').trigger('click');
  await letter.get('select').setValue('1');
  await vi.waitFor(()=>expect(view.findComponent(ReadingLetter).exists()).toBe(true));
  const version=await letterVersion({speaker:'',lines:['还在等吗？','一夜过去。','还在等吗？'],branches:[],pause:3});
  await press('postDesk.answers');
  await press('letter.paste');
  await letter.get('textarea[aria-label="letter.paste"]').setValue(JSON.stringify({
    format:replyFormat,id:'d'.repeat(32),question:'',version,line:null,branch:null,before:'',after:'',
    margins:[{at:2,comment:'这里等了多久？',suggestion:''}],
  }));
  await vi.waitFor(()=>expect(letter.findAll('button').find(b=>b.text()==='letter.read')?.element.disabled).toBe(false));
  await press('letter.read');
  await letter.get('button.source').trigger('click');
  expect(view.emitted('seek')).toEqual([[3]]);
  expect(dialog.open).toBe(false);
  await view.setProps({index:1});
  await view.findAll('button').find(b=>b.text()==='playedLetter.resume')!.trigger('click');
  expect(dialog.open).toBe(true);
  expect(letter.text()).toContain('这里等了多久？');
  expect(view.getComponent(ReadingLetter).props('passage')?.lines).toHaveLength(3);
  view.unmount();
});

it('先停笔能揭晓后文，截稿时预览只到选定段落，缩稿后不会默发全文',async()=>{
  const passage={lines:['风声','月光','阁楼里的信'],speaker:'',pause:3,branches:[]};
  const view=mount(ReadingLetter,{props:{active:true,passage}});
  try {
    await view.findAll('select')[1].setValue('1');
    expect(view.text()).toContain('letter.revealLater');
    await view.get('select').setValue('prefix');
    await view.findAll('select')[1].setValue('2');
    const preview=()=>view.findAll('button').find(b=>b.text()==='letter.preview');
    await vi.waitFor(()=>expect(preview()?.element.disabled).toBe(false));
    const dialog=view.get('dialog').element as HTMLDialogElement;
    dialog.showModal=()=>{dialog.open=true;};
    dialog.close=()=>{dialog.open=false;};
    await preview()!.trigger('click');
    const page=view.get('iframe').attributes('srcdoc');
    expect(page).toContain('月光');
    expect(page).not.toContain('阁楼里的信');
    await view.setProps({passage:{...passage,lines:['风声','月光']}});
    expect(view.text()).toContain('letter.cutChanged');
    expect(preview()).toBeUndefined();
    expect(dialog.open).toBe(false);
  } finally {view.unmount();}
});

it('不连续摘录按寄出顺序收信，重复句也能准确回到第三处试改',async()=>{
  const marks=['旧钥匙','未选段落','新钥匙'].map((matched,i)=>({key:'mark'+i,chapter:i,
    hit:{path:'原文路径',display_path:'章'+i,revision:'a',offset:2,line:1,column:3,matched,before:'私人前文',after:''}}));
  const quotes=[{position:1,role:'setup',quote:'旧钥匙',draft:'新钥匙'},{position:3,role:'payoff',quote:'新钥匙'}];
  const view=mount(ThreadReader,{props:{active:true,marks,quotes}});
  const copy=view.getComponent(ReadingLetter).props('passage')!;
  expect(copy.lines).toEqual(['1 · 新钥匙','3 · 新钥匙']);
  expect(JSON.stringify(copy)).not.toMatch(/setup|payoff|旧钥匙|原文路径|未选段落|私人前文/);
  const version=await letterVersion(copy);
  const press=(name:string)=>view.findAll('button').find(b=>b.text().startsWith(name))!.trigger('click');
  await press('postDesk.answers');
  await press('letter.paste');
  await view.get('textarea[aria-label="letter.paste"]').setValue(JSON.stringify({
    format:replyFormat,id:'c'.repeat(32),question:'记住了什么？',version,line:1,branch:null,before:'这句',after:'',
  }));
  await vi.waitFor(()=>expect(view.findAll('button').find(b=>b.text()==='letter.read')?.element.disabled).toBe(false));
  await press('letter.read');
  await view.get('button.quote').trigger('click');
  expect(view.emitted('locate')).toEqual([['mark2']]);
  await view.setProps({quotes:quotes.slice(0,1)});
  expect(view.find('button.quote').exists()).toBe(false);
  view.unmount();
});
