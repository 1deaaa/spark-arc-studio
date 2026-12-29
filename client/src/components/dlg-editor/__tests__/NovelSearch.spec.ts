import { beforeEach, expect, it, vi } from 'vitest';
import { flushPromises, mount } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { useProjectStore } from '../../stores/projectStore';
import { useSceneStore } from '../../stores/sceneStore';
import { useFileStore } from '../../stores/fileStore';
import { locateNovelHit, passageReference, resolveNovelHit } from '@/services/novelSearch';
import { excerptOffset } from '@/services/excerptDrafts';
import {continueTerms,termScope,termsAtReveal,planTermRange,termChapters,markedTerms, type Decision,type termApi} from '@/services/termSheet';
import TermDesk from '../TermDesk.vue';
import {newTerms} from '@/services/termSheet';
import TermBatch from '../TermBatch.vue';
import TermRecheck from '../TermRecheck.vue';
import TermRange from '../TermRange.vue';
import NovelSearch from '../NovelSearch.vue';
import {reactive} from 'vue';
import RevealWitnesses from '../RevealWitnesses.vue';
import {newStudy,readingMarks} from '@/services/revealStudy';

const send = vi.hoisted(() => vi.fn());
vi.mock('@/services/apiClient', async () => ({
  ...await vi.importActual<typeof import('@/services/apiClient')>('@/services/apiClient'), fetchWithAuth: send,
}));
vi.mock('vue-i18n', async () => ({
  ...await vi.importActual<typeof import('vue-i18n')>('vue-i18n'), useI18n: () => ({ t: (k: string) => k }),
}));

const hit = { path: '卷二/开头.md', offset: 4, display_path: '卷二/开头.md', revision: 'v2', line: 3, column: 2,
  before: '灯\n\n🌧', matched: '灯塔', after: '。' };
const body = '灯\n\n🌧灯塔。';
beforeEach(() => {
  setActivePinia(createPinia());
  useProjectStore()._currentProject = 'demo';
  send.mockReset();
});

it('按用法试读不同章的同名文字，不改变保留决定或扩大整章勾选',async()=>{
  const paths=['一.md','二.md'];
  useFileStore().fileTree=paths.map(path=>({type:'story',path,name:path}));
  const items=[0,1,1].map((i,index)=>({...hit,path:paths[i],display_path:paths[i],offset:index*10,before:'望见'}));
  const page={items,scanned:2,skipped:[],next_cursor:null};
  const session=reactive(newTerms('灯塔',page));
  session.scope='a'.repeat(64);
  session.replacement='灯楼';
  session.variants.speech='老塔';
  const {marks}=readingMarks([page],paths);
  session.choices[marks[0].key]={keep:false,role:'speech'};
  session.choices[marks[1].key]={keep:true,role:'other'};
  const view=mount(TermDesk,{props:{project:'demo',session,disabled:false,reviewing:false}});
  try {
    await flushPromises();
    const lens=view.get('select[aria-label="termLook.all"]');
    await lens.setValue('speech');
    await view.findAll('button').find(b=>b.text()==='termLook.read')!.trigger('click');
    expect(view.text()).toContain('望见老塔。');
    expect(view.text()).not.toContain('terms.choose');
    await lens.setValue('other');
    expect(view.text()).toContain('望见灯塔。');
    await lens.setValue('pending');
    expect(view.findAll('article')).toHaveLength(1);
    expect(markedTerms(marks,session.choices).map(m=>m.keep)).toEqual([false,true]);
    expect(send).not.toHaveBeenCalled();
  } finally { view.unmount(); }
});

it('码点列定位到跨 DOM 文本节点的原句，正文不一致时停止定位', () => {
  const editor = document.createElement('div');
  editor.innerHTML = '灯<br><br>🌧灯<span>塔。</span>';
  expect(locateNovelHit(editor, body, hit)?.toString()).toBe('灯塔');
  expect(locateNovelHit(editor, body, { ...hit, column: 3 })).toBeNull();
  expect(locateNovelHit(editor, body + '改动', hit)).toBeNull();
});

