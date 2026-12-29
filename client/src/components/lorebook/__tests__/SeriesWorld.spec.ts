import {describe, expect, it, vi} from 'vitest';
import {flushPromises, mount} from '@vue/test-utils';
import {createI18n} from 'vue-i18n';
import zhCN from '@/i18n/locales/zh-CN';
import {parseWorldviewMarkdown} from '@/utils/worldviewMarkdown';
import {fieldSuggestions,selectWorldFields,previewSeriesWorld,applySeriesWorld, exportSeriesWorld, parseSeriesWorld, worldDependencies} from '@/services/seriesWorld';
import WorldDraft from '../WorldDraft.vue';
import SeriesWorldDialog from '../SeriesWorldDialog.vue';
import {useWorldDocument} from '../useWorldDocument';
import {fetchWithAuth} from '@/services/apiClient';

vi.mock('@/services/apiClient',()=>({getUserId:()=> 'author', fetchWithAuth:vi.fn()}));
const entries=[{title:'渡口',body:'桥已断。'},{title:'来信',body:'- 来处 ↗：渡口'}];
const raw=exportSeriesWorld('江上','冬',entries);

describe('系列设定',()=>{
  it('带出选中的模块并提示缺少的引用，拒绝重复、越界标题和多余内容',()=>{
    const {sections}=parseWorldviewMarkdown('# 私稿\n## 未公开\n隐情\n## 来信\n- 来处 ↗：渡口');
    const text=exportSeriesWorld('江上','秋',sections.slice(1));
    expect(text).not.toContain('隐情');
    expect(worldDependencies(parseSeriesWorld(text).entries,['来信'])).toEqual(['渡口']);
    expect(()=>exportSeriesWorld('江上','秋',[...entries,...entries])).toThrow();
    expect(()=>exportSeriesWorld('江上','秋',[{title:'来信',body:'\n## 越界\nx'}])).toThrow();
    expect(()=>parseSeriesWorld(JSON.stringify({...JSON.parse(raw),script:'stop'}))).toThrow();
  });

  it('只采纳选中的字段，重复字段不猜配对，保留本书段落',()=>{
    const local={title:'南桥',body:'这里是正史。\n- 始建：春分\n- 别名：旧桥\n- 别名：北桥'};
    const proposed={title:'南桥',body:'猜测。\n- 始建：立春\n- 别名：假名\n- 建材：石'};
    const fields=fieldSuggestions(local,proposed);
    expect(fields.map(f=>f.label)).toEqual(['始建','建材']);
    expect(selectWorldFields(local,[fields[1]]).body).toBe(local.body+'\n- 建材： 石');
  });

  it('手动更新只改选中条目，前言与本地分支保留',()=>{
    const before='前言\r\n## 渡口\r\n旧桥\r\n## 支线\r\n  暮色。';
    const next=applySeriesWorld(before,entries);
    expect(next).toBe('前言\r\n## 渡口\r\n桥已断。\r\n\r\n## 支线\r\n  暮色。\r\n\r\n## 来信\r\n- 来处 ↗：渡口');
    expect(applySeriesWorld(next,entries)).toBe(next);
    expect(()=>applySeriesWorld(before+'\n## 渡口\n分支',entries)).toThrow();
  });

  it('对照时默认保留本书设定，确认前不改原稿',async()=>{
    const source='## 渡口\n桥还在。';
    const view=mount(SeriesWorldDialog,{props:{source,sections:parseWorldviewMarkdown(source).sections,active:0,busy:false},
      global:{plugins:[createI18n({legacy:false,locale:'zh-CN',messages:{'zh-CN':zhCN}})]}});
    const dialog=view.get('dialog').element as HTMLDialogElement;
    dialog.showModal=()=>{dialog.open=true;};
    dialog.close=()=>{dialog.open=false;};
    await view.get('button').trigger('click');
    const picker=view.get('input[type=file]');
    Object.defineProperty(picker.element,'files',{value:[{size:raw.length,text:async()=>raw}]});
    await picker.trigger('change');
    await flushPromises();
    expect(view.text()).toContain('桥还在。');
    expect(view.text()).toContain('桥已断。');
    expect(view.emitted('apply')).toBeUndefined();
    await view.get('footer button').trigger('click');
    expect(view.emitted('apply')).toEqual([[source+'\n\n## 来信\n- 来处 ↗：渡口']]);
    view.unmount();
  });
});

