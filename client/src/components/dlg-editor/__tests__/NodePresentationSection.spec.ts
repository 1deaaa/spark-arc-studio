import { flushPromises, mount } from '@vue/test-utils';
import { reactive } from 'vue';
import { beforeEach, expect, it, vi } from 'vitest';
import NodePresentationSection from '../NodePresentationSection.vue';

const mocks = vi.hoisted(() => ({ upload:vi.fn(), update:vi.fn(), save:vi.fn(), emit:vi.fn(), catalog:vi.fn(), models:vi.fn() }));
const project = reactive({ currentProject:'灯塔' });
const scene = reactive({
  workspaceMode:'script', currentScene:{scene:'门'}, currentFilePath:'塔.arc',
  currentNode:{id:1,chr:'青',txt:'开门'}, selectionType:'dialogue',
  _currentStoryIdentity:()=>({key:project.currentProject}), updateCurrentDialogue:mocks.update, flushStorySave:mocks.save,
});
vi.mock('@/components/stores/sceneStore',()=>({useSceneStore:()=>scene}));
vi.mock('@/components/stores/projectStore',()=>({useProjectStore:()=>project}));
vi.mock('@/components/stores/characterStore',()=>({useCharacterStore:()=>({list:[]})}));
vi.mock('@/eventBus',()=>({default:{emit:mocks.emit,on:vi.fn(),off:vi.fn()}}));
vi.mock('@/utils/streamingRuntime',()=>({createStreamingTask:vi.fn(),isAbortLikeError:vi.fn()}));
vi.mock('@/services/presentationService',()=>({
  fetchPresentationManifest:mocks.catalog, fetchPresentationImageModels:mocks.models,
  uploadPresentationBackground:mocks.upload, getPresentationErrorMessage:(_:unknown,message:string)=>message,
}));
vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));
vi.mock('@/components/controls',()=>({
  UiCollapse:'section', UiCollapseItem:'section', UiSelect:'span', UiInput:'textarea',
  UiButton:'button', UiIcon:'span', UiSpace:'div', UiText:'span',
}));
vi.mock('../FrameCrop.vue',()=>({default:'span'}));
vi.mock('../DialogueImages.vue',()=>({default:'span'}));
vi.mock('../../share/SparkTag.vue',()=>({default:'span'}));

beforeEach(()=>{
  vi.clearAllMocks();
  mocks.catalog.mockResolvedValue({});
  mocks.models.mockResolvedValue({models:[{platform_id:1,model_id:2,model_name:'sample'}]});
  project.currentProject='灯塔';
  scene.currentNode={id:1,chr:'青',txt:'开门'};
});

it('手动配图不加载模型，展开构思再加载且收起后保留',async()=>{
  const view=mount(NodePresentationSection);
  await flushPromises();
  expect(mocks.models).not.toHaveBeenCalled();
  expect(view.text()).not.toContain('nodeEditor.presentation.imageModelLabel');
  const panel=view.get('details');
  for(const open of [true,false,true]){
    panel.element.open=open;
    await panel.trigger('toggle');
    await flushPromises();
    expect(panel.text()).toContain('nodeEditor.presentation.conceptionLabel');
  }
  expect(mocks.models).toHaveBeenCalledOnce();
  expect(mocks.save).not.toHaveBeenCalled();
  view.unmount();
});

it('重开插图库取回新图，找场景并看清图片后才可绑定，不重新上传',async()=>{
  const settings={visualIllustration:{effectiveEnabled:true}};
  const assets=Object.fromEntries(Array.from({length:8},(_,i)=>['image'+i,{
    id:'old'+i,type:'scene_illustration',path:'img/'+i+'.png',title:'画'+i,sceneName:i===6?'塔顶':'走廊',
  }]));
  mocks.catalog.mockResolvedValueOnce({settings,manifest:{assets:{}}}).mockResolvedValue({settings,manifest:{assets}});
  mocks.save.mockResolvedValueOnce(true);
  const view=mount(NodePresentationSection);
  await flushPromises();
  const panel=view.get('details');
  panel.element.open=true;
  await panel.trigger('toggle');
  await flushPromises();
  await panel.get('input[type=search]').setValue('塔顶');
  expect(panel.findAll('button')).toHaveLength(1);
  await panel.get('button').trigger('click');
  expect(mocks.update).not.toHaveBeenCalled();
  expect(panel.text()).not.toContain('plates.apply');
  await panel.get('figure img').trigger('load');
  expect(panel.text()).toContain('开门');
  await panel.get('figure button').trigger('click');
  await flushPromises();
  expect(mocks.update).toHaveBeenCalledWith(expect.objectContaining({presentation:{illustration:'image6'}}));
  expect(mocks.save).toHaveBeenCalledOnce();
  expect(mocks.upload).not.toHaveBeenCalled();
  expect(mocks.models).not.toHaveBeenCalled();
  view.unmount();
});

async function startUpload() {
  let complete!:(value:unknown)=>void;
  mocks.upload.mockReturnValueOnce(new Promise(resolve=>{complete=resolve;}));
  const view=mount(NodePresentationSection);
  const file=view.get('input[type=file]');
  Object.defineProperty(file.element,'files',{value:[new File(['x'],'night.png')]});
  await file.trigger('change');
  expect(mocks.upload).toHaveBeenCalledOnce();
  return { view,finish:async()=>{
    complete({asset:{id:'night'},manifest:{assets:{}}});
    await flushPromises();
  }};
}

it.each(['project','line','return','text'])('上传中切换或修改现场不绑定过期图片 · %s',async action=>{
  const {view,finish}=await startUpload();
  const original=scene.currentNode;
  if(action==='project') project.currentProject='另一部';
  if(action==='line' || action==='return') scene.currentNode={...original};
  if(action==='return') scene.currentNode=original;
  if(action==='text') scene.currentNode.txt='关门';
  await finish();
  expect(mocks.update).not.toHaveBeenCalled();
  expect(mocks.save).not.toHaveBeenCalled();
  expect(mocks.emit).toHaveBeenCalledWith('toast',expect.objectContaining({type:'warning'}));
  expect(mocks.emit).not.toHaveBeenCalledWith('presentation-manifest-updated',expect.anything());
  view.unmount();
});

it.each([true,false])('绑定成功提示以实际保存为准 · %s',async success=>{
  mocks.save.mockResolvedValueOnce(success);
  const {view,finish}=await startUpload();
  await finish();
  expect(mocks.update).toHaveBeenCalledWith(expect.objectContaining({presentation:{bg:'night'}}));
  expect(mocks.emit.mock.calls.filter(([key])=>key==='toast').map(([,toast])=>toast.type))
    .toEqual([success?'success':'warning']);
  view.unmount();
});