it('精确打开时拒绝回退到其他目录下的同名章节', async () => {
  const files = useFileStore();
  files.fileTree = [{ type: 'story', path: '卷一/开头.md', name: '开头.md' }];
  await expect(files.setCurrentFile('demo', hit.display_path, true)).rejects.toThrow();
  expect(files.selectedFile).toBeNull();
});

it('从改编草稿回到重命名章节，等待定位时若作者已切稿则不再接管导航', async () => {
  const scene = useSceneStore();
  const files = useFileStore();
  scene.currentFilePath = '起点.md';
  const moved = '卷三/新章.md';
  files.fileTree = [{ type: 'story', name: '新章.md', path: moved, unit_id: 'u' }];
  vi.spyOn(scene, 'flushStorySave').mockResolvedValue(true);
  const open = vi.spyOn(files, 'setCurrentFile').mockResolvedValue(undefined);
  const view = mount(NovelSearch, { props: { editor: null, frame: null } });
  const saved = { ...hit, unit_id: 'u', body_digest: 'd' };
  const result = { ...hit, status: 'verified', unit_id: 'u', path: moved, display_path: moved };
  send.mockImplementationOnce(async () => {
    scene.currentFilePath = '作者新选.md';
    return Response.json(result);
  });
  await view.vm.openSource(saved);
  expect(send).toHaveBeenCalledOnce();
  expect(open).not.toHaveBeenCalled();
  send.mockResolvedValueOnce(Response.json(result));
  await view.vm.openSource(saved);
  expect(open).toHaveBeenCalledWith('demo', moved, true);
  view.unmount();
});

it('选段引用仅携带身份、正文摘要与码点范围，改稿后不能沿用旧坐标', async () => {
  const saved = { ...hit, unit_id: 'u', body_digest: 'd', matched: '雨\n🌧灯塔' };
  expect(passageReference(saved)).toEqual({ unit_id: 'u', body_digest: 'd', offset: 4, length: 5 });
  expect(await resolveNovelHit('demo', hit)).toBe(hit);
  expect(send).not.toHaveBeenCalled();
  send.mockResolvedValueOnce(Response.json({ status: 'verified', unit_id: 'u', path: '新卷/夜.md',
    display_path: '新卷/夜.md', revision: 'v3', line: 1, column: 1 }));
  expect(await resolveNovelHit('demo', saved)).toMatchObject({ display_path: '新卷/夜.md', revision: 'v3' });
  expect(JSON.parse(send.mock.calls[0][1].body)).toEqual(passageReference(saved));
  send.mockResolvedValueOnce(Response.json({ status: 'changed', unit_id: 'u' }));
  expect(await resolveNovelHit('demo', saved)).toBeNull();
  expect(saved).toMatchObject({ display_path: hit.display_path, revision: 'v2' });
});

it('草稿未保存时保留查找面板，不跳转。项目变化后清除旧命中', async () => {
  const scene = useSceneStore();
  scene.currentFilePath = '卷一/开头.md';
  vi.spyOn(scene, 'flushStorySave').mockResolvedValue(false);
  const open = vi.spyOn(useFileStore(), 'setCurrentFile');
  const view = mount(NovelSearch, { props: { editor: null, frame: null }, global: { stubs: { teleport: true } } });
  await view.get('button').trigger('click');
  await flushPromises();
  send.mockResolvedValue(Response.json({ items: [hit], scanned: 1, skipped: [], next_cursor: null }));
  await view.get('input').setValue('灯塔');
  await view.get('form').trigger('submit');
  await flushPromises();
  expect(view.get('mark').text()).toBe('灯塔');
  await view.findAll('button').find(b => b.text().includes(hit.display_path))!.trigger('click');
  await flushPromises();
  expect(open).not.toHaveBeenCalled();
  expect(view.get('[role="alert"]').text()).toBe('novelSearch.unsaved');
  useProjectStore()._currentProject = 'other';
  await flushPromises();
  expect(view.find('mark').exists()).toBe(false);
  view.unmount();
});

