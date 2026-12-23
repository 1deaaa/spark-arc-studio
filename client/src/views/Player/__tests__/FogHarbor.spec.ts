import { renderEditions } from '@/examples/fog-harbor/adaptation';
import source from '@/examples/fog-harbor/story.arc?raw';
import prose from '@/examples/fog-harbor/novel.md?raw';
import { mount } from '@vue/test-utils';
import { afterEach, expect, it, vi } from 'vitest';
import { exercise, storageKey, readCopy, revision, examine, inspectTrace, traceRoute } from '@/examples/fog-harbor/workshop';
import routes from '@/examples/fog-harbor/routes.json';
import FogHarbor from '../FogHarbor.vue';

vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key, locale: { value: 'zh-CN' } }) }));

const open = () => mount(FogHarbor, { global: { stubs: { RouterLink: true } } });
afterEach(() => localStorage.removeItem(storageKey));

it('公开问题报告只包含预期与实际路线，不分享私人台词', async () => {
  const view = open();
  await view.get('header button').trigger('click');
  const report = () => {
    const uri = view.get('a[download="fog-harbor-report.md"]').attributes('href') ?? '';
    expect(uri).toMatch(/^data:text\/markdown;charset=utf-8,/);
    return decodeURIComponent(uri.slice(uri.indexOf(',') + 1));
  };
  await view.get('textarea').setValue(exercise.replacement);
  const lines = report().split('\n');
  const second = lines.find(line => line.includes('fog.password/B2/2'));
  expect(second).toContain('再看一眼船票');
  expect(second).toContain('fogHarbor.conflict | fogHarbor.conflict');
  expect(lines.find(line => line.includes('fog.password/A/1'))).toContain('fogHarbor.valid | fogHarbor.valid');
  await view.get('textarea').setValue('我的私人草稿 | 不能分享');
  expect(report()).not.toContain('私人草稿');
  expect(report()).toContain('fogHarbor.unknown | fogHarbor.unknown');
  expect(report()).toContain('FogHarbor.spec.ts');
  expect(report()).toBe(view.get('pre').text());
  view.unmount();
});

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
  expect(rows).toHaveLength(routes.reduce((sum, route) => sum + route.visits, 0));
  for (const route of routes) {
    for (let visit = 1; visit <= route.visits; visit++) {
      const row = rows.find(item => item.text().includes(`fog.password/${route.id}/${visit}`));
      expect(row?.find(route.expected.nanxing ? '.valid' : '.conflict').exists()).toBe(true);
    }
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

it('第二次到塔门使用真实选项历史，刷新后仍能退回上一次选择', async () => {
  const view = open();
  await view.get('header button').trigger('click');
  await view.findAll('.report').find(row => row.text().includes('fog.password/B2/2'))!.get('button').trigger('click');
  expect(view.text()).toContain('保守秘密 → 再看一眼船票');
  expect(view.text()).toContain(exercise.original);
  view.unmount();
  const restored = open();
  expect(restored.text()).toContain('保守秘密 → 再看一眼船票');
  await restored.findAll('button').find(b => b.text() === 'fogHarbor.previousChoice')!.trigger('click');
  expect(restored.get('article').text()).toContain('收好船票');
  expect(restored.text()).not.toContain('保守秘密 → 再看一眼船票');
  restored.unmount();
});

it('每次访问单独记录选择前后状态，回放入口保留已有路径', () => {
  const paths = routes.map(route => traceRoute(route.choices, route.visits)!);
  routes.forEach((route, index) => {
    const history = inspectTrace(paths[index], exercise.replacement);
    expect(history[0].background).toBe('fog');
    expect(history.at(-1)).toMatchObject({
      text: exercise.replacement, visit: route.visits, after: route.expected,
    });
    expect(history.flatMap(row => row.actions)).toEqual(route.actions.map(a => `${a.name}(${a.args.join(',')})`));
    expect(history.filter(row => row.target === '塔门')).toHaveLength(route.visits);
    const first = history.find(row => row.choice)!;
    expect(first.before).toEqual({});
    expect(first.after.player).toBe(route.expected.player);
    const prefix = paths[index].slice(0, history.indexOf(first));
    expect(inspectTrace(prefix, exercise.original).at(-1)?.after).toEqual({});
  });
  expect(traceRoute(['独自读信', '保守秘密', '收好船票'], 2)).toBeNull();
  expect(inspectTrace([1], exercise.original)).toEqual([]);
});

it('从首页直接试写，切换到试玩保留草稿且不自动保存', async () => {
  const view = mount(FogHarbor, {
    props: { startEditing: true }, global: { stubs: { RouterLink: true } },
  });
  await view.get('textarea').setValue('尚未保存的台词');
  await view.setProps({ startEditing: false });
  expect(view.find('article').exists()).toBe(true);
  await view.setProps({ startEditing: true });
  expect(view.get('textarea').element.value).toBe('尚未保存的台词');
  expect(localStorage.getItem(storageKey)).toBeNull();
  view.unmount();
});


it('小说、互动路线与游戏导出共用一句对白，操作不会保存副本', async () => {
  expect(renderEditions(exercise.original)).toMatchObject({ script: source, novel: prose });
  const view = mount(FogHarbor, { props: { startEditing: true }, global: { stubs: { RouterLink: true } } });
  const draft = '你听见海浪了吗？🌊 $&';
  await view.get('textarea').setValue(draft);
  await view.get('input[value="novel"]').setValue();
  expect(view.get('mark').text()).toBe(draft);
  const read = (name: string) => decodeURIComponent(view.get('a[download="' + name + '"]').element.getAttribute('href')!.split(',')[1]);
  expect(read('fog.md').replace(draft, exercise.original)).toBe(prose);
  await view.get('input[value="game"]').setValue();
  expect(read('fog.arc').replace(draft, exercise.original)).toBe(source);
  const cues = view.findAll('li');
  expect(cues).toHaveLength(routes.length);
  routes.forEach((route, i) => {
    expect(cues[i].text().split('light(main)').length - 1).toBe(route.actions.filter(a => a.name === 'light').length);
  });
  expect(localStorage.getItem(storageKey)).toBeNull();
  await view.get('textarea').setValue('台词\n@next 结局');
  // 非法改句不可导出为小说或剧本，公开报告也不得带出输入内容。
  const downloads = view.findAll('a[download]');
  expect(downloads.map(link => link.attributes('download'))).toEqual(['fog-harbor-report.md']);
  expect(decodeURIComponent(downloads[0].attributes('href') ?? '')).not.toContain('@next 结局');
  view.unmount();
});

it('演示对白不能引入结构指令或破坏导出编码', () => {
  for (const line of ['@act light:side', '[南星]', '# 结局', 'a\u2028@next 结局', '<choice>', '\ud800', '']) {
    expect(renderEditions(line)).toBeNull();
  }
});
