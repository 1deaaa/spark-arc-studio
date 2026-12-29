import {DOMWrapper,flushPromises,mount} from '@vue/test-utils';
import {beforeEach,expect,it,vi} from 'vitest';
import {imageIssues,imageUses} from '@/services/imageUse';
import type {SavedExcerpt} from '@/services/excerptDrafts';
import {listExcerpts} from '@/services/excerptDrafts';
import {fetchPresentationManifest} from '@/services/presentationService';
import ProjectImageUse from '../ProjectImageUse.vue';
import ScriptImageReferences from '../ScriptImageReferences.vue';
import DialogueImages from '../DialogueImages.vue';
import {fetchWithAuth} from '@/services/apiClient';

beforeEach(()=>{ vi.mocked(fetchWithAuth).mockReset(); });

it('展开才核对剧本，翻页保留已查台词和无法核对的稿件',async()=>{
  const send=vi.mocked(fetchWithAuth);
  send.mockResolvedValueOnce(Response.json({items:[{scene:'塔',quote:'谁在敲门？',line:3}],skipped:[],next_cursor:'1:2'}))
    .mockResolvedValueOnce(Response.json({items:[],skipped:['缺页.arc'],next_cursor:null}));
  const view=mount(ScriptImageReferences,{props:{project:'书',asset:'rain'}});
  expect(send).not.toHaveBeenCalled();
  const details=view.get('details');
  details.element.open=true;
  await details.trigger('toggle');
  await flushPromises();
  await view.get('button').trigger('click');
  await flushPromises();
  expect(view.text()).toContain('谁在敲门？');
  expect(view.text()).toContain('缺页.arc');
  expect(JSON.parse(String(send.mock.lastCall?.[1]?.body))).toEqual({asset:'rain',cursor:'1:2'});
  view.unmount();
});

it('相同画面在两路汇合时，试换一条和两条有不同影响，保留汇合处会撤掉来源',async()=>{
  const items=[3,6,9].map(line=>({path:'海.arc',revision:'v',scene:'码头',line,quote:String(line),
    kind:line===9?'inherited':'explicit',visibility:'shown',origins:line===9?[3,6]:[line],shown_origins:line===9?[3,6]:[line]}));
  vi.mocked(fetchWithAuth).mockResolvedValueOnce(Response.json({items,skipped:[],next_cursor:null}));
  const view=mount(ScriptImageReferences,{props:{project:'书',asset:'rain',expanded:true}});
  await flushPromises();
  await view.findAll('button').find(button=>button.text()==='imageUse.plan')!.trigger('click');
  const checks=view.findAll('input');
  await checks[0].setValue(true);
  const merge=view.findAll('article')[2];
  expect(merge.text()).toContain('imageUse.sometimes');
  await checks[1].setValue(true);
  expect(merge.text()).toContain('imageUse.always');
  await merge.get('button').trigger('click');
  expect(checks.every(box=>!box.element.checked)).toBe(true);
  expect(vi.mocked(fetchWithAuth)).toHaveBeenCalledTimes(1);
  view.unmount();
});

it('只在点开时读备选图，按指定来源送审，连接中断后复用同一次请求',async()=>{
  const items=[4,7].map(line=>({path:'潮.arc',display_path:'潮',revision:'rev',scene:'港',line,
    kind:line===4?'explicit':'inherited',visibility:line===4?'covered':'shown',
    origins:[4],shown_origins:line===4?[]:[4]}));
  const send=vi.mocked(fetchWithAuth);
  send.mockResolvedValueOnce(Response.json({items,skipped:[],next_cursor:null}))
    .mockResolvedValueOnce(Response.json([{id:'dawn',title:'晨光',path:'bg/dawn.png',type:'background'}]))
    .mockRejectedValueOnce(Error('offline')).mockResolvedValueOnce(new Response(null,{status:409}));
  const view=mount(ScriptImageReferences,{props:{project:'书',asset:'rain',expanded:true}});
  const click=async(key:string)=>{
    await view.findAll('button').find(b=>b.text()===key)!.trigger('click');
    await flushPromises();
  };
  await flushPromises();
  await click('imageUse.plan');
  await view.get('input').setValue(true);
  expect(send).toHaveBeenCalledTimes(1);
  await click('imageUse.pickDraft');
  await click('晨光');
  await click('imageUse.sendDraft');
  expect(view.get('[role=alert]').text()).toBe('imageUse.draftError');
  await click('imageUse.sendDraft');
  expect(view.get('[role=alert]').text()).toBe('imageUse.staleDraft');
  const payload=send.mock.calls[2][1]?.body;
  expect(JSON.parse(String(payload))).toMatchObject({path:'潮.arc',base:'rev',lines:[4],before:'rain',after:'dawn'});
  expect(send.mock.calls[3][1]?.body).toBe(payload);
  view.unmount();
});

