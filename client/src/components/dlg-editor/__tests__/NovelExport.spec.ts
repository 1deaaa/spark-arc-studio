import { mount, flushPromises } from '@vue/test-utils';
import { beforeEach, expect, it, vi } from 'vitest';
import { UiDropdown } from '@/components/controls';
import NovelExport from '../NovelExport.vue';

const mocks = vi.hoisted(() => ({
  archive: vi.fn(), submit: vi.fn(), save: vi.fn(), notify: vi.fn(), revision: vi.fn(),
}));
vi.mock('@/services/storyService', () => ({
  NOVEL_SUBMISSION_PLATFORMS: ['fanqie'],
  downloadNovelArchive: mocks.archive, downloadNovelSubmissionExport: mocks.submit,
}));
vi.mock('../../stores/sceneStore', () => ({
  useSceneStore: () => ({ currentFilePath: '第一章.md', flushStorySave: mocks.save, savedStoryRevision: mocks.revision }),
}));
vi.mock('@/eventBus', () => ({ default: { emit: mocks.notify } }));
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));

beforeEach(() => {
  vi.resetAllMocks();
  mocks.save.mockResolvedValue(true);
  mocks.revision.mockReturnValue('v1');
});

it.each(['archive', 'fanqie'])('保存失败或有更新草稿时阻止导出 %s', async key => {
  const view = mount(NovelExport, { props: { project: '作品' } });
  const menu = view.getComponent(UiDropdown);
  mocks.save.mockResolvedValueOnce(false);
  menu.vm.$emit('select', key);
  await flushPromises();
  mocks.revision.mockReturnValueOnce('');
  menu.vm.$emit('select', key);
  await flushPromises();
  expect(mocks.archive).not.toHaveBeenCalled();
  expect(mocks.submit).not.toHaveBeenCalled();
  expect(mocks.notify).toHaveBeenCalledTimes(2);
  menu.vm.$emit('select', key);
  await flushPromises();
  expect(key === 'archive' ? mocks.archive : mocks.submit).toHaveBeenCalledTimes(1);
  view.unmount();
});

it('请求期间切换项目会取消下载，不提示成功', async () => {
  const view = mount(NovelExport, { props: { project: '甲', compact: true } });
  let complete!: () => void;
  mocks.archive.mockReturnValue(new Promise<void>(resolve => { complete = resolve; }));
  view.getComponent(UiDropdown).vm.$emit('select', 'archive');
  await flushPromises();
  const signal = mocks.archive.mock.calls[0][1];
  await view.setProps({ project: '乙' });
  expect(signal.aborted).toBe(true);
  complete();
  await flushPromises();
  expect(mocks.notify).not.toHaveBeenCalled();
  view.unmount();
});
