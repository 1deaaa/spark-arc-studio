import { expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import RouteSandbox from '../RouteSandbox.vue';

const request = vi.hoisted(() => vi.fn());
vi.mock('@/services/apiClient', () => ({ fetchWithAuth: request }));
vi.mock('../../stores/sceneStore', () => ({
  useSceneStore: () => ({ _currentStoryIdentity: () => ({ projectName: 'a', filePath: 'b.arc' }) }),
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
