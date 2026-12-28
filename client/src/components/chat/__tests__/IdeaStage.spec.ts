import { DOMWrapper, flushPromises, mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import { parseIdeaFile } from '@/services/ideaFile';
import { listIdeas, saveIdea } from '@/services/ideaDrafts';
import { downloadBlob } from '@/utils/downloadBlob';
import ferry from '../../../../../presenter/Portable/examples/ferry/SparkArc.idea.json';
import {openPocketCopy, pocketPlan, returnFormat} from '@/services/pocketReturn';
import {importYarn,restoreYarn} from '@/services/yarnBridge';
import IdeaStage from '../IdeaStage.vue';

vi.mock('@/composables/useAgentRegistry',()=>({useAgentRegistry:()=>({
  getAgentIcon:()=> 'Wand2', getAgentName:()=> '灵感', getAgentColor:()=> 'currentColor',
})}));
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));
vi.mock('@/services/ideaDrafts', () => ({ listIdeas:vi.fn(), ideaScope: vi.fn(async () => '作品'), saveIdea: vi.fn(async (_project, id, version) => ({ id, version: version + 1 })) }));
vi.mock('@/utils/downloadBlob', () => ({ downloadBlob: vi.fn() }));
vi.mock('@/services/gamePackage', () => ({ previewGamePackage: vi.fn() }));

it('多份交接单各自保留改稿，夹入无效文件时不替换已有作品', async () => {
  const mounted = mount(IdeaStage, { attachTo: document.body, props: { draft: '手头稿', project: 'demo' } });
  const view = new DOMWrapper(document.body);
  const dialog = view.get('dialog').element as HTMLDialogElement;
  dialog.showModal = () => { dialog.open = true; };
  await mounted.get('button').trigger('click');
  const picker = view.get('header input[type=file]');
  const load = async (...entries: unknown[]) => {
    const files = entries.map((value, i) => ({ name: i + '.handoff.json', size: 512, text: async () => JSON.stringify(value) }));
    Object.defineProperty(picker.element, 'files', { configurable: true, value: files });
    await picker.trigger('change');
    await flushPromises();
  };
  const unit = (id: string) => ({ format: 'sparkarc.handoff.v1', unit: id, title: id, intent: id,
    files: { 'story.arc': '来信', 'routes.json': [{ id, choices: [] }] } });
  await load(unit('rain'), unit('mist'));
  const select = view.get('select');
  const intent = () => view.get('.handoff textarea');
  await intent().setValue('留下雨声');
  await select.setValue('1');
  expect((intent().element as HTMLTextAreaElement).value).toBe('mist');
  await load(unit('new'), unit('../broken'));
  expect(view.text()).toContain('gameTrial.collectionError');
  await select.setValue('0');
  expect((intent().element as HTMLTextAreaElement).value).toBe('留下雨声');
  mounted.unmount();
});

