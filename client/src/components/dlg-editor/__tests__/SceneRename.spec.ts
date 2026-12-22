import { beforeEach, expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { useSceneStore } from '../../stores/sceneStore';
import { useProjectStore } from '../../stores/projectStore';
import { useBlueprintStore, sceneNodeId } from '../../stores/blueprintStore';
import { parseArc } from '@/services/arcParser';
import { startReplay, advanceReplay } from '@/services/arcReplay';
import SceneRename from '../SceneRename.vue';

const api = vi.hoisted(() => ({
  fetchStoryFile: vi.fn(), saveStory: vi.fn(), fetchBlueprint: vi.fn(), saveBlueprint: vi.fn(),
}));
vi.mock('@/services/api', async () => ({
  ...await vi.importActual<typeof import('@/services/api')>('@/services/api'), ...api,
}));
vi.mock('vue-i18n', async () => ({
  ...await vi.importActual<typeof import('vue-i18n')>('vue-i18n'), useI18n: () => ({ t: (k: string) => k }),
}));

beforeEach(() => {
  setActivePinia(createPinia());
  localStorage.clear();
  vi.resetAllMocks();
  useProjectStore()._currentProject = 'demo';
});

it('先保存改名后的完整跳转，再更新蓝图；回读后仍能播放', async () => {
  const scene = useSceneStore();
  const blueprint = useBlueprintStore();
  const file = '改名.arc';
  const before = sceneNodeId(file, '旧塔');
  api.fetchBlueprint.mockResolvedValue({ nodePositions: { [before]: { x: 5, y: 6 } },
    connections: [{ sourceId: sceneNodeId(file, '港口'), targetId: before }] });
  await blueprint.loadBlueprint('demo');
  api.fetchStoryFile.mockResolvedValue({ revision: 'v1', content: '# 港口\n[旁白]\n走吧\n@next 旧塔\n# 旧塔\n[旁白]\n到了' });
  await scene.loadStory(file);
  if (!Array.isArray(scene.scriptData)) throw new Error();
  scene.selectScene(scene.scriptData[1]);
  api.saveStory.mockResolvedValue({ revision: 'v2' });
  const view = mount(SceneRename, { global: { stubs: { teleport: true } } });
  await view.get('button').trigger('click');
  await view.get('input').setValue('新塔');
  await view.findAll('button').at(-1)!.trigger('click');
  await flushPromises();
  expect(api.saveStory).toHaveBeenCalledWith('demo', file, expect.any(String), 'v1');
  const scenes = parseArc(api.saveStory.mock.calls[0][2]);
  const first = startReplay(scenes);
  if (first.kind !== 'line') throw new Error();
  expect(advanceReplay(scenes, first)).toMatchObject({ kind: 'line', node: { txt: '到了' } });
  expect(api.saveBlueprint).toHaveBeenCalledWith('demo', {
    nodePositions: { [sceneNodeId(file, '新塔')]: { x: 5, y: 6 } },
    connections: [{ sourceId: sceneNodeId(file, '港口'), targetId: sceneNodeId(file, '新塔') }],
  });
  expect(api.saveStory.mock.invocationCallOrder[0]).toBeLessThan(api.saveBlueprint.mock.invocationCallOrder[0]);
  view.unmount();
});

it('切换项目时迟到的蓝图不覆盖新项目', async () => {
  const blueprint = useBlueprintStore();
  let finish!: (layout: unknown) => void;
  api.fetchBlueprint.mockReturnValueOnce(new Promise(resolve => { finish = resolve; })).mockResolvedValueOnce({});
  const prior = blueprint.loadBlueprint('old');
  await blueprint.loadBlueprint('new');
  finish({ old: { x: 2, y: 3 } });
  await prior;
  expect(blueprint.nodePositions).toEqual({});
  expect(await blueprint.renameScene('old', '改名.arc', '旧塔', '新塔')).toBe(false);
  expect(api.saveBlueprint).not.toHaveBeenCalled();
});
