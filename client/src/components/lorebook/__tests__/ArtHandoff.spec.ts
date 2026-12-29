import { flushPromises, mount } from '@vue/test-utils';
import { describe, expect, it, vi } from 'vitest';
import { downloadBlob } from '@/utils/downloadBlob';
import { fetchArtPackage, previewArt, type ArtProof } from '@/services/presentationService';
import { sceneArtReferences } from '@/utils/sceneArtReferences';
import ArtHandoff from '@/components/share/ArtHandoff.vue';
import SpriteBrief from '../SpriteBrief.vue';
import ProfileSpriteProof from '../ProfileSpriteProof.vue';
import { findImageReferences } from '@/services/sceneReferences';

vi.mock('@/utils/downloadBlob', () => ({downloadBlob:vi.fn()}));
vi.mock('@/services/presentationService', () => ({ previewArt: vi.fn(), fetchArtPackage:vi.fn() }));
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key:string, args?: {project?:string}) => args?.project ? `${key} ${args.project}` : key }) }));
vi.mock('@/services/sceneReferences', () => ({ findImageReferences: vi.fn() }));

it('按作者的点选顺序交接清单键和用途，路径、图名和旧选择留在本地', async () => {
  const pictures = sceneArtReferences({
    rain:{id:'legacy',type:'background',title:'私有标题',path:'a.png'},
    dusk:{id:'dusk',type:'scene_illustration',path:'b.png'},
    girl:{id:'girl',type:'character_sprite',path:'c.png',characterId:'0'},
  },{ background:'legacy',previous:'dusk',sprite:'girl',cast:['0'] },'渡口');
  expect(pictures.map(p => p.assetId)).toEqual(['rain','dusk','girl']);
  const view = mount(ArtHandoff, {props:{project:'渡口',kinds:['scene_illustration','background'] as const,
    prompt:'风', pictures,scene:{nodeText:'夜里'}}});
  await view.get('button[aria-expanded]').trigger('click');
  const message = () => (view.get('textarea[readonly]').element as HTMLTextAreaElement).value;
  expect(message()).not.toContain('referenceAssets');
  const buttons = view.findAll('.pictures button');
  await buttons[2].trigger('click');
  await buttons[0].trigger('click');
  expect(JSON.parse(message().slice(message().indexOf('{'))).referenceAssets).toEqual([
    {assetId:'girl',role:'character'},{assetId:'rain',role:'scene'},
  ]);
  expect(message()).not.toMatch(/私有标题|\.png|legacy/);
  await view.get('select').setValue('background');
  expect(message()).not.toContain('referenceAssets');
  expect(view.findAll('.pictures button')).toHaveLength(2);
  await view.get('.pictures button').trigger('click');
  await view.setProps({scene:{nodeText:'天亮'}});
  expect(message()).not.toContain('referenceAssets');
  view.unmount();
});

it('独立试画仅带画幅和原样描述，恢复项目模式才带回勾选内容', async () => {
  const view = mount(ArtHandoff, {props:{project:'秘密作品', kinds:['background'] as const,
    prompt:'手写名字小明', scene:{nodeText:'未公开原文'}, references:[{assetId:'secret-id',role:'scene'}]}});
  await view.get('.excerpts input').setValue(true);
  await view.get('button[aria-expanded]').trigger('click');
  const preview = () => (view.get('textarea[readonly]').element as HTMLTextAreaElement).value;
  const full = preview();
  for (const item of ['秘密作品','未公开原文','secret-id']) expect(full).toContain(item);
  await view.get('.independent input').setValue(true);
  expect(preview()).toContain('手写名字小明');
  expect(preview()).not.toMatch(/秘密作品|未公开原文|secret-id|work art/);
  await view.get('.independent input').setValue(false);
  expect(preview()).toBe(full);
  view.unmount();
});

it('场景交接只使用勾选且改写过的片段，切换节点后取消旧核对', async () => {
  const scene = {sceneName:'渡口',sceneConception:'保密构思',nodeText:'原句',nearbyDialogue:['前一幕','原名']};
  const view = mount(ArtHandoff, {props:{ project:'夜渡',kinds:['background'] as const, prompt:'留白', scene }});
  await view.get('button[aria-expanded]').trigger('click');
  const request = () => {
    const message = (view.get('textarea[readonly]').element as HTMLTextAreaElement).value;
    return JSON.parse(message.slice(message.indexOf('{')));
  };
  expect(request()).toEqual({assetType:'background',prompt:'留白'});
  await view.findAll('.excerpts input')[2].setValue(true);
  await view.get('.excerpts textarea').setValue('删去人名');
  expect(scene.nodeText).toBe('原句');
  expect(request()).toEqual({assetType:'background',prompt:'留白',nodeText:'删去人名'});
  await view.findAll('.excerpts input')[4].setValue(true);
  await view.findAll('.excerpts textarea')[1].setValue('化名');
  expect(request().nearbyDialogue).toEqual(['化名']);
  await view.findAll('.excerpts input')[3].setValue(true);
  expect(request().nearbyDialogue).toEqual(['前一幕','化名']);
  const preview = vi.mocked(previewArt);
  preview.mockImplementationOnce(() => new Promise(() => {}));
  await view.findAll('button').find(b => b.text() === 'artProof.check')!.trigger('click');
  const [,job,signal] = preview.mock.calls[0];
  expect(job).toEqual(request());
  await view.setProps({scene:{...scene,nodeText:'下一句'}});
  expect(signal.aborted).toBe(true);
  expect(request()).toEqual({assetType:'background',prompt:'留白'});
  view.unmount();
  preview.mockClear();
});