it('显示分支来源和遮挡，按需只看需要核对的镜头', async () => {
  vi.mocked(fetchWithAuth).mockResolvedValueOnce(Response.json({items:[
    {path:'夜.arc',line:3,scene:'渡口',quote:'信背面',kind:'inherited',choices:['留'],speaker:'青',visibility:'covered'},
    {path:'夜.arc',line:7,scene:'渡口',quote:'等船',kind:'explicit',choices:['走'],visibility:'shown'},
    {path:'夜.arc',line:9,scene:'渡口',quote:'相遇',kind:'automatic',choices:[],visibility:'conditional'},
  ],skipped:[],next_cursor:null}));
  const view=mount(ScriptImageReferences,{props:{project:'书',asset:'rain'}});
  const details=view.get('details');
  details.element.open=true;
  await details.trigger('toggle');
  await flushPromises();
  expect(view.text()).toContain('imageUse.inherited');
  expect(view.text()).toContain('等船');
  await view.get('button').trigger('click');
  expect(view.text()).not.toContain('等船');
  expect(view.text()).toContain('› 留');
  expect(view.text()).toContain('青');
  expect(view.text()).toContain('imageUse.covered');
  expect(view.text()).toContain('imageUse.conditional');
  view.unmount();
});

async function inspect(view:ReturnType<typeof mount>) {
  expect(document.querySelector('dialog')).toBeNull();
  const proto=window.HTMLDialogElement.prototype;
  const previous=[proto.showModal,proto.close];
  proto.showModal=function(){this.open=true;};
  proto.close=function(){this.open=false;};
  try {
    await view.get('button').trigger('click');
    await flushPromises();
    const dialog=document.body.querySelector('dialog')!;
    await vi.waitFor(()=>expect(dialog.querySelector('.preview')).not.toBeNull());
    dialog.close=proto.close;
    return {dialog,body:new DOMWrapper(dialog)};
  } finally {
    [proto.showModal,proto.close]=previous;
  }
}

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));
vi.mock('@/services/excerptDrafts',()=>({listExcerpts:vi.fn()}));
vi.mock('@/services/presentationService',()=>({fetchPresentationManifest:vi.fn()}));
vi.mock('@/services/apiClient',()=>({fetchWithAuth:vi.fn()}));
const payload={manifest:{assets:{
  old:{type:'background',id:'sea',url:'/sea.png'},
  glass:{type:'scene_illustration',id:'glass',url:'/glass.png'},
  actor:{type:'character_sprite',id:'actor',characterId:'青',url:'/sprite.png'},
}}};
it('对白缩略图遵循自动立绘、明确隐藏与旧版 ID，展开前不查剧本', async()=>{
  const node={id:1,chr:'青',txt:'夜',presentation:{bg:'sea',illustration:'glass'}};
  const view=mount(DialogueImages,{props:{project:'书',node,characters:{},assets:payload.manifest.assets}});
  expect(view.findAll('img').map(item=>item.attributes('src')).sort()).toEqual(['/glass.png','/sea.png','/sprite.png']);
  expect(view.text()).toContain('imageUse.automatic');
  await view.setProps({node:{...node,show:{sprite:'hide',bg:'#aaa'}}});
  expect(view.findAll('img')).toHaveLength(0);
  expect(fetchWithAuth).not.toHaveBeenCalled();
  view.unmount();
});
const scene={version:4,speaker:'青',text:'月亮。\n\n窗外。\n纸上。\n渡口。\n船来了。',
  fork:true,branches:[{label:'走',outcome:'远行。'},{label:'留',outcome:'等雨。\n雨停了。',consequence:{cost:'',event:'',reward:'',text:'月光下的路。'}}],
  shots:[{line:0,caption:'月亮。',bg:'old'},{line:3,caption:'纸上。',illustration:'glass'},
    {line:4,caption:'渡口。',illustration:'clear',sprite:'clear'}]};
const item={...scene,id:'scene',hit:{display_path:'夜渡',line:3},locked_frames:[2],
  reference:{...scene,version:1,shots:[{line:0,caption:'月亮。',bg:'sea'}]}} as unknown as SavedExcerpt;
const query={track:'bg' as const,id:'sea'};