it('批注冲突后保留内容，重新选句仅上传新定位与作者输入', async () => {
  const view = mount(NovelSearch, { props: { editor: null, frame: null }, global: { stubs: { teleport: true } } });
  const click = async (label: string) => {
    await view.findAll('button').find(b => b.text() === label)!.trigger('click');
    await flushPromises();
  };
  const find = async (revision: string) => {
    send.mockResolvedValueOnce(Response.json({ items: [{ ...hit, revision }], scanned: 1, skipped: [] }));
    await view.get('input').setValue('灯塔');
    await view.get('form').trigger('submit');
    await flushPromises();
  };
  await click('novelSearch.open');
  await find('v2');
  await click('notes.add');
  await view.get('textarea').setValue('谁点的灯');
  send.mockResolvedValueOnce(new Response(null, { status: 409 }));
  await click('notes.save');
  expect(view.get('[role="alert"]').text()).toBe('notes.conflict');
  await click('notes.rebind');
  await find('v3');
  await click('notes.choose');
  expect(view.get('textarea').element.value).toBe('谁点的灯');
  const note = { id: 'demo', text: '谁点的灯', kind: 'comment', resolved: false, version: 1, hit: { ...hit, revision: 'v3' } };
  send.mockResolvedValueOnce(Response.json(note)).mockResolvedValueOnce(Response.json({ items: [note] }));
  await click('notes.save');
  const writes = send.mock.calls.filter(([, init]) => init.method === 'PUT');
  expect(writes[1][0]).toBe(writes[0][0]);
  expect(JSON.parse(writes[1][1].body)).toEqual({
    version: 0, text: note.text, kind: 'comment', resolved: false,
    anchor: { path: hit.path, matched: '灯塔', offset: 4, revision: 'v3' },
  });
  expect(view.get('article').text()).toContain(note.text);
  await click('notes.edit');
  await view.get('[role="checkbox"]').trigger('click');
  send.mockResolvedValueOnce(Response.json(note)).mockResolvedValueOnce(Response.json({ items: [note] }));
  await click('notes.save');
  expect(JSON.parse(send.mock.calls.at(-2)![1].body)).toMatchObject({ version: 1, resolved: true, anchor: null });
  view.unmount();
});

it('跨段选中第二处重复台词，按码点存储并还原选区', () => {
  const editor = document.createElement('div');
  editor.innerHTML = '灯塔<br>🌧灯塔<br>雨停';
  const content = '灯塔\n🌧灯塔\n雨停';
  const matched = '灯塔\n雨停';
  const range = locateNovelHit(editor, content, { ...hit, line: 2, matched });
  expect(range?.startContainer).toBe(editor.childNodes[2]);
  expect(range?.toString()).toBe('灯塔雨停');
  expect(excerptOffset(editor, content, range!, matched)).toBe(4);
  expect(excerptOffset(editor, content, range!, '灯塔')).toBe(-1);
});

