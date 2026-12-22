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
