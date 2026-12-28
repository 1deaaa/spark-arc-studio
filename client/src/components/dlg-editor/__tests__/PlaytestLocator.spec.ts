import { mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import { encodeCard, readCard } from '@/services/playtestCard';
import { encodeLocator } from '@/services/playtestLocator';
import PlaytestLocator from '../PlaytestLocator.vue';

const options = ['回头', '上船'].map(optn => ({ optn, dia: [], __oid: optn }));
const lines = [{ txt: '走吗？', opt: options, chr: '南星' }, { txt: '起雾了', chr: '南星' }];
const scene = { scene: '港口', dia: lines };
const store = { scriptData: [scene], selectScene: vi.fn(), selectOption: vi.fn(), selectDialogue: vi.fn() };
vi.mock('@/components/stores/sceneStore', () => ({ useSceneStore: () => store }));
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));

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