it('离开项目时提交编辑时的快照，迟到的读取和旧流不写入新书',async()=>{
  let project='冬';
  const doc=useWorldDocument(()=>project,vi.fn());
  let finish!:(value:Response)=>void;
  const pending=new Promise<Response>(resolve=>{finish=resolve;});
  const fetch=vi.mocked(fetchWithAuth);
  fetch.mockReturnValueOnce(pending).mockResolvedValueOnce(Response.json({})).mockResolvedValueOnce(Response.json({content:'新书'}));
  const load=doc.loadWorldview();
  await flushPromises();
  doc.startStream();
  doc.worldview.value='雪地';
  doc.onWorldviewInput();
  project='夏';
  doc.leave();
  await doc.loadWorldview();
  doc.appendStream('旧流');
  finish(Response.json({content:'旧版'}));
  await load;
  expect(JSON.parse(String(fetch.mock.calls[1][1]?.body))).toMatchObject({projectName:'冬',content:'雪地'});
  expect(doc.worldview.value).toBe('新书');
  expect(doc.worldviewSaveStatus.value).toBe('saved');
});

it('只送审当前模块，跨表情符号和同句使用码点位置，冲突时保留试改',async()=>{
  const fetch=vi.mocked(fetchWithAuth);
  fetch.mockClear();
  const prefix='# 🌧潮汐\n## 北岸\n封港\n## 南岸\n';
  const source=prefix+'封港';
  const view=mount(WorldDraft,{props:{source,section:parseWorldviewMarkdown(source).sections[1],base:'a'.repeat(64),project:'海'},
    global:{plugins:[createI18n({legacy:false,locale:'zh-CN',messages:{'zh-CN':zhCN}})]}});
  const dialog=view.get('dialog').element;
  dialog.showModal=()=>{dialog.open=true;};
  await view.get('button').trigger('click');
  await view.get('textarea').setValue('开放');
  expect(fetch).not.toHaveBeenCalled();
  fetch.mockResolvedValueOnce(new Response(null,{status:409}));
  await view.findAll('footer button').at(-1)!.trigger('click');
  await flushPromises();
  expect(fetch.mock.calls[0][0]).toContain('/world-draft');
  expect(JSON.parse(String(fetch.mock.calls[0][1]?.body))).toMatchObject({
    offset:Array.from(prefix).length,original:'封港',content:'开放',
  });
  expect(view.get('textarea').element.value).toBe('开放');
  expect(view.get('[role=alert]').text()).toContain('原稿已变动');
  view.unmount();
});

it('另一个入口采纳提案后不覆盖新世界观，核对后的草稿按新版本保存',async()=>{
  const doc=useWorldDocument(()=> '书',vi.fn());
  const fetch=vi.mocked(fetchWithAuth);
  fetch.mockClear();
  fetch.mockResolvedValueOnce(Response.json({content:'原版',revision:'a'}))
    .mockResolvedValueOnce(Response.json({current:{content:'采纳版',revision:'b'}},{status:409}));
  await doc.loadWorldview();
  doc.worldview.value='本地草稿';
  doc.onWorldviewInput();
  await doc.loadWorldview();
  expect(doc.conflict.value?.content).toBe('采纳版');
  expect(doc.worldview.value).toBe('本地草稿');
  expect(JSON.parse(String(fetch.mock.calls[1][1]?.body)).revision).toBe('a');
  doc.worldview.value='合并稿';
  doc.onWorldviewInput();
  await doc.loadWorldview();
  expect(fetch).toHaveBeenCalledTimes(2);
  fetch.mockResolvedValueOnce(Response.json({revision:'c'}));
  doc.resolveConflict(true);
  await flushPromises();
  expect(JSON.parse(String(fetch.mock.calls[2][1]?.body))).toMatchObject({revision:'b',content:'合并稿'});
  expect(doc.worldviewSaveStatus.value).toBe('saved');
});

it('保存失败后保留草稿，重新编辑后才再次提交',async()=>{
  const doc=useWorldDocument(()=> '书',vi.fn());
  const fetch=vi.mocked(fetchWithAuth);
  fetch.mockResolvedValueOnce(new Response(null,{status:500}));
  doc.worldview.value='本地修改';
  doc.onWorldviewInput();
  await doc.loadWorldview();
  expect(doc.worldviewSaveStatus.value).toBe('error');
  expect(doc.worldview.value).toBe('本地修改');
  fetch.mockResolvedValueOnce(Response.json({})).mockResolvedValueOnce(Response.json({content:'再编辑'}));
  doc.worldview.value='再编辑';
  doc.onWorldviewInput();
  await doc.loadWorldview();
  expect(doc.worldviewSaveStatus.value).toBe('saved');
  expect(doc.worldview.value).toBe('再编辑');
});