describe('人物立绘与外部绘图', () => {
  it('展开才查用图，切换旧版取消上一个请求，使用清单键', async () => {
    vi.mocked(findImageReferences).mockImplementation(() => new Promise(() => {}));
    const base = { type: 'character_sprite', characterId: '1', expression: 'default' };
    const view = mount(ProfileSpriteProof, { props: {
      project:'夜渡', character:{id:1, name:'小雨'}, assets:{
        older:{...base, id:'legacy', createdAt:'2026-01-01'},
        newer:{...base, id:'fresh', createdAt:'2026-03-01'},
      },
    } });
    expect(findImageReferences).not.toHaveBeenCalled();
    await view.get('button').trigger('click');
    expect(vi.mocked(findImageReferences).mock.calls[0].slice(0,2)).toEqual(['夜渡','newer']);
    await view.get('[aria-pressed="false"]').trigger('click');
    expect(vi.mocked(findImageReferences).mock.calls[0][3]?.aborted).toBe(true);
    expect(vi.mocked(findImageReferences).mock.calls[1][1]).toBe('older');
    view.unmount();
  });

  it('只在核对时请求已存资料，切换纯文字后旧画面迟到也不能替换新要求', async () => {
    let finish!: (proof: ArtProof) => void;
    const preview = vi.mocked(previewArt);
    preview.mockImplementationOnce(() => new Promise(resolve => {finish = resolve;}));
    const view = mount(ArtHandoff, {props: {project:'夜渡', kinds:['character_sprite'] as const,
      prompt:'披肩', characterIds:['1'], references:[{assetId:'face',role:'character'}]}});
    expect(preview).not.toHaveBeenCalled();
    const check = () => view.findAll('button').find(b => b.text() === 'artProof.check')!.trigger('click');
    await check();
    const [project, request, signal] = preview.mock.calls[0];
    expect([project, request.referenceAssets]).toEqual(['夜渡', [{assetId:'face',role:'character'}]]);
    await view.get('input[type=checkbox]').setValue(true);
    expect(signal.aborted).toBe(true);
    const result: ArtProof = {prompt:'最终要求', characters:[{name:'灯',id:'1',hasProfile:true}],
      size:'1024x1536',styleText:'干笔飞白',references:[],omittedReferences:['face'],imagesAttached:false,status:'brief_only'};
    preview.mockResolvedValueOnce(result);
    await check();
    await view.get('[aria-expanded]').trigger('click');
    const message=(view.get('textarea').element as HTMLTextAreaElement).value;
    expect(JSON.parse(message.slice(message.indexOf('{')))).toEqual(preview.mock.calls[1][1]);
    expect(preview.mock.calls[1][1]).toEqual({assetType:'character_sprite',prompt:'披肩',characterIds:['1'],useReferences:false});
    finish({...result, styleText:'旧风格'});
    await flushPromises();
    expect(view.text()).toContain('干笔飞白');
    expect(view.text()).not.toContain('旧风格');
    const download = () => view.findAll('button').find(b => b.text() === 'artProof.package')!.trigger('click');
    expect(fetchArtPackage).not.toHaveBeenCalled();
    vi.mocked(fetchArtPackage).mockResolvedValueOnce(null);
    await download();
    await flushPromises();
    expect(view.text()).toContain('artProof.changed');
    expect(downloadBlob).not.toHaveBeenCalled();
    const zip = new Blob(['example']);
    vi.mocked(fetchArtPackage).mockResolvedValueOnce(zip);
    await download();
    await flushPromises();
    expect(downloadBlob).toHaveBeenCalledWith(zip,'SparkArc.art.zip');
    let deliver!: (file:Blob)=>void;
    vi.mocked(fetchArtPackage).mockImplementationOnce(()=>new Promise(resolve=>{deliver=resolve;}));
    await download();
    await view.setProps({project:'另外一部'});
    deliver(zip);
    await flushPromises();
    expect(downloadBlob).toHaveBeenCalledTimes(1);
    expect(view.text()).not.toContain('干笔飞白');
    view.unmount();
  });

  it('立绘包只带当前人物尚缺的候选号，勾选变化取消旧下载',async()=>{
    const view=mount(SpriteBrief,{props:{project:'夜渡',missing:[{id:'0',name:'灯'},{id:'2',name:'青'}]}});
    await view.get('button').trigger('click');
    await view.get('select').setValue('3');
    const slots=view.findAll('button[aria-pressed]');
    await slots[0].trigger('click');
    vi.mocked(previewArt).mockResolvedValueOnce({prompt:'披肩',characters:[],styleText:'纸本',size:'1024x1536',
      references:[],omittedReferences:[],imagesAttached:false,status:'brief_only'});
    const click=async(key:string)=>{
      await view.findAll('button').find(b=>b.text()===key)!.trigger('click');
      await flushPromises();
    };
    await click('artProof.check');
    expect(view.text()).toContain('sprite-0-02.png');
    expect(view.text()).not.toContain('sprite-2-01.png');
    const zip=new Blob(['zip']);
    vi.mocked(fetchArtPackage).mockResolvedValueOnce(zip);
    await click('artProof.package');
    expect(vi.mocked(fetchArtPackage).mock.lastCall?.[5]).toEqual(['sprite-0-02.png','sprite-0-03.png']);
    expect(downloadBlob).toHaveBeenLastCalledWith(zip,'sprite-0-02-03.art.zip');
    let finish!: (file:Blob)=>void;
    vi.mocked(fetchArtPackage).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));
    await click('artProof.package');
    await slots[1].trigger('click');
    expect(vi.mocked(fetchArtPackage).mock.lastCall?.[3].aborted).toBe(true);
    vi.mocked(downloadBlob).mockClear();
    const old=new Blob(['old']);
    finish(old);
    await flushPromises();
    expect(downloadBlob).not.toHaveBeenCalled();
    view.unmount();
  });

  it('有参考图时先显示缩略图，确认下载时沿用同序指纹',async()=>{
    const view=mount(ArtHandoff,{props:{project:'夜渡',kinds:['background'] as const,prompt:'渡口'}});
    vi.mocked(previewArt).mockResolvedValueOnce({prompt:'渡口',characters:[],styleText:'纸本',size:'1536x1024',
      references:[{assetId:'ink',role:'style'}],omittedReferences:[],imagesAttached:false,status:'brief_only'});
    const click=async(key:string)=>{
      await view.findAll('button').find(button=>button.text()===key)!.trigger('click');
      await flushPromises();
    };
    await click('artProof.check');
    vi.mocked(fetchArtPackage).mockResolvedValueOnce([{digest:'image-version',png:'abcd'}]);
    await click('artProof.sheet');
    expect(view.get('img').attributes('src')).toBe('data:image/png;base64,abcd');
    vi.mocked(fetchArtPackage).mockResolvedValueOnce(null);
    await click('artProof.package');
    expect(vi.mocked(fetchArtPackage).mock.lastCall?.[4]).toEqual(['image-version']);
    expect(view.find('img').exists()).toBe(false);
    view.unmount();
  });

  it('用途冲突可以回到对应参考图，取消勾选后旧核对失效', async () => {
    const view = mount(ArtHandoff,{attachTo:document.body,props:{project:'夜渡',kinds:['background'] as const,
      prompt:'河流', pictures:[{assetId:'ink',title:'墨',role:'scene',thumbnail:'/ink.png'}]}});
    vi.mocked(previewArt).mockResolvedValueOnce({prompt:'河流',characters:[],styleText:'纸本',size:'1536x1024',
      references:[{assetId:'ink',role:'style'}],omittedReferences:[],imagesAttached:false,status:'brief_only',
      roleChanges:[{assetId:'ink',requested:'scene',actual:'style'}]});
    const pick = view.get('.pictures button');
    await pick.trigger('click');
    await view.findAll('button').find(button=>button.text()==='artProof.check')!.trigger('click');
    await flushPromises();
    expect(view.text()).toContain('artProof.changedRole');
    await view.get('aside button').trigger('click');
    expect(document.activeElement).toBe(pick.element);
    await pick.trigger('click');
    expect(view.text()).not.toContain('artProof.changedRole');
    view.unmount();
  });

  it('场景委托只给整镜带入角色，不向空背景附带人物', async () => {
    const view = mount(ArtHandoff, { props: {project:'夜渡', kinds:['background','scene_illustration'] as const,
      prompt:' 雨夜 ', characterIds:['7','7']} });
    await view.get('[aria-expanded]').trigger('click');
    const preview = () => (view.get('textarea').element as HTMLTextAreaElement).value;
    const input = () => JSON.parse(preview().slice(preview().indexOf('{')));
    expect(input()).toEqual({assetType:'background',prompt:'雨夜'});
    await view.get('select').setValue('scene_illustration');
    expect(input().characterIds).toEqual(['7']);
    await view.setProps({project:'长街', prompt:''});
    expect(view.find('textarea').exists()).toBe(false);
    expect(view.get('button').attributes('disabled')).toBeDefined();
  });
});
