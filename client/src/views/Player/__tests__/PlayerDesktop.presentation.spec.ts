import { flushPromises, mount } from '@vue/test-utils';
import { nextTick, reactive } from 'vue';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({
  fetchWithAuth: vi.fn(),
  routerReplace: vi.fn(),
  route: {
    params: { shareId: 'version-1' },
    path: '/play/v/version-1',
    query: { scene: '1', dia: '2' } as Record<string, string>,
  },
}));

mocks.route = reactive(mocks.route);

vi.mock('@/services/apiClient', () => ({
  fetchWithAuth: mocks.fetchWithAuth,
}));

vi.mock('vue-router', () => ({
  useRoute: () => mocks.route,
  useRouter: () => ({ replace: mocks.routerReplace }),
}));

vi.mock('vue-i18n', () => ({
  useI18n: () => ({
    t: (key: string) => key,
  }),
}));

import PlayerDesktop from '../PlayerDesktop.vue';

const playerData = {
  format: 'script',
  stories: [{
    chapter: 1,
    scene_name: '测试场景',
    dlg: [
      { chr: '旁白', speaker: '旁白', txt: '开场旁白' },
      { chr: 1, speaker: '鹿野', txt: '鹿野的对白' },
      { chr: 0, speaker: '程遥', txt: '程遥的对白', presentation: { sprite: 'sprite_explicit' } },
      { chr: '旁白', speaker: '旁白', txt: '收束旁白' },
    ],
  }],
  characters: { '0': '程遥', '1': '鹿野' },
  presentation: {
    assetBaseUrl: '/api/play/v/version-1/presentation/assets',
    manifest: {
      assets: {
        sprite_kano: {
          id: 'sprite_kano',
          type: 'character_sprite',
          characterId: '1',
          expression: 'default',
          path: 'assets/presentation/sprites/kano.png',
          createdAt: '2026-08-31T00:00:00Z',
        },
        sprite_cheng: {
          id: 'sprite_cheng',
          type: 'character_sprite',
          characterId: '0',
          expression: 'default',
          path: 'assets/presentation/sprites/cheng.png',
          createdAt: '2026-08-31T00:00:00Z',
        },
        sprite_explicit: {
          id: 'sprite_explicit',
          type: 'character_sprite',
          characterId: '0',
          expression: 'smile',
          path: 'assets/presentation/sprites/explicit.png',
          createdAt: '2026-09-01T00:00:00Z',
        },
      },
    },
  },
};

async function mountPlayer(dia: string, data: object = playerData) {
  mocks.route.query = { scene: '1', dia };
  mocks.fetchWithAuth.mockResolvedValue({
    ok: true,
    json: vi.fn().mockResolvedValue(data),
  });
  const wrapper = mount(PlayerDesktop, {
    global: {
      stubs: {
        PlayerAmbient: true,
        ZhOnlyTag: true,
        BookNavButton: true,
      },
    },
  });
  await flushPromises();
  await nextTick();
  return wrapper;
}

describe('播放器角色立绘绑定', () => {
  beforeEach(() => {
    mocks.fetchWithAuth.mockReset();
    mocks.routerReplace.mockReset();
    localStorage.clear();
  });

  it('对白没有 sprite cue 时按当前角色自动显示默认立绘', async () => {
    const wrapper = await mountPlayer('2');

    expect(wrapper.find('.character-sprite img').attributes('src')).toBe(
      '/api/play/v/version-1/presentation/assets/assets/presentation/sprites/kano.png',
    );
    expect(wrapper.find('.character-sprite img').attributes('alt')).toBe('鹿野');
    wrapper.unmount();
  });

  it('显式 sprite cue 覆盖自动绑定，旁白节点隐藏立绘', async () => {
    const explicitWrapper = await mountPlayer('3');
    expect(explicitWrapper.find('.character-sprite img').attributes('src')).toBe(
      '/api/play/v/version-1/presentation/assets/assets/presentation/sprites/explicit.png',
    );
    explicitWrapper.unmount();

    const narratorWrapper = await mountPlayer('1');
    expect(narratorWrapper.find('.character-sprite img').exists()).toBe(false);
    narratorWrapper.unmount();
  });

  it('同一播放器实例响应场景和对白查询参数跳转', async () => {
    const wrapper = await mountPlayer('2');

    mocks.route.query.dia = '3';
    await nextTick();
    await flushPromises();

    expect(wrapper.find('.character-sprite img').attributes('src')).toBe(
      '/api/play/v/version-1/presentation/assets/assets/presentation/sprites/explicit.png',
    );

    mocks.route.query = { scene: '1', dia: '4' };
    await nextTick();
    await flushPromises();
    await new Promise(resolve => setTimeout(resolve, 600));

    expect(wrapper.find('.character-sprite img').exists()).toBe(false);
    wrapper.unmount();
  });
});