it('查前文跨章后，保存成功才返回原章并选中第二处同名词', async () => {
  const scene = useSceneStore();
  const files = useFileStore();
  const start = '写作.md';
  const draft = '灯塔🌧灯塔';
  scene.currentFilePath = start;
  scene.scriptData = draft;
  const frame = document.createElement('div');
  frame.scrollTop = 210;
  const editor = document.createElement('div');
  document.body.append(editor);
  editor.innerHTML = '灯塔🌧<b>灯塔</b>';
  const range = document.createRange();
  range.selectNodeContents(editor.lastChild!);
  window.getSelection()!.removeAllRanges();
  window.getSelection()!.addRange(range);
  const flush = vi.spyOn(scene, 'flushStorySave').mockResolvedValue(true);
  vi.spyOn(scene, 'savedStoryRevision').mockImplementation(() => scene.currentFilePath === start ? 'v1' : hit.revision);
  const open = vi.spyOn(files, 'setCurrentFile').mockImplementation(async (_, path) => {
    scene.currentFilePath = path;
    scene.scriptData = path === start ? draft : body;
    editor.textContent = scene.scriptData;
    frame.scrollTop = 0;
  });
  const view = mount(NovelSearch, { props: { editor, frame }, global: { stubs: { teleport: true } } });
  await view.get('button').trigger('pointerdown');
  await view.get('button').trigger('click');
  await flushPromises();
  send.mockResolvedValueOnce(Response.json({ items: [hit], scanned: 1, skipped: [], next_cursor: null }));
  await view.get('input').setValue('灯塔');
  await view.get('form').trigger('submit');
  await flushPromises();
  await view.get('.hit').trigger('click');
  await flushPromises();
  expect(scene.currentFilePath).toBe(hit.display_path);
  const back = view.findAll('button').find(button => button.text() === 'novelSearch.return')!;
  flush.mockResolvedValueOnce(false);
  await back.trigger('click');
  await flushPromises();
  expect(open).toHaveBeenCalledTimes(1);
  await back.trigger('click');
  await flushPromises();
  expect(scene.currentFilePath).toBe(start);
  expect(window.getSelection()?.toString()).toBe('灯塔');
  expect(window.getSelection()?.anchorOffset).toBe(4);
  expect(frame.scrollTop).toBe(210);
  view.unmount();
  editor.remove();
});

it('查到光标前，跨行表情只计一个码点，交接请求不夹带后文', async () => {
  const editor = document.createElement('div');
  editor.innerHTML = '灯<br><br>🌧灯塔。';
  document.body.appendChild(editor);
  const scene = useSceneStore();
  scene.currentFilePath = hit.path;
  scene.scriptData = body;
  vi.spyOn(scene,'savedStoryRevision').mockReturnValue('v2');
  useFileStore().fileTree = [{ type:'story', path: hit.path, name:'开头.md', unit_id:'u' }];
  const view = mount(NovelSearch, { props:{ editor, frame:editor }, global:{ stubs:{ teleport:true } } });
  try {
    const range = locateNovelHit(editor, body, hit)!;
    window.getSelection()?.removeAllRanges();
    window.getSelection()?.addRange(range);
    const open = view.findAll('button').find(b => b.text() === 'novelSearch.open')!;
    await open.trigger('pointerdown');
    await open.trigger('click');
    await flushPromises();
    await view.get('input[type=checkbox]').setValue(true);
    await view.get('form input').setValue('灯');
    send.mockResolvedValueOnce(Response.json({ items:[
      { ...hit, before:'第一句', matched:'灯', after:'亮了' },
      { ...hit, before:'第二句', matched:'灯', after:'未灭' },
    ], scanned:1, skipped:[] }));
    await view.get('form').trigger('submit');
    await flushPromises();
    expect(JSON.parse(send.mock.calls.at(-1)![1].body).before).toBe('u:v2:4');
    expect(view.get('pre').text()).not.toContain('灯塔');
    await view.get('details input[type=checkbox]').setValue(true);
    expect(view.find('pre').exists()).toBe(false);
    await view.findAll('details input[type=checkbox]')[1].setValue(true);
    const note = view.get('pre').text();
    expect(note).toContain('第一句灯亮了');
    expect(note).not.toContain('第二句');
    expect(note).not.toContain('u:v2:4');
  } finally {
    view.unmount();
    editor.remove();
  }
});

