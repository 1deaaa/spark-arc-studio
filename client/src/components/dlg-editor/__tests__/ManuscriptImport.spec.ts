import { flushPromises, mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import { h, type Slots } from 'vue';
import ManuscriptImport from '../ManuscriptImport.vue';

const mocks = vi.hoisted(() => ({ request: vi.fn(), refresh: vi.fn(), recut: vi.fn(), restore: vi.fn() }));
vi.mock('@/services/manuscript', () => ({
  manuscriptRequest: mocks.request, recutChapters: mocks.recut, restoreArchive: mocks.restore,
}));
vi.mock('@/components/stores/fileStore', () => ({
  flattenFileTree: () => ['a', 'b'].map(unit_id => ({ unit_id, path: unit_id + '.md', format: 'novel' })),
  useFileStore: () => ({ loadFileTree: mocks.refresh, confirmedTree: { format: 'novel', project: 'demo' } }),
}));
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));
vi.mock('@/components/controls', () => ({
  UiModal: (props: { show?: boolean }, { slots }: { slots: Slots }) => props.show ? slots.default?.() : null,
  UiCard: (_: unknown, { slots }: { slots: Slots }) => h('div', [slots.default?.(), slots.footer?.()]),
  UiSpace: 'div',
  UiButton: 'button',
}));

it('重新排列需要重新预览，重复稿件无法确认，切换项目后清空文件', async () => {
  const view = mount(ManuscriptImport, { props: { project: 'demo' } });
  const result = { approval: 'a', encoding: 'utf-8', chapters: [{ start: 1 }, { start: 5 }] };
  mocks.request.mockResolvedValueOnce(result).mockResolvedValueOnce({ ...result, approval: 'b', chapters: [...result.chapters].reverse() })
    .mockResolvedValueOnce({ ...result, committed: true }).mockResolvedValueOnce({ ...result, duplicate: true });
  const buttons = () => view.findAll('button').filter(button => button.text().startsWith('manuscript.'));
  await buttons()[0].trigger('click');
  const input = view.get('input[type=file]');
  const file = new File(['序言'], '文稿.md');
  Object.defineProperty(input.element, 'files', { value: [file] });
  await input.trigger('change');
  await buttons()[2].trigger('click');
  await flushPromises();
  expect(buttons()[3].attributes('disabled')).toBeUndefined();
  await view.findAll('input')[2].setValue('5,1');
  expect(buttons()[3].attributes('disabled')).toBeDefined();
  await buttons()[2].trigger('click');
  await flushPromises();
  expect(mocks.request.mock.calls[1][2].order).toEqual([5, 1]);
  await buttons()[3].trigger('click');
  await flushPromises();
  expect(mocks.request).toHaveBeenLastCalledWith('demo', file, { encoding: 'auto', starts: [1, 5], order: [5, 1] }, 'b');
  expect(mocks.refresh).toHaveBeenCalledWith('demo', 'novel');
  await buttons()[2].trigger('click');
  await flushPromises();
  expect(buttons()[3].attributes('disabled')).toBeDefined();
  await view.setProps({ project: 'other' });
  await buttons()[0].trigger('click');
  expect(buttons()[2].attributes('disabled')).toBeDefined();
});