it('来稿单独试玩与保存，切回手头稿仍保留编辑和版本', async () => {
  const mounted = mount(IdeaStage, { attachTo: document.body, props: { draft: '原稿', project: 'demo' } });
  const view = new DOMWrapper(document.body);
  const dialog = view.get('dialog').element as HTMLDialogElement;
  dialog.showModal = () => { dialog.setAttribute('open', ''); dialog.open = true; dialog.style.display = 'block'; };
  const click = (key: string) => {
    const button = view.findAll('button').find(b => b.text().includes(key) && !b.element.closest('[style*="display: none"]'));
    if (!button) throw new Error(`未找到 ${key}，当前内容 ${view.text().slice(0, 360)}`);
    return button.trigger('click');
  };
  await click('ideaStage.launch');
  expect(dialog.open).toBe(true);
  expect(parseIdeaFile(ferry).compiled.routes).toHaveLength(2);
  await click('ideaShelf.save');
  await flushPromises();
  await view.get('textarea.seed').setValue('尚未保存的灵感');
  const read = async (value: unknown) => {
    const input = view.get('header input[type=file]');
    const text = vi.fn(async () => JSON.stringify(value));
    Object.defineProperty(input.element, 'files', { configurable: true, value: [{ size: 512, text }] });
    await input.trigger('change');
    await flushPromises();
    expect(text).toHaveBeenCalled();
    expect(view.get('dialog').element.open).toBe(true);
  };
  await read({ ...ferry, id: '别的项目' });
  expect(view.text()).toContain('ideaStage.badFile');
  await read(ferry);
  expect(view.text()).toContain('ideaStage.fileOpened');
  expect(view.get('.stage').text()).toContain('检票员');
  await click('把船票递给检票员');
  await click('consequence.simulate');
  expect(view.get('.stage').text()).toContain('巡逻艇也掉了头');
  expect(saveIdea).toHaveBeenCalledTimes(1);
  await click('ideaShelf.save');
  await flushPromises();
  await click('ideaStage.exportFile');
  expect(downloadBlob).toHaveBeenCalledWith(expect.any(Blob), 'SparkArc.idea.json');
  await click('ideaStage.original');
  expect((view.get('textarea.seed').element as HTMLTextAreaElement).value).toBe('尚未保存的灵感');
  const transfer = view.findAll('fieldset input[type=checkbox]').at(-1)!;
  await transfer.setValue(true);
  await click('portableWriting.use');
  expect((view.get('textarea.seed').element as HTMLTextAreaElement).value).toBe('尚未保存的灵感');
  expect((view.get('.page textarea:not(.seed)').element as HTMLTextAreaElement).value).toBe(ferry.novel);
  await click('portableWriting.undo');
  expect((view.get('.page textarea:not(.seed)').element as HTMLTextAreaElement).value).toBe('原稿');
  await click('ideaShelf.update');
  await flushPromises();
  const [original, imported, updated] = vi.mocked(saveIdea).mock.calls;
  expect(imported[1]).not.toBe(original[1]);
  expect(imported[2]).toBe(0);
  expect(updated[1]).toBe(original[1]);
  expect(updated[2]).toBe(1);
  expect(updated[5]).toBe("作品");
  mounted.unmount();
});

it('拒绝越界动作、重名选项和隐藏的 ARC 指令', () => {
  const [a, b] = ferry.branches;
  for (const branch of [{ ...a, act: 'other' }, { ...a, label: b.label }, { ...a, outcome: '停船\n@act light:main' }]) {
    expect(() => parseIdeaFile({ ...ferry, branches: [branch, b] })).toThrow();
  }
});

it('四语故事都能交付双分支，从样例试演后可以回到手头稿', async () => {
  const files = import.meta.glob('../../../examples/story-starts/*/*.idea.json', { eager: true, import: 'default' });
  expect(Object.keys(files)).toHaveLength(12);
  for (const file of Object.values(files)) expect(parseIdeaFile(file).compiled.routes).toHaveLength(2);
  const mounted = mount(IdeaStage, { attachTo: document.body, props: { draft: '手头稿', project: 'demo' } });
  const view = new DOMWrapper(document.body);
  const dialog = view.get('dialog').element as HTMLDialogElement;
  dialog.showModal = () => { dialog.open = true; };
  await mounted.get('button').trigger('click');
  await view.get('textarea.seed').setValue('最后一位乘客');
  const click = (label: string) => view.findAll('button').find(b => b.text().includes(label))!.trigger('click');
  await click('starts.peek');
  expect(view.text()).toContain('拿出半张收据');
  expect(view.text()).toContain('谁的左肩会湿');
  expect(view.text()).not.toContain('寄件人是我');
  expect((view.get('textarea.seed').element as HTMLTextAreaElement).value).toBe('最后一位乘客');
  await click('starts.tryCopy');
  expect(view.get('.stage').text()).toContain('赵姨');
  await click('ideaStage.original');
  expect((view.get('textarea.seed').element as HTMLTextAreaElement).value).toBe('最后一位乘客');
  mounted.unmount();
});