it('翻页后同句不再提示唯一移位，可只带一处续审且不改旧命中',async()=>{
  const sheet={id:'sheet',version:1,word:'灯塔',replacement:'高塔',marks:[{...hit,keep:true,role:'plain' as const}]};
  const one={...hit,path:'晨.md',display_path:'晨.md',revision:'new',comparison:'relocated' as const,
    sentence_key:'same',previous_chapter:hit.path};
  const two={...one,path:'晚.md',display_path:'晚.md',before:'海边'};
  const first={items:[one,{...one,offset:44,sentence_key:'different'}],scanned:1,skipped:[],next_cursor:'1:0'};
  const view=mount(TermRecheck,{props:{paths:['晨.md','晚.md'],pages:[first],sheet,disabled:false}});
  expect(view.text()).toContain('termAudit.source');
  await view.setProps({pages:[first,{...first,items:[two],next_cursor:null}]});
  const action=(key:string)=>view.findAll('button').filter(button=>button.text().includes('termAudit.'+key));
  await action('compareGroup')[0].trigger('click');
  expect(view.findAll('button.quote')).toHaveLength(2);
  expect(view.text()).not.toContain('termAudit.source');
  await action('onlyHere')[1].trigger('click');
  const [hits]=view.emitted('follow')![0] as [typeof two[]];
  expect(hits).toHaveLength(1);
  expect(hits[0]).toMatchObject({path:'晚.md',comparison:'repeated'});
  expect(hits[0]).not.toHaveProperty('previous_chapter');
  expect(one.comparison).toBe('relocated');
  expect(two.previous_chapter).toBe(hit.path);
  view.unmount();
});

it('跨章移位给出旧章线索，点选后只回到当前稿',async()=>{
  const sheet={id:'sheet',version:1,word:'灯塔',replacement:'高塔',marks:[{...hit,keep:true,role:'plain' as const}]};
  const moved={...hit,path:'晨.md',display_path:'晨.md',revision:'new',comparison:'relocated' as const,previous_chapter:hit.path};
  const view=mount(TermRecheck,{props:{paths:[moved.display_path],pages:[{items:[moved],scanned:1,skipped:[],next_cursor:null}],sheet,disabled:false}});
  const row=view.get('button.quote');
  expect(row.text()).toContain('termAudit.source');
  await row.trigger('click');
  expect(view.emitted('open')![0]).toEqual([moved]);
});

it('复核时单看本章新增句，回原文使用新版位置，切换范围后清除不再可用的筛选',async()=>{
  const sheet={id:'sheet',version:1,word:'灯塔',replacement:'高塔',marks:[{...hit,keep:true,role:'plain' as const}]};
  const items=(['shifted','added','repeated'] as const).map((comparison,i)=>({
    ...hit,comparison,revision:'new',offset:10+i*5,
  }));
  const view=mount(TermRecheck,{props:{paths:[hit.display_path],pages:[{items,scanned:1,skipped:[],next_cursor:null}],sheet,disabled:false}});
  await view.findAll('button').find(b=>b.text().includes('termAudit.added'))!.trigger('click');
  expect(view.findAll('button.quote')).toHaveLength(1);
  await view.findAll('button').find(b=>b.text().includes('termAudit.follow'))!.trigger('click');
  const [hits]=view.emitted('follow')![0] as [typeof items];
  const next=continueTerms({...sheet,variants:{speech:'老师'}},hits,'work');
  expect(next).toMatchObject({replacement:'高塔',origin:'sheet',scope:'work',variants:{speech:'老师'},saved:''});
  expect(next.choices).toEqual({});
  expect(next.pages).toHaveLength(1);
  expect(next.pages[0].items).toEqual([items[1]]);
  expect(next.pages[0].next_cursor).toBeNull();
  await view.get('button.quote').trigger('click');
  expect(view.emitted('open')).toEqual([[items[1]]]);
  const end=view.findAll('select')[1];
  await end.setValue(end.findAll('option')[1].element.value);
  expect(view.get('button.quote').text()).toContain('termAudit.shifted');
  view.unmount();
});

