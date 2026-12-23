import { expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import RouteSandbox from '../RouteSandbox.vue';

const request = vi.hoisted(() => vi.fn());
vi.mock('@/services/apiClient', async () => ({
  ...await vi.importActual<typeof import('@/services/apiClient')>('@/services/apiClient'), fetchWithAuth: request,
}));
vi.mock('../../stores/sceneStore', () => ({
  useSceneStore: () => ({ scriptData: [{ scene: '开场', dia: [{ txt: '潮声' }] }],
    _currentStoryIdentity: () => ({ key: 'a/b.arc', projectName: 'a', filePath: 'b.arc' }) }),
}));
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (k: string) => k }) }));

it('按当前访问试算并定位缺失输入，重填后丢弃旧响应', async () => {
  const props = {
    revision: 'v1', steps: [null, null, null], index: 1,
    cursors: [0, 1, 2].map(index => ({ scene: 0, frames: [{ index }] })),
  };
  const view = mount(RouteSandbox, { props });
  const [variables, events] = view.findAll('textarea');
  await variables.setValue('bad');
  await view.get('button').trigger('click');
  expect(request).not.toHaveBeenCalled();
  await variables.setValue('{"score":1}');
  await events.setValue('bell\nrain');
  const response = {
    ok: true, json: async () => ({
      revision: 'v1', state: 'line', stops: [], paused_at: 0,
      pause: { status: 'missing', key: 'stone', before: {}, after: {}, consumed: 0 },
    }),
  };
  request.mockResolvedValueOnce(response);
  await view.get('button').trigger('click');
  await flushPromises();
  expect(JSON.parse(request.mock.calls[0][1].body)).toEqual({
    revision: 'v1', format: 'sparkarc.route.v1', steps: [null, null],
    sandbox: { variables: { score: 1 }, events: ['bell', 'rain'] },
  });
  expect(view.text()).toContain('stone');
  await view.findAll('button')[1].trigger('click');
  expect(view.emitted('seek')).toEqual([[0]]);
  let finish!: (value: typeof response) => void;
  request.mockReturnValueOnce(new Promise(resolve => { finish = resolve; }));
  await view.get('button').trigger('click');
  await variables.setValue('{}');
  finish(response);
  await flushPromises();
  expect(request.mock.calls[1][1].signal.aborted).toBe(true);
  expect(view.text()).not.toContain('stone');
  view.unmount();
});

it('按发生顺序定位首处偏差，初态变化后撤下旧判断', async () => {
  request.mockReset();
  const view = mount(RouteSandbox, { props: {
    revision: 'v', steps: [null], index: 1,
    cursors: [0, 1].map(index => ({ scene: 0, frames: [{ index }] })),
  } });
  const panel = view.getComponent({ name: 'RouteChecks' });
  const click = async (key: string) => {
    await panel.findAll('button').find(button => button.text().startsWith('routeChecks.' + key))!.trigger('click');
    await flushPromises();
  };
  for (const text of ['归来', '天亮']) {
    await panel.get('input').setValue(text);
    await click('add');
  }
  request.mockResolvedValueOnce(Response.json({
    revision: 'v', state: 'line', stops: [],
    verdicts: [1, 0].map(step => ({ step, passed: false, actual: false })),
  }));
  await click('run');
  expect(JSON.parse(request.mock.calls[0][1].body).checks).toHaveLength(2);
  await click('first');
  expect(view.emitted('seek')).toEqual([[0]]);
  await view.get('textarea').setValue('{}');
  expect(panel.text()).not.toContain('routeChecks.first');
  view.unmount();
});

it('断点跟随重复访问，单步在出口前停下，事件等待优先于后续断点', async () => {
  request.mockReset();
  const view = mount(RouteSandbox, { props: {
    revision: 'v', steps: [null, null, null], index: 0,
    cursors: [0, 1, 0, 1].map(index => ({ scene: 0, frames: [{ index }] })),
  } });
  const click = async (key: string) => {
    await view.findAll('button').find(button => button.text() === 'sandbox.' + key)!.trigger('click');
    await flushPromises();
  };
  await click('addPoint');
  const sandbox = { before: {}, after: {}, status: 'ready', consumed: 0 };
  request.mockResolvedValueOnce(Response.json({
    revision: 'v', state: 'line', stops: [{ step: 2, address: [0, 0], sandbox }],
  }));
  await click('continue');
  expect(JSON.parse(request.mock.calls[0][1].body).steps).toEqual([null, null]);
  expect(view.emitted('seek')).toEqual([[2]]);
  await view.setProps({ index: 2 });
  expect(view.text()).toContain('sandbox.ready');
  await view.setProps({ index: 0 });
  request.mockResolvedValueOnce(Response.json({
    revision: 'v', state: 'line', stops: [], pause: { ...sandbox, status: 'event', key: 'bell' }, paused_at: 1,
  }));
  await click('continue');
  expect(view.emitted('seek')?.at(-1)).toEqual([1]);
  await view.setProps({ index: 1 });
  expect(view.text()).toContain('bell');
  request.mockResolvedValueOnce(Response.json({
    revision: 'v', state: 'line', stops: [{ step: 2, address: [0, 0], sandbox }],
  }));
  await click('step');
  expect(view.emitted('seek')?.at(-1)).toEqual([2]);
  view.unmount();
});

it('命名路线恢复输入和访问，不覆盖同名路线或自动发送，按稿件版本隔离', async () => {
  localStorage.clear();
  request.mockReset();
  const mountAt = (revision: string) => mount(RouteSandbox, { props: {
    revision, steps: [null], index: 0, cursors: [{ scene: 0, frames: [{ index: 0 }] }],
  } });
  let view = mountAt('a');
  const click = async (label: string) => {
    await view.findAll('button').find(button => button.text().includes(label))!.trigger('click');
    await flushPromises();
  };
  request.mockResolvedValueOnce(Response.json({
    revision: 'a', state: 'end', stops: [{ step: 0, address: [0, 0],
      sandbox: { status: 'ready', consumed: 0, before: { a: 2 }, after: { b: null }, marked: 'intro' } }],
  }));
  await view.findAll('textarea')[0].setValue('{"a":2}');
  await view.findAll('textarea')[2].setValue('gate');
  await click('sandbox.run');
  expect(JSON.parse(request.mock.calls[0][1].body).sandbox.played).toEqual(['gate']);
  expect(view.get('table').text()).toContain('sandbox.unset');
  expect(view.get('table').text()).toContain('null');
  expect(view.text()).toContain('intro');
  await view.get('input').setValue('潮声');
  await click('sandbox.save');
  await view.get('input').setValue('潮声');
  await click('sandbox.save');
  expect(view.text()).toContain('sandbox.duplicate');
  view.unmount();
  view = mountAt('b');
  expect(view.text()).not.toContain('潮声');
  view.unmount();
  view = mountAt('a');
  await click('潮声');
  expect(view.emitted('resume')).toEqual([[[null], 0]]);
  expect(view.findAll('textarea')[0].element.value).toBe('{"a":2}');
  expect(view.findAll('textarea')[2].element.value).toBe('gate');
  expect(request).toHaveBeenCalledTimes(1);
  await click('routeKnowledge.remove');
  expect(view.text()).not.toContain('潮声');
  view.unmount();
});