it('嵌套分支重开后停在原对白，不再触发动作，选项结束返回主线', async () => {
  localStorage.clear();
  mocks.routerReplace.mockResolvedValue(undefined);
  const data = {
    ...playerData, script_revision: 'v1',
    stories: [{ scene_name: '回信', dlg: [
      { opt: [{ optn: '收信', dia: [{ opt: [{ optn: '拆开', dia: [
        { act: { shake: true }, opt: [{ optn: '读信' }] },
      ] }] }] }] },
      { opt: [{ optn: '离开' }] },
    ] }],
  };
  const first = await mountPlayer('1', data);
  await first.get('.choice-btn').trigger('click');
  await first.get('.choice-btn').trigger('click');
  expect(first.text()).toContain('读信');
  expect(first.get('.game-stage').classes()).toContain('shake-anim');
  first.unmount();
  const restored = await mountPlayer('1', data);
  expect(restored.text()).toContain('读信');
  expect(restored.get('.game-stage').classes()).not.toContain('shake-anim');
  await restored.get('.choice-btn').trigger('click');
  expect(restored.text()).toContain('离开');
  restored.unmount();
  localStorage.clear();
});

it.each([['missing', 0], ['ambiguous', 2]] as const)('显式跳转 %s 停在源位置，禁止默认推进', async (reason, count) => {
  localStorage.clear();
  mocks.routerReplace.mockReset().mockResolvedValue(undefined);
  const wrapper = await mountPlayer('1', { ...playerData, script_revision: 'jump', stories: [
    { scene_name: '港口', dlg: [{ next: '塔门' }] },
    { scene_name: '误入的下一幕', dlg: [{ opt: [{ optn: '意外结局' }] }] },
    ...Array.from({ length: count }, () => ({ scene_name: '塔门', dlg: [{ txt: '开门' }] })),
  ] });
  await wrapper.get('.game-stage').trigger('click');
  await wrapper.get('.game-stage').trigger('click');
  expect(wrapper.get('.error-content').text()).toContain('routeReplay.' + reason);
  expect(wrapper.text()).toContain('港口 → 塔门');
  expect(wrapper.text()).not.toContain('意外结局');
  expect(mocks.routerReplace).not.toHaveBeenCalled();
  wrapper.unmount();
});

it('分支中的显式跳转清空嵌套栈，跳过默认下一幕与父级剩余对白', async () => {
  localStorage.clear();
  mocks.routerReplace.mockReset().mockResolvedValue(undefined);
  const wrapper = await mountPlayer('1', { ...playerData, script_revision: 'direct', stories: [
    { scene_name: '港口', dlg: [
      { opt: [{ optn: '出发', dia: [{ next: '塔门' }] }] },
      { opt: [{ optn: '留在港口' }] },
    ] },
    { scene_name: '石桥', dlg: [{ opt: [{ optn: '过桥' }] }] },
    { scene_name: '塔门', dlg: [{ opt: [{ optn: '开门' }] }] },
  ] });
  await wrapper.get('.game-stage').trigger('click');
  await wrapper.get('.choice-btn').trigger('click');
  await wrapper.get('.game-stage').trigger('click');
  expect(wrapper.get('.choice-btn').text()).toBe('开门');
  expect(mocks.routerReplace).toHaveBeenCalledWith({ query: { scene: '3', dia: '1' } });
  wrapper.unmount();
});