it('Yarn 改写对白和选项时保留原注释、行标、缩进和换行，回读不会夹入命令',()=>{
  const raw='title: Start\r\n---\r\n// 注记\r\n舟: 下雪了。 #line:ab01\r\n-> 上船\r\n    舟: 坐稳。\r\n-> 等等\r\n    <<jump End>>\r\n===\r\ntitle: End\r\n---\r\n再会。\r\n===\r\n';
  const bridge=importYarn(raw);
  expect(bridge.blocked).toBe(false);
  expect(bridge.routes.map(route=>route.choices)).toEqual([['上船'],['等等']]);
  const edited=bridge.source.replace('下雪了。','结冰了。').replace('等等','留在岸边');
  expect(restoreYarn(bridge,edited)).toBe(raw.replace('下雪了。','结冰了。').replace('等等','留在岸边'));
  expect(restoreYarn(bridge,edited.replace('再会。','<<stop>>'))).toBeNull();
  expect(restoreYarn(bridge,edited.replace('…','丢失的内容'))).toBeNull();
  expect(importYarn(raw.replace('jump End','jump Missing')).blocked).toBe(true);
  expect(importYarn(raw.replace('-> 等等','-> 等等 <<if $ticket>>')).blocked).toBe(true);
});

it('从打开作品进入 Yarn 路线，存在未支持脚本时保留先前版本',async()=>{
  const mounted=mount(IdeaStage,{attachTo:document.body,props:{draft:'手头稿',project:'demo'}});
  const view=new DOMWrapper(document.body);
  const dialog=view.get('dialog').element as HTMLDialogElement;
  dialog.showModal=()=>{dialog.open=true;};
  await mounted.get('button').trigger('click');
  const picker=view.get('header input[type=file]');
  const load=async(name:string,line:string)=>{
    const file={name,size:256,text:async()=>'title: Start\n---\n'+line+'\n==='};
    Object.defineProperty(picker.element,'files',{configurable:true,value:[file]});
    await picker.trigger('change');
    await flushPromises();
  };
  await load('boat.yarn','最后一班船');
  expect(view.text()).toContain('boat.yarn');
  const report=view.findAll('dialog')[1].element as HTMLDialogElement;
  report.showModal=()=>{report.open=true;};
  await load('other.yarn','<<stop>>');
  expect(view.text()).toContain('<<stop>>');
  expect(view.text()).toContain('boat.yarn');
  mounted.unmount();
});

it('私人随行稿分段合并，未勾选不动，删除与两端不同改写单独核对',()=>{
  const base={seed:'开场',novel:'北桥\n点灯\n去渡口\n船来了\n尾声'};
  const working={seed:'新开场',novel:'南桥\n点灯\n往西走\n船来了\n尾声'};
  const incoming={seed:'开场',novel:'北桥\n熄灯\n往东走\n船来了'};
  const result=pocketPlan(working,incoming,base);
  expect(result.combine([])).toEqual(working);
  expect(result.offers.some(p=>p.conflict)).toBe(true);
  expect(result.offers.some(p=>p.deletion)).toBe(true);
  expect(result.combine(result.offers.map(p=>p.key))).toEqual({seed:'新开场',novel:'南桥\n熄灯\n往东走\n船来了'});
  const single=pocketPlan(working,{...base,novel:'北桥\n点灯\n去渡口\n船来了\n尾声\n后记'},base);
  expect(single.combine(single.offers.map(p=>p.key)).novel).toBe(working.novel+'\n后记');
  const file={format:returnFormat,base,file:ferry};
  expect(openPocketCopy(file).base).toEqual(base);
  expect(()=>openPocketCopy({...file,base:{...base,project:'不受信任'}})).toThrow();
});