it('恢复预览区分旧存档，切换 ZIP 后撤销确认，已恢复的卷不可重复发布', async () => {
  const view = mount(ManuscriptImport, { props: { project: 'demo', dialogOnly: true } });
  view.vm.open();
  await flushPromises();
  await view.get('select').setValue('archive');
  const file = view.get('input[type=file]');
  const choose = async (name: string) => {
    const archive = new File(['zip'], name);
    Object.defineProperty(file.element, 'files', { value: [archive], configurable: true });
    await file.trigger('change');
    return archive;
  };
  const button = (key: string) => view.findAll('button').find(b => b.text() === 'manuscript.' + key)!;
  const base = { chapters: 2, originals: 1, identified: 0, linked: 0, titles: ['夜', '岸'], approval: 'a' };
  mocks.restore.mockResolvedValueOnce(base).mockResolvedValueOnce({ ...base, approval: 'b', identified: 2 })
    .mockResolvedValueOnce({ ...base, committed: true });
  await choose('old.zip');
  await button('preview').trigger('click');
  await flushPromises();
  expect(view.text()).toContain('manuscript.legacy');
  expect(button('publish').attributes('disabled')).toBeUndefined();
  const current = await choose('new.zip');
  expect(button('publish').attributes('disabled')).toBeDefined();
  await button('preview').trigger('click');
  await flushPromises();
  expect(view.text()).not.toContain('manuscript.legacy');
  await button('publish').trigger('click');
  await flushPromises();
  expect(mocks.restore).toHaveBeenLastCalledWith('demo', current, 'b');
  expect(button('publish').attributes('disabled')).toBeDefined();
  view.unmount();
});

it('按勾选顺序合章、点击正文拆章，确认只使用最后一版预览', async () => {
  const view = mount(ManuscriptImport, { props: { project: 'demo', dialogOnly: true } });
  view.vm.open();
  await flushPromises();
  await view.get('select').setValue('saved');
  const entries = view.findAll('input[type=checkbox]');
  await entries[1].setValue(true);
  await entries[0].setValue(true);
  const button = (key: string) => view.findAll('button').find(b => b.text() === 'manuscript.' + key)!;
  const merged = { approval: 'one', chapters: [{ start: 1, end: 3, preview: '夜\n雨\n海' }] };
  const split = { approval: 'two', chapters: [
    { start: 1, end: 1, preview: '夜' }, { start: 2, end: 3, preview: '雨\n海' },
  ] };
  mocks.recut.mockResolvedValueOnce(merged).mockResolvedValueOnce(split)
    .mockResolvedValueOnce({ ...split, committed: true });
  await button('merge').trigger('click');
  await flushPromises();
  expect(mocks.recut).toHaveBeenCalledWith('demo', { units: ['b', 'a'], starts: [1], order: [1] }, undefined);
  await view.findAll('button').find(b => b.text().includes('雨'))!.trigger('click');
  await flushPromises();
  await button('publish').trigger('click');
  await flushPromises();
  expect(mocks.recut).toHaveBeenLastCalledWith('demo', { units: ['b', 'a'], starts: [1, 2], order: [1, 2] }, 'two');
  expect(button('publish').attributes('disabled')).toBeDefined();
  view.unmount();
});

it('移动菜单打开导入后可逐章调整顺序，旧确认失效且新预览带上原行号', async () => {
  const view = mount(ManuscriptImport, { props: { project: 'demo', dialogOnly: true } });
  expect(view.find('button').exists()).toBe(false);
  view.vm.open();
  await flushPromises();
  const source = new File(['序言\n正文'], '样书.txt');
  const input = view.get('input[type=file]');
  Object.defineProperty(input.element, 'files', { value: [source] });
  await input.trigger('change');
  const chapters = [{ start: 1, title: '序言' }, { start: 2, title: '正文' }];
  mocks.request.mockResolvedValueOnce({ approval: 'first', chapters });
  const button = (key: string) => view.findAll('button').find(b => b.text() === 'manuscript.' + key)!;
  await button('preview').trigger('click');
  await flushPromises();
  await view.findAll('[aria-label="manuscript.down"]')[0].trigger('click');
  const labels = view.findAll('summary').map(summary => summary.text());
  expect(labels.find(label => /序言|正文/.test(label))).toContain('正文');
  expect(button('import').attributes('disabled')).toBeDefined();
  mocks.request.mockResolvedValueOnce({ approval: 'second', chapters: [{ start: 2 }, { start: 1 }] });
  await button('preview').trigger('click');
  await flushPromises();
  expect(mocks.request).toHaveBeenLastCalledWith('demo', source, { encoding: 'auto', starts: [1, 2], order: [2, 1] }, undefined);
  expect(button('import').attributes('disabled')).toBeUndefined();
  view.unmount();
});
