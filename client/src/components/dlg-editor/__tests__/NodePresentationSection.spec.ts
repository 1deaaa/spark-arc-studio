import { flushPromises, mount } from '@vue/test-utils';
import { reactive } from 'vue';
import { beforeEach, expect, it, vi } from 'vitest';
import NodePresentationSection from '../NodePresentationSection.vue';

const mocks = vi.hoisted(() => ({ upload:vi.fn(), update:vi.fn(), save:vi.fn(), emit:vi.fn() }));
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
  fetchPresentationManifest:async()=>({}), fetchPresentationImageModels:async()=>({models:[]}),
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
  project.currentProject='灯塔';
  scene.currentNode={id:1,chr:'青',txt:'开门'};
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