it('续写复核不沿用失效保护，重选范围后只回到当前原句，跨页版本不一致不扩大范围',async()=>{
  const unit_id='chapter';
  const keep={...hit,unit_id,keep:true,role:'plain' as const};
  const sheet={id:'sheet',version:1,word:'灯塔',replacement:'高塔',marks:[keep,
    {...keep,offset:20,keep:false},{...keep,offset:30,unit_id:'former'}]};
  const items=[4,11,20,30].map(offset=>({...hit,unit_id,offset}));
  const first={items,scanned:1,skipped:[],next_cursor:'1:0'};
  const view=mount(TermRecheck,{props:{paths:[hit.display_path],pages:[first],sheet,disabled:false}});
  expect(view.findAll('button.quote')).toHaveLength(2);
  expect(view.text()).toContain('termAudit.unverified');
  const end=view.findAll('select')[1];
  await end.setValue(end.findAll('option')[3].element.value);
  expect(view.findAll('button.quote')).toHaveLength(1);
  await view.get('button.quote').trigger('click');
  expect(view.emitted('open')).toEqual([[items[1]]]);
  await view.setProps({pages:[first,{...first,items:[{...items[1],revision:'new'}]}]});
  expect(view.text()).toContain('termAudit.partial');
  expect(view.text()).toContain('termRange.order');
  expect(view.findAll('button.quote')).toHaveLength(0);
  expect(send).not.toHaveBeenCalled();
  view.unmount();
});

it('改口分界保护前文和同名异人，保留最初的人工决定，冲突和超额均提示',async()=>{
  const matches=Array.from({length:4},(_,i)=>({key:String(i),chapter:i<2?0:1,
    hit:{...hit,path:i<2?'卷一':'卷二',display_path:i<2?'卷一':'卷二',offset:i*10}}));
  const original:Record<string,Decision>={'2':{role:'other',keep:true}};
  const transfer=termsAtReveal('灯塔',[],matches,'1',{'2':{locked:true},'3':{replacement:'高塔'}});
  expect(transfer.boundary).toBe('1');
  expect(transfer.choices).toEqual({'2':{role:'plain',keep:true},'3':{role:'plain',keep:true}});
  const later=termsAtReveal('灯塔',[],matches,'1',{'0':{locked:true},'3':{replacement:'高塔'}},'after');
  expect(termScope(matches,'灯塔',later.after).matches.map(m=>m.key)).toEqual(['2','3']);
  expect(Object.keys(later.choices)).toEqual(['3']);
  expect(termScope(matches.slice(2),'灯塔',later.after)).toMatchObject({matches:[],expired:true});
  const plan=planTermRange(matches,original,'1','3','speech',true)!;
  expect(plan).toMatchObject({chapters:2,edit:2,preserve:1,skipped:1,limit:false});
  expect(plan.next['0'].keep).toBe(true);
  expect(plan.next['2']).toEqual(original['2']);
  expect(planTermRange(matches,plan.next,'3','3','plain',true)?.earlierEdits).toBe(1);
  expect(planTermRange(matches,original,'3','1','plain',true)).toBeNull();
  const many=Array.from({length:33},(_,i)=>({...matches[0],key:String(i)}));
  expect(planTermRange(many,{},'0','32','speech',false)?.limit).toBe(true);
  const view=mount(TermRange,{props:{matches,modelValue:original,replacement:'灯',variants:{},disabled:false,partial:true}});
  const details=view.get('details');
  (details.element as HTMLDetailsElement).open=true;
  await details.trigger('toggle');
  await view.get('select').setValue('1');
  await view.get('input[type=checkbox]').setValue(true);
  await view.get('button').trigger('click');
  const updated=view.emitted('update:modelValue')![0][0] as Record<string,Decision>;
  expect(updated['0'].keep).toBe(true);
  await view.setProps({modelValue:updated});
  await view.findAll('button').find(item=>item.text()==='termRange.undo')!.trigger('click');
  expect(view.emitted('update:modelValue')![1][0]).toEqual(original);
  view.unmount();
});

