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

  it('作者按反馈卡试放对应画面，使用快照立绘且不保存读者字号',async()=>{
    mocks.routerReplace.mockResolvedValue(undefined);
    const view=await mountPlayer('2',{...playerData,playtest:{snapshot:'v1',owner:true}});
    const proto=HTMLDialogElement.prototype;
    const previous=Object.getOwnPropertyDescriptor(proto,'showModal');
    Object.defineProperty(proto,'showModal',{configurable:true,value(this:HTMLDialogElement){this.open=true;}});
    try {
      await view.get('.game-stage').trigger('click');
      await vi.waitFor(()=>expect(view.find('.playtest .pin').exists()).toBe(true));
      await view.get('.playtest .pin').trigger('click');
      const dialog=view.get('.playtest dialog');
      (dialog.element as HTMLDialogElement).close=()=>{(dialog.element as HTMLDialogElement).open=false;};
      await dialog.findAll('nav button')[1].trigger('click');
      await dialog.get('textarea').setValue(JSON.stringify({format:'sparkarc.playtest.v1',snapshot:'v1',
        point:{sceneIndex:0,dialogueIndex:2,branch:[]},kind:'staging',note:'遮挡',quote:'程遥的对白',
        layout:{format:'portrait',scale:150}}));
      const preference=localStorage.getItem('sparkarc.player.reading.v1');
      await dialog.findAll('button').find(button=>button.text()==='playtest.layoutJump')!.trigger('click');
      await vi.waitFor(()=>expect(view.find('.screen.portrait').exists()).toBe(true));
      expect(view.get('.screen.portrait').text()).toContain('程遥的对白');
      expect(view.get('.screen.portrait img').attributes('src')).toContain('/sprites/explicit.png');
      expect(localStorage.getItem('sparkarc.player.reading.v1')).toBe(preference);
    } finally {
      view.unmount();
      if (previous) Object.defineProperty(proto,'showModal',previous);
      else Reflect.deleteProperty(proto,'showModal');
    }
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

it('重玩时只跳过本次翻过的原节点，停在选择和演出，其他分支的同文仍须阅读', async()=>{
  localStorage.clear();
  mocks.routerReplace.mockResolvedValue(undefined);
  const lines=()=>[{txt:'一'},{txt:'二'},{txt:'三',act:{shake:true}},{txt:'四'}];
  const data={ ...playerData, stories:[{scene_name:'岔口',dlg:[
    {txt:'序'},{txt:'幕'},{opt:[{optn:'上船',dia:lines()},{optn:'留下',dia:lines()}]},
  ]}] };
  const view=await mountPlayer('1',data);
  const click=async()=>view.get('.game-stage').trigger('click');
  const pass=async()=>{if(view.find('.cursor').exists()) await click();await click();};
  try {
    await click();
    expect(view.find('.read-ahead').exists()).toBe(false);
    await pass(); await pass();
    await view.findAll('.choice-btn')[0].trigger('click');
    await pass(); await pass(); await pass(); await pass();
    await view.get('.btn-restart').trigger('click');
    await click();
    await view.get('.read-ahead').trigger('click');
    expect(view.findAll('.choice-btn')).toHaveLength(2);
    await view.findAll('.choice-btn')[0].trigger('click');
    await view.get('.read-ahead').trigger('click');
    expect(view.get('.text-content').text()).toBe('三');
    expect(view.find('.read-ahead').exists()).toBe(false);
    await pass(); await pass();
    await view.get('.btn-restart').trigger('click');
    await click();
    await view.get('.read-ahead').trigger('click');
    await view.findAll('.choice-btn')[1].trigger('click');
    expect(view.find('.read-ahead').exists()).toBe(false);
  } finally { view.unmount(); }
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

it('结局回到嵌套分岔只保留之前的选择与画面，重开后仍在该分岔', async()=>{
  localStorage.clear();
  mocks.routerReplace.mockReset().mockResolvedValue(undefined);
  const data={...playerData,script_revision:'forks',stories:[{scene_name:'港口',dlg:[
    {opt:[{optn:'登船',dia:[
      {show:{bg:'#123456'},opt:[{optn:'看海'}]},
      {txt:'信给谁？',opt:[{optn:'船长',dia:[{show:{bg:'#654321'},opt:[{optn:'离去'}]}]},{optn:'未见的旅客'}]},
    ]},{optn:'未见的岸'}]},
  ]}]};
  const view=await mountPlayer('1',data);
  await view.get('.game-stage').trigger('click');
  for(let i=0;i<4;i++) await view.get('.choice-btn').trigger('click');
  const panel=view.get('dialog[aria-labelledby="fork-title"]').element as HTMLDialogElement;
  panel.showModal=()=>{panel.open=true;};
  panel.close=()=>{panel.open=false;};
  await view.get('.end-content .reconsider').trigger('click');
  expect(panel.open).toBe(true);
  expect(panel.textContent).not.toContain('未见的');
  const history=view.findAll('dialog[open] li button');
  expect(history.map(b=>b.get('strong').text())).toEqual(['船长','登船']);
  await history[0].trigger('click');
  expect(view.get('.choice-btn').text()).toContain('船长');
  expect(view.get('.player-container').attributes('style')).toContain('#123456');
  expect(view.findAll('dialog li button')).toHaveLength(1);
  expect(view.find('.previous-option').exists()).toBe(true);
  view.unmount();
  const restored=await mountPlayer('1',data);
  expect(restored.get('.choice-btn').text()).toBe('船长');
  expect(restored.get('.player-container').attributes('style')).toContain('#123456');
  expect(restored.find('.reconsider').exists()).toBe(false);
  restored.unmount();
});

it('从选择回到主线后玩家可选附路线，关闭再打开默认仅附当前位置', async () => {
  localStorage.clear();
  mocks.routerReplace.mockReset().mockResolvedValue(undefined);
  const view = await mountPlayer('1', { ...playerData, script_revision: 'feedback',
    playtest: { snapshot: 'v1', owner: true },
    stories: [{ scene_name:'码头', dlg:[{opt:[{optn:'交出船票'},{optn:'留在岸上'}]}, {opt:[{optn:'登船'}]}] }],
  });
  await view.get('.game-stage').trigger('click');
  const start = view.get('.playtest dialog').element as HTMLDialogElement;
  start.showModal = () => { start.open = true; };
  start.close = () => { start.open = false; };
  await view.get('.playtest .pin').trigger('click');
  expect(view.find('.playtest input[type=checkbox]').exists()).toBe(false);
  await view.get('.record button').trigger('click');
  await view.get('.choice-btn').trigger('click');
  await flushPromises();
  const dialog = view.get('.playtest dialog').element as HTMLDialogElement;
  dialog.showModal = () => { dialog.open = true; };
  await view.get('.playtest .pin').trigger('click');
  const read = () => JSON.parse((view.get('textarea[readonly]').element as HTMLTextAreaElement).value);
  expect(read().trail).toBeUndefined();
  expect(read().layout).toBeUndefined();
  await view.get('.playtest .layout').trigger('click');
  expect(read().layout.scale).toBe(100);
  expect(read().trail).toBeUndefined();
  await view.get('.playtest input[type=checkbox]').setValue(true);
  expect(read().trail.steps).toEqual([0]);
  expect(view.get('.turns').text()).toContain('交出船票');
  await view.get('.playtest dialog').trigger('close');
  await view.get('.playtest .pin').trigger('click');
  expect(read().trail).toBeUndefined();
  expect(read().layout).toBeUndefined();
  dialog.open=false;
  await view.get('.choice-btn').trigger('click');
  const forks=view.get('dialog[aria-labelledby="fork-title"]');
  const element=forks.element as HTMLDialogElement;
  element.showModal=()=>{element.open=true;};
  element.close=()=>{element.open=false;};
  await view.get('.end-content .reconsider').trigger('click');
  expect(forks.get('li button').attributes('disabled')).toBeDefined();
  await forks.get('.record button').trigger('click');
  await forks.get('li button').trigger('click');
  expect(view.findAll('.choice-btn')).toHaveLength(2);
  expect(view.find('.playtest .pin.recording').exists()).toBe(false);
  view.unmount();
});

it('静读偏好在重新打开后保留，键盘可以选路，输入区或组合键不推进剧情', async () => {
  localStorage.clear();
  const script = { ...playerData, script_revision:'reading', stories: [
    { scene_name:'码头', dlg:[{txt:'哪里见？', opt:[{optn:'车站'}, {optn:'渡口',dia:[{txt:'船来了。'}]}]}] },
  ] };
  const first = await mountPlayer('1', script);
  await first.get('.preferences input[type=range]').setValue('4');
  await first.findAll('.preferences input[type=checkbox]')[1].setValue(true);
  first.unmount();
  const next = await mountPlayer('1', script);
  expect((next.get('.preferences input[type=range]').element as HTMLInputElement).value).toBe('4');
  const press = async (key: string, ctrlKey = false) => {
    document.body.dispatchEvent(new KeyboardEvent('keydown', { key, ctrlKey, bubbles: true }));
    await nextTick();
  };
  await press('Enter');
  await press('2', true);
  expect(next.get('.text-content').text()).toBe('哪里见？');
  await press('2');
  expect(next.get('.text-content').text()).toBe('船来了。');
  next.unmount();
});