it('单独请灵感专家时只填入种子，清空聊天输入后重开仍在原稿',async()=>{
  const readers=[
    {id:'agent_director',task:'whole' as const,name:'导演',disabled:false},
    {id:'agent_muse',task:'seed' as const,name:'灵感',disabled:false},
  ];
  const wrapper=mount(IdeaStage,{attachTo:document.body,props:{draft:'日落时还书',project:'demo',readers}});
  const view=new DOMWrapper(document.body);
  const dialog=view.get('dialog').element as HTMLDialogElement;
  dialog.showModal=()=>{dialog.open=true;};
  dialog.close=()=>{dialog.open=false;};
  await wrapper.get('button').trigger('click');
  const click=async(key:string)=>view.findAll('button').find(item=>item.text().includes(key))!.trigger('click');
  await view.get('textarea.seed').setValue('还一本不存在的书');
  await click('firstReader.seed');
  await click('firstReader.prepare');
  expect(wrapper.emitted('prepare')).toEqual([['firstReader.seedTask\n\n还一本不存在的书','agent_muse']]);
  await wrapper.setProps({draft:''});
  await wrapper.get('button').trigger('click');
  expect((view.get('textarea.seed').element as HTMLTextAreaElement).value).toBe('还一本不存在的书');
  wrapper.unmount();
});

it('取出连演副本修改台词前保留手头稿，再次回到连演仍是原来的版本', async()=>{
  const mounted=mount(IdeaStage,{attachTo:document.body,props:{draft:'手头稿'}});
  try {
    const view=new DOMWrapper(document.body);
    const dialog=view.get('dialog').element as HTMLDialogElement;
    dialog.showModal=()=>{dialog.open=true;};
    await mounted.get('button').trigger('click');
    const press=(key:string)=>view.findAll('button').find(button=>button.text().startsWith(key))!.trigger('click');
    await press('ideaStage.game');
    await press('sequence.title');
    await press('sequence.demo');
    expect(view.text()).toContain('无人认领的门铃');
    await press('sequence.edit');
    const name=view.findAll('.desk .page')[1].get('input');
    expect((name.element as HTMLInputElement).value).toBe('第七根伞骨');
    await name.setValue('改稿');
    await press('sequence.title');
    expect(view.get('ol').text()).toContain('第七根伞骨');
    expect(view.text()).toContain('sequenceChange.returnTo');
    expect(view.text()).not.toContain('sequence.update');
    await press('sequenceChange.arrange');
    expect(view.text()).toContain('sequence.update');
    await press('sequenceChange.fold');
    await press('sequence.single');
    await press('ideaStage.original');
    expect((view.get('textarea.seed').element as HTMLTextAreaElement).value).toBe('手头稿');
  } finally {mounted.unmount();}
});

it('未连接项目也能选择外部助手，只复制选中的材料，不启动本地会话',async()=>{
  const writeText=vi.fn().mockResolvedValue(undefined);
  const previous=Object.getOwnPropertyDescriptor(navigator,'clipboard');
  Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText}});
  const wrapper=mount(IdeaStage,{attachTo:document.body,props:{draft:'一艘空船'}});
  try {
    const view=new DOMWrapper(document.body);
    const dialog=view.get('dialog').element as HTMLDialogElement;
    dialog.showModal=()=>{dialog.open=true;};
    await wrapper.get('button').trigger('click');
    const click=async(key:string)=>view.findAll('button').find(item=>item.text().includes(key))!.trigger('click');
    await view.get('.page textarea:not(.seed)').setValue('手写的告别信');
    await view.get('textarea[aria-label="firstReader.compare"]').setValue('备选的结局');
    await click('handoffDesk.title');
    expect(writeText).not.toHaveBeenCalled();
    await click('voiceEdit.external');
    expect(writeText.mock.lastCall![0]).toContain('一艘空船');
    expect(writeText.mock.lastCall![0]).not.toContain('手写的告别信');
    await click('firstReader.rewrite');
    await click('voiceEdit.external');
    expect(writeText.mock.lastCall![0]).toContain('手写的告别信');
    expect(writeText.mock.lastCall![0]).not.toContain('一艘空船');
    expect(wrapper.emitted('prepare')).toBeUndefined();
    expect(writeText.mock.lastCall![0]).not.toContain('备选的结局');
    const novel=view.get<HTMLTextAreaElement>('.page textarea:not(.seed)');
    expect(novel.element.value).toBe('手写的告别信');
    await view.get('fieldset input[type=checkbox]').setValue(true);
    await click('portableWriting.use');
    expect(novel.element.value).toBe('备选的结局');
    await click('portableWriting.undo');
    expect(novel.element.value).toBe('手写的告别信');
  } finally {
    wrapper.unmount();
    if(previous) Object.defineProperty(navigator,'clipboard',previous);
    else Reflect.deleteProperty(navigator,'clipboard');
  }
});