it('展开才读取人物，按编号选取直接关系，不从关系推测知情点',async()=>{
  const page={items:[hit],skipped:[],scanned:1,next_cursor:null};
  const session=reactive(newStudy(page,{subject:'阿晚',points:{},skipped:[]}));
  session.comparing=true;
  const {marks}=readingMarks([page],[hit.display_path]);
  const view=mount(RevealWitnesses,{props:{project:'demo',session,marks,from:0,to:0,caption:String,disabled:false}});
  expect(send).not.toHaveBeenCalled();
  send.mockResolvedValueOnce(Response.json([{id:1,name:'阿晚'},{id:2,name:'阿晚'},{id:3,name:'阿澄'}]))
    .mockResolvedValueOnce(Response.json([
      {id:'a',source:'3',target:'2',relation:'旧友',note:'同船'},
      {id:'b',source:'1',target:'3',relation:'邻居'},
    ]));
  const fold=view.get('details details');
  (fold.element as HTMLDetailsElement).open=true;
  await fold.trigger('toggle');
  await flushPromises();
  expect(fold.get('select').element.value).toBe('');
  await fold.get('select').setValue('2');
  expect(fold.text()).toContain('阿澄 → 阿晚 #2');
  expect(fold.text()).not.toContain('邻居');
  expect(fold.text()).toContain('同船');
  const add=fold.findAll('button').find(button=>button.text().includes('阿澄'))!;
  await add.trigger('click');
  expect(session.witnesses).toMatchObject([{name:'阿澄',characterId:'3',evidence:''}]);
  expect(add.element.disabled).toBe(true);
  expect(view.text()).toContain('witness.uncertain');
  expect(send).toHaveBeenCalledTimes(2);
  view.unmount();
});

it('揭晓前移后按不同知情状态逐处回看，不切换人物证据',async()=>{
  const page={items:[0,1,2,3].map(offset=>({...hit,offset})),skipped:[],scanned:1,next_cursor:null};
  const session=reactive(newStudy(page));
  session.comparing=true;
  const {marks}=readingMarks([page],[hit.display_path]);
  session.witnesses.push({id:1,name:'阿澄',evidence:marks[1].key});
  const view=mount(RevealWitnesses,{props:{project:'demo',session,marks,from:3,to:0,caption:String,disabled:false}});
  const shift=view.get('.shift');
  expect(shift.text()).toContain('witness.readerOnly');
  expect(shift.text()).toContain('witness.personOnly');
  await shift.findAll('button')[1].trigger('click');
  await shift.get('input').setValue('2');
  await shift.get('button.quote').trigger('click');
  expect(view.emitted('open')?.[0]).toEqual([marks[2].hit]);
  expect(session.witnesses[0].evidence).toBe(marks[1].key);
  await view.setProps({to:3});
  expect(view.find('.shift').exists()).toBe(false);
  view.unmount();
});

it('移动读者的揭晓点，人物证据仍能独立回到原句',async()=>{
  const page={items:[hit,{...hit,offset:24,line:6}],skipped:[],scanned:1,next_cursor:null};
  const session=reactive(newStudy(page));
  session.comparing=true;
  const {marks}=readingMarks([page],[hit.display_path]);
  const view=mount(RevealWitnesses,{props:{project:"demo",session,marks,from:1,to:0,caption:String,disabled:false}});
  await view.findAll('button').find(b=>b.text()==='witness.add')!.trigger('click');
  await view.get('input').setValue('阿晚 · 留下');
  await view.findAll('select')[1].setValue(marks[1].key);
  expect(view.text()).toContain('witness.unaware');
  await view.setProps({to:1});
  expect(view.text()).not.toContain('witness.unaware');
  await view.findAll('button').find(b=>b.text().includes('witness.source'))!.trigger('click');
  expect(view.emitted('open')?.[0]).toEqual([marks[1].hit]);
  expect(send).not.toHaveBeenCalled();
  view.unmount();
});

