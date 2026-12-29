import { mount } from '@vue/test-utils';
import { beforeEach, expect, it, vi } from 'vitest';
import { encodeCard, readCard } from '@/services/playtestCard';
import { encodeLineLocator, encodeLocator } from '@/services/playtestLocator';
import PlaytestLocator from '../PlaytestLocator.vue';

const options = ['回头', '上船'].map(optn => ({ optn, dia: [], __oid: optn }));
const lines = [{ txt: '走吗？', opt: options, chr: '南星' }, { txt: '起雾了', chr: '南星' }];
const scene = { scene: '港口', dia: lines };
const store = { scriptData: [scene], selectScene: vi.fn(), selectOption: vi.fn(), selectDialogue: vi.fn() };
vi.mock('@/components/stores/sceneStore', () => ({ useSceneStore: () => store }));
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));

beforeEach(()=>{vi.clearAllMocks();});

it('搬场后由作者展开查找并选回原选项',async()=>{
  const wrapper=mount(PlaytestLocator);
  const stories=[{scene_name:'旧港',dlg:lines}];
  await wrapper.get('textarea').setValue(encodeLineLocator(stories,{sceneIndex:0,dialogueIndex:0,branch:[]},'',1));
  const fold=wrapper.findAll('details details').find(item=>item.text().includes('playtest.findMoved'))!;
  (fold.element as HTMLDetailsElement).open=true;
  await fold.trigger('toggle');
  expect(wrapper.text()).toContain('港口');
  expect(store.selectScene).not.toHaveBeenCalled();
  await wrapper.get('button').trigger('click');
  expect(store.selectOption).toHaveBeenCalledWith(options[1],lines[0]);
  wrapper.unmount();
});

it('改句只展示相同分支条件的对照，作者确认后才打开选项',async()=>{
  const stories = [{scene_name:scene.scene, dlg:[{...lines[0],txt:'走吧？'}]}];
  const point = {sceneIndex:0,dialogueIndex:0,branch:[]};
  const wrapper=mount(PlaytestLocator);
  const input=wrapper.get('textarea');
  await input.setValue(encodeLineLocator(stories,point,'旧台词',1));
  expect(wrapper.find('button').exists()).toBe(false);
  const fold=wrapper.get('details details');
  (fold.element as HTMLDetailsElement).open=true;
  await fold.trigger('toggle');
  expect(wrapper.get('del').text()).toBe('吧');
  expect(wrapper.get('ins').text()).toBe('吗');
  expect(store.selectScene).not.toHaveBeenCalled();
  const search=wrapper.get('input');
  await search.setValue('不相干');
  expect(wrapper.find('button').exists()).toBe(false);
  await search.setValue('起雾');
  await wrapper.get('button').trigger('click');
  expect(store.selectOption).toHaveBeenCalledWith(options[1],lines[0]);
  expect(store.selectDialogue).not.toHaveBeenCalled();
  wrapper.unmount();
});

it('汇合后的反馈可回到玩家选过的选项，粘贴只预览，点击才定位', async () => {
  const stories = [{ scene_name: scene.scene, dlg: lines }];
  const start = { sceneIndex: 0, dialogueIndex: 0, branch: [] };
  const card = readCard(encodeCard('a', { ...start, dialogueIndex: 1 }, 'logic', '船在哪里', '起雾了',
    { start, steps: [1] }), 'a', stories);
  if (!card || card === 'mismatch') throw Error('card');
  const wrapper = mount(PlaytestLocator);
  const reference = encodeLocator(stories, card, 0);
  await wrapper.get('textarea').setValue(reference);
  expect(wrapper.text()).toContain('上船');
  expect(store.selectScene).not.toHaveBeenCalled();
  await wrapper.get('button').trigger('click');
  expect(store.selectOption).toHaveBeenCalledWith(options[1], lines[0]);
  expect(wrapper.emitted('located')).toHaveLength(1);
  await wrapper.get('textarea').setValue(JSON.stringify({ ...JSON.parse(reference), via: 2 }));
  expect(wrapper.find('button').exists()).toBe(false);
  await wrapper.get('textarea').setValue(encodeLocator(stories, card));
  await wrapper.get('button').trigger('click');
  expect(store.selectDialogue).toHaveBeenCalledWith(lines[1], null);
  wrapper.unmount();
});
