import { flushPromises, mount } from '@vue/test-utils';
import { createI18n } from 'vue-i18n';
import { nextTick, reactive } from 'vue';
import { afterEach, expect, it, vi } from 'vitest';
import zhCN from '@/i18n/locales/zh-CN';
import Overlay from '../DirectorAutoWriteOverlay.vue';

const project = reactive({ currentProject: '潮汐' });
const start = vi.fn().mockResolvedValue({ success: false, error: '后台不可用' });
const store = reactive({ currentTask: null as null | Record<string, unknown>, startManualWrite: start });
const request = vi.fn();
vi.mock('@/components/stores/projectStore', () => ({ useProjectStore: () => project }));
vi.mock('@/services/apiClient', () => ({ fetchWithAuth: (...args: unknown[]) => request(...args) }));
vi.mock('@/components/stores/directorAutoWriteStore', async importOriginal => ({
  ...await importOriginal<typeof import('@/components/stores/directorAutoWriteStore')>(),
  useDirectorAutoWriteStore: () => store,
}));

function panel() {
  const i18n = createI18n({ legacy: false, locale: 'zh-CN', messages: { 'zh-CN': zhCN } });
  const wrapper = mount(Overlay, {
    global: { plugins: [i18n], stubs: { SparkLoaderAnimation: true, SparkSegment: true } },
  });
  const button = (name: string) => wrapper.findAll('button').find(b => b.text() === name)!;
  return { wrapper, button };
}

afterEach(() => {
  project.currentProject = '潮汐';
  store.currentTask = null;
  vi.clearAllMocks();
});

it('按场恢复时先列出会覆盖的文件，切换项目后清空旧起点与审稿选项', async () => {
  const plan = {
    status: 'interrupted', availableResumeChapterIndex: 0, availableResumeSceneIndex: 1,
    savedScenes: [{ chapterIndex: 0, sceneIndex: 0, filename: '开头.arc', chars: 321, revision: 'b'.repeat(64) }],
    sceneFiles: ['开头.arc', '渡口.arc', '航行.arc'].map((filename, sceneIndex) =>
      ({ chapterIndex: 0, sceneIndex, filename, exists: sceneIndex < 2 })),
  };
  request.mockResolvedValueOnce(Response.json(plan)).mockResolvedValueOnce(Response.json({
    status: 'idle', sceneFiles: [{ chapterIndex: 0, sceneIndex: 0, filename: '雨.arc', exists: false }],
  }));
  const { wrapper, button } = panel();
  await wrapper.vm.openSetup();
  await nextTick();
  expect(wrapper.text()).toContain('321');
  await wrapper.get('input[type="checkbox"]').setValue(true);
  await button('从第 1 章第 2 场继续').trigger('click');
  expect(start).not.toHaveBeenCalled();
  expect(wrapper.text()).toContain('将覆盖 1 个已有场景');
  await button('确认覆盖并开始').trigger('click');
  expect(start).toHaveBeenCalledWith('潮汐', expect.objectContaining({ startSceneIndex: 1, autoReview: true }));
  project.currentProject = '夜雨';
  await nextTick();
  await wrapper.vm.openSetup();
  await nextTick();
  expect(wrapper.text()).not.toContain('开头.arc');
  await button('开始自动撰写').trigger('click');
  expect(start).toHaveBeenLastCalledWith('夜雨', expect.objectContaining({ startSceneIndex: 0, autoReview: false }));
  wrapper.unmount();
});

it('刷新后继续下一章沿用该轮的审稿选项，启动失败保留原因', async () => {
  store.currentTask = { projectName: '潮汐', snapshot: {
    status: 'chapter_paused', nextChapterIndex: 2, mode: 'chapter_by_chapter', autoReviewEnabled: true,
  } };
  const { wrapper, button } = panel();
  await button('继续下一章').trigger('click');
  await flushPromises();
  expect(start).toHaveBeenCalledWith('潮汐', expect.objectContaining({ startChapterIndex: 2, autoReview: true }));
  expect(wrapper.text()).toContain('后台不可用');
  wrapper.unmount();
});

it('中段缺稿与回执变化会拦下快捷启动，核对清单只切换起点',async()=>{
  request.mockResolvedValueOnce(Response.json({
    status:'interrupted',availableResumeChapterIndex:0,availableResumeSceneIndex:3,
    sceneFiles:['verified','missing','changed','pending'].map((recovery,sceneIndex)=>({
      chapterIndex:0,sceneIndex,recovery,filename:'稿件'+sceneIndex+'.arc',exists:sceneIndex%2===0,
    })),
  }));
  const {wrapper,button}=panel();
  await wrapper.vm.openSetup();
  await nextTick();
  expect(wrapper.text()).toContain('已有稿件 2 / 4');
  expect(wrapper.text()).toContain('版本有变化');
  await button('从第 1 章第 4 场继续').trigger('click');
  await button('将起点移到这里').trigger('click');
  expect(start).not.toHaveBeenCalled();
  expect(wrapper.text()).toContain('将覆盖 1 个已有场景');
  wrapper.unmount();
});