it('旧信跨过换章，已有改动须明确改为保留，撤回恢复逐句用法',async()=>{
  const matches=Array.from({length:6},(_,i)=>({key:String(i),chapter:i<3?0:1,
    hit:{...hit,path:i<3?'上':'下',display_path:i<3?'上':'下',offset:i*8}}));
  const original:Record<string,Decision>={
    '0':{role:'speech',keep:false},'2':{role:'narration',keep:false},'3':{role:'other',keep:true},
  };
  const protect=planTermRange(matches,original,'1','4','quote',true,'preserve')!;
  expect(protect).toMatchObject({preserve:3,edit:0,skipped:1,earlierEdits:0});
  expect(protect.reverting.map(item=>item.key)).toEqual(['2']);
  expect(protect.next['2']).toEqual({role:'narration',keep:true});
  expect(protect.next['3']).toEqual(original['3']);
  expect(protect.next['4']).toEqual({role:'quote',keep:true});
  const after=planTermRange(matches,protect.next,'0','5','plain',false)!;
  expect(termChapters(markedTerms(matches,after.next)).flatMap(c=>c.edits.map(e=>e.offset))).toEqual([0,40]);
  const view=mount(TermRange,{props:{matches,modelValue:original,replacement:'灯',variants:{},disabled:false,partial:false,boundary:'1'}});
  await view.get('input[value=preserve]').setValue(true);
  const apply=view.get('button');
  expect(apply.element.disabled).toBe(true);
  await view.get('input[type=checkbox]').setValue(true);
  expect(apply.element.disabled).toBe(false);
  await view.findAll('select')[1].setValue('4');
  expect(apply.element.disabled).toBe(true);
  await view.findAll('select')[2].setValue('quote');
  await view.get('input[type=checkbox]').setValue(true);
  await apply.trigger('click');
  const updated=view.emitted('update:modelValue')![0][0] as Record<string,Decision>;
  expect(updated).toEqual(protect.next);
  await view.setProps({modelValue:updated});
  await view.findAll('button').find(item=>item.text()==='termRange.undo')!.trigger('click');
  expect(view.emitted('update:modelValue')![1][0]).toEqual(original);
  view.unmount();
});

it('合并送审只提交核对过的那章，重选后旧按钮失效',async()=>{
  const compare=vi.fn().mockResolvedValue({items:[
    {path:'上',key:'first',edits:[{search:'海',replacement:'河',offset:1}],kept:0,issue:null},
    {path:'下',kept:1,issue:'protected'},
  ]});
  const sendChapter=vi.fn().mockResolvedValue({status:'pending',request_id:'pending-chapter'});
  const api={compare,sendChapter} as unknown as ReturnType<typeof termApi>;
  const view=mount(TermBatch,{props:{
    library:['海','云','风'].map(id=>({id,count:1,version:1,word:id,replacement:'雨'})),
    busy:false,selecting:true,reviewing:false,onRun:task=>{void task(api);},
  }});
  const boxes=view.findAll('input');
  await boxes[0].setValue(true);
  await boxes[1].setValue(true);
  await view.findAll('button').find(b=>b.text()==='jointTerms.compare')!.trigger('click');
  await flushPromises();
  expect(view.text()).toContain('jointTerms.protected');
  expect(view.findAll('article button')).toHaveLength(1);
  await view.get('article button').trigger('click');
  await flushPromises();
  expect(sendChapter).toHaveBeenCalledWith(['海','云'],'first');
  await view.get('article button').trigger('click');
  expect(view.emitted('review')).toEqual([['pending-chapter']]);
  await boxes[2].setValue(true);
  expect(view.findAll('article')).toHaveLength(0);
  view.unmount();
});
