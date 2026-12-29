import { flushPromises, mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import ProjectTransfer from '../ProjectTransfer.vue';

const api = vi.hoisted(() => ({
  rehearse: vi.fn(), preview: vi.fn(), create: vi.fn(), select: vi.fn(), load: vi.fn(),
}));
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));
vi.mock('@/components/stores/projectStore', () => ({
  useProjectStore: () => ({ loadProjects: api.load, setCurrentProject: api.select }),
}));
vi.mock('@/services/projectService', () => ({
  rehearseProjectCopy: api.rehearse, previewProjectFromSpark: api.preview, importProjectFromSpark: api.create,
  ProjectPackageError: class extends Error {},
}));
vi.mock('@/components/controls', () => ({
  UiModal: { template: '<div><slot /></div>' },
  UiCard: { template: '<section><slot /></section>' },
  UiButton: { template: '<button><slot /></button>' },
}));

it('核对旧工程和重名提示，取消不创建，确认后只打开新项目', async () => {
  const view = mount(ProjectTransfer);
  const picker = view.get('input');
  const file = new File(['demo'], '副本.spark');
  const plan = { name: '副本_1', conflict: true, indexed: false, counts: { scripts: 1 }, bytes: 5 };
  api.preview.mockResolvedValue(plan);
  api.create.mockResolvedValue({ projectName: plan.name });
  Object.defineProperty(picker.element, 'files', { value: [file] });
  await picker.trigger('change');
  await flushPromises();
  expect(view.text()).toContain('workCopy.legacy');
  expect(view.text()).toContain('workCopy.conflict');
  api.rehearse.mockResolvedValue({files:1,identities:0,indexed:false,bytes:5});
  await view.get('details button').trigger('click');
  await flushPromises();
  expect(api.rehearse).toHaveBeenCalledWith(file, plan);
  expect(view.text()).toContain('workCopy.verified');
  expect(api.select).not.toHaveBeenCalled();
  await view.findAll('footer button')[0].trigger('click');
  expect(api.create).not.toHaveBeenCalled();
  await picker.trigger('change');
  await flushPromises();
  expect(view.text()).not.toContain('workCopy.verified');
  await view.findAll('footer button')[1].trigger('click');
  await flushPromises();
  expect(api.create).toHaveBeenCalledWith(file, plan);
  expect(api.select).toHaveBeenCalledWith(plan.name);
  view.unmount();
});