it('按清单键和素材编号找到当前版与留版，区分保护、遮盖、继承、默认立绘与分支',()=>{
  const uses=imageUses([item],payload,query);
  expect(uses.map(row=>[row.start,row.end,row.locked,row.kind,row.reference])).toEqual([
    [0,0,false,'visible',false],[1,1,true,'visible',false],[2,2,false,'covered',false],
    [3,4,false,'visible',false],[0,4,false,'visible',true],
  ]);
  expect(uses[1].inherited).toBe(true);
  expect(uses[3].branches).toEqual(['走','留']);
  const sprites=imageUses([item],payload,{id:'actor',track:'sprite'});
  expect(sprites[0].kind).toBe('automatic');
  expect(sprites.some(r=>!r.reference && r.start<=3 && r.end>=3)).toBe(false);
});

it('缺失插图不遮住背景，悬空镜头独立列出，有歧义的编号不能认成另一张图',()=>{
  const bad={...item,shots:[...scene.shots,{line:null,caption:'旧句',bg:'old'}]};
  const missing={manifest:{assets:{old:payload.manifest.assets.old}}};
  const issues=imageIssues(imageUses([bad],missing));
  expect(issues.map(row=>[row.id,row.kind,row.missing])).toEqual([['old','orphan',false],['glass','visible',true]]);
  expect(imageUses([bad],missing,query).some(row=>row.kind==='covered')).toBe(false);
  const clash={manifest:{assets:{...payload.manifest.assets,dup:payload.manifest.assets.old}}};
  expect(imageUses([bad],clash,query).every(row=>row.reference && row.missing)).toBe(true);
});

it('点开才查项目，锁定区间与分支都能定位到实际台词',async()=>{
  vi.mocked(listExcerpts).mockResolvedValueOnce([item]);
  vi.mocked(fetchPresentationManifest).mockResolvedValueOnce(payload);
  const view=mount(ProjectImageUse,{props:{project:'样稿',query}});
  expect(listExcerpts).not.toHaveBeenCalled();
  const {dialog,body}=await inspect(view);
  await body.findAll('.filters button')[1].trigger('click');
  expect(body.get('.preview').text()).toContain('窗外。');
  await body.findAll('.filters button')[2].trigger('click');
  await body.findAll('.branches button')[2].trigger('click');
  expect(body.get('.preview').text()).toContain('等雨。');
  await body.findAll('.steps button')[1].trigger('click');
  expect(body.get('.preview').text()).toContain('雨停了。');
  await body.findAll('.steps button')[1].trigger('click');
  expect(body.get('.preview').text()).toContain('月光下的路。');
  await view.setProps({project:'另一本'});
  expect(dialog.open).toBe(false);
  view.unmount();
});

it('文件实检只读取当前项目的唯一地址，失败关联所有区间，取消后不更新结果',async()=>{
  const {checkStageImages}=await import('@/services/checkStageImages');
  const local='/api/presentation/sample/assets/sea.png';
  const rows=imageUses([item],payload,query).map(row=>({...row,url:local}));
  const files=[...rows,...['https://other.test/a','/api/presentation/other/assets/sea.png',
    '/api/presentation/sample/assets/%2E%2E/private'].map(url=>({...rows[0],url}))];
  const controller=new AbortController();
  const progress=vi.fn();
  vi.mocked(fetchWithAuth).mockResolvedValueOnce(new Response(null,{status:404}));
  const result=await checkStageImages(files,'sample',controller.signal,progress);
  expect(fetchWithAuth).toHaveBeenCalledTimes(1);
  expect(result).toEqual({failed:new Set([local]),total:1,skipped:3});
  expect(imageIssues(files,result.failed)).toEqual(rows);
  vi.mocked(fetchWithAuth).mockImplementationOnce(async()=>{controller.abort();throw Error();});
  progress.mockClear();
  await expect(checkStageImages(files,'sample',controller.signal,progress)).rejects.toMatchObject({name:'AbortError'});
  expect(progress.mock.calls).toEqual([[0,1]]);
});

it('检查失联镜头时按素材位置返回草稿，对照版仍只读',async()=>{
  const detached={line:null,caption:'旧句',bg:'lost'};
  const original={...item,shots:[...scene.shots,detached],reference:{...scene,shots:[detached]}};
  vi.mocked(listExcerpts).mockResolvedValueOnce([original]);
  vi.mocked(fetchPresentationManifest).mockResolvedValueOnce(payload);
  const view=mount(ProjectImageUse,{props:{project:'样稿'}});
  const {dialog,body}=await inspect(view);
  await body.findAll('.filters button')[2].trigger('click');
  expect(body.find('.locate').exists()).toBe(false);
  await body.findAll('.filters button')[0].trigger('click');
  await body.get('.locate').trigger('click');
  expect(view.emitted('locate')).toEqual([[original,-1,scene.shots.length]]);
  expect(original.shots.at(-1)?.line).toBeNull();
  view.unmount();
});