it('按选项找回试演，预览不替换手头稿，放弃切换保留临时对照',async()=>{
  const book=Array.from({length:5},(_,i)=>({
    ...parseIdeaFile(ferry).content,id:String(i),version:2,seed:'书架'+i,fork:true,
    branches:[{label:'乘船'+i,outcome:'到岸'},{label:'不去',outcome:'回家'}],
  }));
  vi.mocked(listIdeas).mockResolvedValueOnce(book);
  const wrapper=mount(IdeaStage,{attachTo:document.body,props:{draft:'空船',project:'demo'}});
  const view=new DOMWrapper(document.body);
  const confirm=vi.spyOn(window,'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true);
  try {
    const dialog=view.get('dialog').element as HTMLDialogElement;
    dialog.showModal=()=>{dialog.open=true;};
    await wrapper.get('button').trigger('click');
    await flushPromises();
    const click=async(key:string)=>view.findAll('button').find(item=>item.text().includes(key))!.trigger('click');
    const alternative=view.get<HTMLTextAreaElement>('textarea[aria-label="firstReader.compare"]');
    await alternative.setValue('临时稿');
    await click('ideaShelf.library');
    await flushPromises();
    await view.get('input[aria-label="ideaShelf.search"]').setValue('乘船3');
    await click('书架3');
    expect(view.text()).not.toContain('书架4');
    expect(confirm).not.toHaveBeenCalled();
    await click('ideaShelf.open');
    expect(alternative.element.value).toBe('临时稿');
    expect(view.get<HTMLTextAreaElement>('textarea.seed').element.value).toBe('空船');
    await click('ideaShelf.open');
    expect(view.get<HTMLTextAreaElement>('textarea.seed').element.value).toBe('书架3');
    expect(view.get<HTMLTextAreaElement>('textarea[aria-label="firstReader.compare"]').element.value).toBe('');
  } finally {wrapper.unmount();confirm.mockRestore();}
});

it('本地试演建项取消后保留编辑，成功后仍须主动保存', async () => {
  const create = vi.fn(async (_mode: 'novel' | 'script') => {});
  const desk = mount(IdeaStage, { attachTo: document.body, props: { draft: '海边', createProject: create } });
  try {
    const view = new DOMWrapper(document.body);
    const dialog = view.get('dialog').element as HTMLDialogElement;
    dialog.showModal = () => { dialog.open = true; };
    dialog.close = () => { dialog.open = false; };
    await desk.get('button').trigger('click');
    const start = () => view.findAll('button').find(b => b.text() === 'ideaStage.startProject')!;
    const opening = () => view.get<HTMLTextAreaElement>('.page textarea:not(.seed)');
    await opening().setValue('半夜，有人敲窗。');
    await start().trigger('click');
    await vi.waitFor(() => expect(dialog.open).toBe(true));
    expect(create).toHaveBeenCalledWith('novel');
    expect(opening().element.value).toBe('半夜，有人敲窗。');
    await view.findAll('nav button').find(b => b.text() === 'ideaStage.script')!.trigger('click');
    create.mockImplementationOnce(async () => { await desk.setProps({project:'新作'}); });
    const saves = vi.mocked(saveIdea).mock.calls.length;
    await start().trigger('click');
    await vi.waitFor(() => expect(dialog.open).toBe(true));
    expect(create).toHaveBeenLastCalledWith('script');
    expect(opening().element.value).toBe('半夜，有人敲窗。');
    expect(view.text()).toContain('ideaShelf.save');
    expect(vi.mocked(saveIdea).mock.calls).toHaveLength(saves);
  } finally { desk.unmount(); }
});