it('系列升级只预选来稿独有改动，不带入冲突、遗漏、重名和新条目',async()=>{
  const source='## 南桥\n本书支线\n- 始建：冬\n- 建材：木\n- 名字：小桥\n- 别称：旧\n\n## 码头\n春';
  const view=mount(SeriesWorldDialog,{props:{source,sections:parseWorldviewMarkdown(source).sections,active:0,busy:false},
    global:{plugins:[createI18n({legacy:false,locale:'zh-CN',messages:{'zh-CN':zhCN}})]}});
  const dialog=view.get('dialog').element as HTMLDialogElement;
  dialog.showModal=()=>{dialog.open=true;};
  dialog.close=()=>{dialog.open=false;};
  const open=async(index:number,text:string)=>{
    const picker=view.findAll('input[type=file]')[index];
    Object.defineProperty(picker.element,'files',{configurable:true,value:[{size:text.length,text:async()=>text}]});
    await picker.trigger('change');
    await flushPromises();
  };
  const prior=[{title:'南桥',body:'正史\n- 始建：春\n- 建材：木\n- 名字：大桥\n- 别称：旧\n- 别称：重复'},
    {title:'码头',body:'春'},{title:'遗址',body:'只在旧版'}];
  try {
    await view.get('button').trigger('click');
    await open(0,exportSeriesWorld('江上','冬',[
      {title:'南桥',body:'正史\n- 始建：夏\n- 建材：石\n- 名字：大桥\n- 别称：新'},
      {title:'码头',body:'秋'},{title:'山边',body:'未对照'}]));
    await open(1,exportSeriesWorld('同名异书','春',prior));
    expect(view.get('footer button').attributes('disabled')).toBeDefined();
    await open(1,exportSeriesWorld('江上','春',prior));
    expect(view.emitted('apply')).toBeUndefined();
    expect(view.get('footer button').attributes('disabled')).toBeDefined();
    await view.findAll('.baseline button')[1].trigger('click');
    await view.get('footer button').trigger('click');
    expect(view.emitted('apply')).toBeUndefined();
    expect(view.get('.preview').text()).toContain('本书支线');
    await view.findAll('footer button').at(-1)!.trigger('click');
    const result=view.emitted('apply')![0][0] as string;
    expect(result).toMatch(/本书支线\n- 始建：冬\n- 建材：\s*石\n- 名字：小桥\n- 别称：旧/);
    expect(result).toContain('## 码头\n秋');
    expect(result).not.toMatch(/山边|遗址/);
  } finally {view.unmount();}
});

it('私人书架按需加载，仅发送选中设定，取阅和撤下不写入本书',async()=>{
  const source='## 渡口\n木桥\n## 尾声\n隐藏结局';
  const fetch=vi.mocked(fetchWithAuth).mockReset();
  const entry={id:'winter',series:'江上',edition:'冬',count:2};
  fetch.mockResolvedValueOnce(Response.json([entry]));
  const view=mount(SeriesWorldDialog,{props:{source,sections:parseWorldviewMarkdown(source).sections,active:0,busy:false},
    global:{plugins:[createI18n({legacy:false,locale:'zh-CN',messages:{'zh-CN':zhCN}})]}});
  const dialog=view.get('dialog').element as HTMLDialogElement;
  dialog.showModal=()=>{dialog.open=true;};
  const press=async(text:string)=>{
    await view.findAll('.shelf button').find(b=>b.text().includes(text))!.trigger('click');
    await flushPromises();
  };
  try {
    await view.get('button').trigger('click');
    expect(fetch).not.toHaveBeenCalled();
    const shelf=view.get<HTMLDetailsElement>('details.shelf');
    shelf.element.open=true;
    await shelf.trigger('toggle');
    await flushPromises();
    await view.get('[aria-label="系列名称"]').setValue('江上');
    await view.get('[aria-label="版本名"]').setValue('秋');
    const previous={...entry,id:'fall',edition:'秋',count:1};
    fetch.mockResolvedValueOnce(Response.json([previous,entry]));
    await press('存上书架');
    const uploaded=String(fetch.mock.calls.at(-1)?.[1]?.body);
    expect(parseSeriesWorld(uploaded).entries).toEqual([{title:'渡口',body:'木桥'}]);
    expect(uploaded).not.toContain('隐藏结局');
    fetch.mockResolvedValueOnce(new Response(raw));
    await view.findAll('.versions article')[1].get('button').trigger('click');
    await flushPromises();
    expect(view.text()).toContain('桥已断。');
    fetch.mockResolvedValueOnce(new Response(uploaded));
    await press('用作旧版');
    expect(view.text()).toContain('秋 → 冬');
    expect(view.get('footer button').attributes('disabled')).toBeDefined();
    const count=fetch.mock.calls.length;
    await press('撤下');
    expect(fetch).toHaveBeenCalledTimes(count);
    fetch.mockResolvedValueOnce(Response.json([entry]));
    await press('确认撤下');
    expect(fetch).toHaveBeenLastCalledWith('/api/series-shelf/fall',expect.objectContaining({method:'DELETE'}));
    expect(view.emitted('apply')).toBeUndefined();
  } finally {view.unmount();}
});

