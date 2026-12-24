import { mount } from '@vue/test-utils';
import { createPinia } from 'pinia';
import { reactive, nextTick } from 'vue';
import { UiSelect } from '@/components/controls';
import { expect, it, vi } from 'vitest';
import { parseArc, serializeToArc } from '@/services/arcParser';
import { parseActionJson, type ActionUpdate } from '@/services/dialogueActions';
import { illustrationPromptChange, updateCues } from '@/services/dialogueCues';
import ActEditor from '../ActEditor.vue';

vi.mock('vue-i18n', async () => ({
  ...await vi.importActual<typeof import('vue-i18n')>('vue-i18n'), useI18n: () => ({ t: (key: string) => key }),
}));

const sound = '1'.repeat(32);
const camera = '2'.repeat(32);

it('按行移动、改名和复制保留原动作引用，新动作独立，重复名称不覆盖', async () => {
  const scenes = reactive(parseArc([
    '# 夜', '[旁白]', '风停了。', '@act sound:wind', '@ref action ' + sound,
    '@act camera:wide,3', '@ref action ' + camera,
  ].join('\n')));
  const node = scenes[0].dia[0];
  const view = mount(ActEditor, { props: { node, onChange: (patch: ActionUpdate) => Object.assign(node, patch) },
    global: { plugins: [createPinia()] } });
  const click = (name: string, index = 0) => view.findAll('[aria-label="actEditor.' + name + '"]')[index].trigger('click');
  const rename = async (index: number, key: string) => {
    view.findAllComponents(UiSelect)[index].vm.$emit('update:value', key);
    await nextTick();
  };
  const read = () => parseArc(serializeToArc(scenes))[0].dia[0];
  await click('down');
  expect(Object.keys(read().act!)).toEqual(['camera', 'sound']);
  await rename(0, 'sound');
  expect(view.get('[role="alert"]').text()).toBe('actEditor.duplicate');
  expect(read().act).toEqual({ camera: ['wide', '3'], sound: 'wind' });
  await rename(0, 'pan');
  expect(read().action_refs).toEqual({ pan: camera, sound });
  await click('copy');
  await rename(1, 'zoom');
  const id = read().action_refs?.zoom;
  expect(id).toMatch(/^[a-f0-9]{32}$/);
  expect(id).not.toBe(camera);
  await click('remove');
  await rename(0, 'pan');
  expect(read().action_refs).toEqual({ pan: id, sound });
  view.unmount();
});

it('JSON 修改参数保留标识，拒绝重复键和隐式删除已有标识', () => {
  const node = { act: { sound: 'wind' }, action_refs: { sound } };
  expect(parseActionJson('{"sound":"rain, wind"}', node)).toEqual({
    update: { act: { sound: ['rain', 'wind'] }, action_refs: { sound } },
  });
  expect(parseActionJson('{"sound":"wind","sound":"rain"}', node)).toEqual({ error: 'duplicate' });
  expect(parseActionJson('{"music":"wind"}', node)).toEqual({ error: 'tracked' });
  expect(parseActionJson('{"sound":{"fx":2}}', node)).toEqual({ error: 'jsonError' });
});

it('旧演出键改值后保留引用，清除再添加时不复用已删除的标识', () => {
  const scenes = parseArc(['# 夜', '[旁白]', '雨。', '@show illustration_prompt:原图',
    '@ref show ' + camera, '@show bg:night', '@ref show ' + sound].join('\n'));
  const node = scenes[0].dia[0];
  Object.assign(node, updateCues(node, illustrationPromptChange('雨夜')));
  Object.assign(node, updateCues(node, { bg: null }));
  Object.assign(node, updateCues(node, { bg: 'dawn' }));
  const saved = parseArc(serializeToArc(scenes))[0].dia[0];
  expect(saved.presentation).toEqual({ img: '雨夜', bg: 'dawn' });
  expect(saved.show_refs).toEqual({ img: camera });
});
