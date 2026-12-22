import { mount } from '@vue/test-utils';
import { afterEach, expect, it, vi } from 'vitest';
import { exercise, storageKey, readCopy, revision, examine } from '@/examples/fog-harbor/workshop';
import routes from '@/examples/fog-harbor/routes.json';
import FogHarbor from '../FogHarbor.vue';

vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));

const open = () => mount(FogHarbor, { global: { stubs: { RouterLink: true } } });
afterEach(() => localStorage.removeItem(storageKey));

it('修改副本后按路线显示证据，重开保持位置，重置不改原作', async () => {
  const view = open();
  const press = async (key: string) => {
    const button = view.findAll('button').find(b => b.text().includes(key));
    if (!button) throw Error(key);
    await button.trigger('click');
  };
  await press('fogHarbor.edit');
  await press('fogHarbor.exercise');
  expect(view.text()).toContain('fog.password/B2/1');
  const rows = view.findAll('.report');
  expect(rows).toHaveLength(routes.length);
  for (const [index, route] of routes.entries()) {
    expect(rows[index].find(route.expected.nanxing ? '.valid' : '.conflict').exists()).toBe(true);
  }
  await press('fogHarbor.save');
  await rows.find(row => row.text().includes('fog.password/B2/1'))!.get('button').trigger('click');
  expect(view.text()).toContain('保守秘密');
  expect(view.text()).toContain(exercise.replacement);
  view.unmount();
  const restored = open();
  expect(restored.text()).toContain(exercise.replacement);
  await restored.get('header button').trigger('click');
  await restored.findAll('button').at(-1)!.trigger('click');
  expect(readCopy(localStorage.getItem(storageKey)).line).toBe(exercise.original);
  restored.unmount();
});

it('过期、损坏或无效选择不能构造错误证据', () => {
  for (const raw of ['{', JSON.stringify({ revision: 'old', steps: [], line: '稿' }),
    JSON.stringify({ revision, steps: [1], line: '稿' })]) {
    expect(readCopy(raw)).toMatchObject({ stale: true, steps: [] });
  }
  expect(examine(['独自读信'], exercise.replacement, {}).result).toBe('unknown');
  expect(examine([], exercise.replacement).result).toBe('unknown');
  expect(examine(['独自读信'], '未标注的台词').result).toBe('unknown');
});