it('固定本书参考后按需获取两版，上架顺序与选择不修改当前设定',async()=>{
  const source='## 渡口\n旧桥';
  const fetch=vi.mocked(fetchWithAuth).mockReset();
  const entries=[{id:'winter',series:'江上',edition:'冬',count:2},{id:'spring',series:'江上',edition:'春',count:1}];
  const catalog={scope:'a'.repeat(64),pinned:null,editions:entries,updates:[]};
  fetch.mockResolvedValueOnce(Response.json(catalog));
  const view=mount(SeriesWorldDialog,{props:{project:'续集',source,sections:parseWorldviewMarkdown(source).sections,
    active:0,busy:false},global:{plugins:[createI18n({legacy:false,locale:'zh-CN',messages:{'zh-CN':zhCN}})]}});
  const dialog=view.get('dialog').element as HTMLDialogElement;
  dialog.showModal=()=>{dialog.open=true;};
  try {
    await view.get('button').trigger('click');
    const shelf=view.get<HTMLDetailsElement>('details.shelf');
    shelf.element.open=true;
    await shelf.trigger('toggle');
    await flushPromises();
    expect(fetch.mock.calls[0][0]).toBe('/api/series-shelf/books/'+encodeURIComponent('续集'));
    fetch.mockResolvedValueOnce(Response.json({...catalog,pinned:'spring',updates:['winter']}));
    await view.findAll('button').filter(b=>b.text()==='设为本书参考')[1].trigger('click');
    await flushPromises();
    expect(JSON.parse(String(fetch.mock.calls[1][1]?.body))).toEqual({scope:catalog.scope,pinned:null,target:'spring'});
    expect(fetch).toHaveBeenCalledTimes(2);
    fetch.mockResolvedValueOnce(new Response(exportSeriesWorld('江上','春',[{title:'渡口',body:'旧桥'}])))
      .mockResolvedValueOnce(new Response(raw));
    await view.get('.reference button').trigger('click');
    await flushPromises();
    expect(view.text()).toContain('春 → 冬');
    expect(view.get('footer button').attributes('disabled')).toBeDefined();
    expect(view.emitted('apply')).toBeUndefined();
  } finally {view.unmount();}
});

it('整条覆盖展示失去的旧备注，能返回调整并在没有后续改动时原样撤销',async()=>{
  const source='前言\r\n## 渡口\r\n本书备注\r\n本书备注\r\n## 尾声\r\n保留';
  const view=mount(SeriesWorldDialog,{props:{source,sections:parseWorldviewMarkdown(source).sections,active:0,busy:false},
    global:{plugins:[createI18n({legacy:false,locale:'zh-CN',messages:{'zh-CN':zhCN}})]}});
  const dialog=view.get('dialog').element as HTMLDialogElement;
  dialog.showModal=()=>{dialog.open=true;};
  dialog.close=()=>{dialog.open=false;};
  try {
    await view.get('button').trigger('click');
    const picker=view.get('input[type=file]');
    const incoming=exportSeriesWorld('江上','冬',[{title:'渡口',body:'本书备注\n新资料'}]);
    Object.defineProperty(picker.element,'files',{value:[{size:incoming.length,text:async()=>incoming}]});
    await picker.trigger('change');
    await flushPromises();
    await view.get('input[aria-label="渡口"]').setValue(true);
    await view.get('footer button').trigger('click');
    expect(view.get('.preview del').text()).toBe('本书备注');
    expect(view.get('.preview').text()).not.toContain('尾声');
    expect(view.emitted('apply')).toBeUndefined();
    await view.get('footer button').trigger('click');
    expect(view.find('.preview').exists()).toBe(false);
    await view.get('footer button').trigger('click');
    await view.findAll('footer button').at(-1)!.trigger('click');
    const result=view.emitted('apply')![0][0] as string;
    expect(result).toContain('新资料');
    await view.setProps({source:result,sections:parseWorldviewMarkdown(result).sections});
    await view.get('button').trigger('click');
    await view.findAll('button').find(b=>b.text().includes('撤销上一次'))!.trigger('click');
    expect(view.emitted('apply')![1]).toEqual([source]);
  } finally {view.unmount();}
});

it('校样按实际被替换的内容提取查证词，同一旧值在不同字段可独立核对',()=>{
  const source='## 城门\n夜间封闭。\n- 西门：河岸\n- 东门：河岸\n- 名字：照旧';
  const plan=previewSeriesWorld(source,[{title:'城门',body:'白天封闭。\n- 西门：岛上\n- 东门：城中\n- 名字：照旧'}]);
  expect(plan.changes[0].lookups).toEqual([
    {label:'西门',search:'河岸',replacement:'岛上'},
    {label:'东门',search:'河岸',replacement:'城中'},
    {label:'',search:'夜间封闭。',replacement:''},
  ]);
});
