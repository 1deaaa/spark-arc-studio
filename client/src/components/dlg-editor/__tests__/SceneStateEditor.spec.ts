import { mount } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import ConditionsEditor from '../ConditionsEditor.vue';
import EffectsEditor from '../EffectsEditor.vue';

vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));

it('编辑单条条件保留字符串类型，嵌套规则只开放 JSON', async () => {
  const view = mount(ConditionsEditor, { props: { modelValue: { var: 'gate', value: 'false' } } });
  const inputs = view.findAll('input');
  expect(inputs.at(-1)!.element.value).toBe('"false"');
  await inputs[0].setValue('door');
  expect(view.emitted('update:modelValue')?.at(-1)?.[0]).toEqual({ all: [{ var: 'door', op: '==', value: 'false' }] });
  const nested = { all: [{ any: [{ var: 'key', value: true }] }] };
  await view.setProps({ modelValue: nested });
  expect(JSON.parse(view.get('textarea').element.value)).toEqual(nested);
  expect(view.find('button').exists()).toBe(false);
  view.unmount();
});

it('编辑效果时区分空值、字面文本和负数', async () => {
  const view = mount(EffectsEditor, { props: { modelValue: { key: 'flag', value: null } } });
  const input = view.findAll('input').at(-1)!;
  expect(input.element.value).toBe('null');
  await input.setValue('"null"');
  expect(view.emitted('update:modelValue')?.at(-1)?.[0]).toEqual([{ key: 'flag', op: 'set', value: 'null' }]);
  await input.setValue('-2');
  expect(view.emitted('update:modelValue')?.at(-1)?.[0]).toEqual([{ key: 'flag', op: 'set', value: -2 }]);
  view.unmount();
});
