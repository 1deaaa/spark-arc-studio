import { expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { useSceneStore } from '../../stores/sceneStore';
import { useProjectStore } from '../../stores/projectStore';
import RouteKnowledge from '../RouteKnowledge.vue';
import RouteReplay from '../RouteReplay.vue';

it('回看时沿原选择逐句继续不截断记录，跳读在动作前停下',async()=>{
  setActivePinia(createPinia());
  useProjectStore()._currentProject='demo';
  const store=useSceneStore();
  const content=`# 夜
[甲]
谁在外面
<choice>
  <opt text="开门">
    [乙]
    是我
    [甲]
    回来啦
    [乙]
    开灯吧
    @act light:main
    [甲]
    晚安
  </opt>
</choice>`;
  api.fetchStoryFile.mockResolvedValue({content,revision:'night'});
  await store.loadStory('夜.arc');
  const view=mount(RouteReplay,{global:{stubs:{teleport:true}}});
  async function press(key:string) {
    await view.get('.page').trigger('keydown',{key});
    await flushPromises();
  }
  async function click(label:string) {
    await view.findAll('button').find(b=>b.text()===label)!.trigger('click');
    await flushPromises();
  }
  try {
    await click('routeReplay.title');
    await press('1');
    await press('Enter');
    await press(' ');
    await press('ArrowRight');
    expect(store.currentNode?.txt).toBe('晚安');
    await click('fogHarbor.previousChoice');
    await press('1');
    await click('routeReplay.skip');
    expect(store.currentNode?.txt).toBe('开灯吧');
    await click('routeReplay.resume');
    expect(store.currentNode?.txt).toBe('晚安');
  } finally {view.unmount();}
});

it('抵达末尾后复测结句，能从结束页返回新句，路线缓存不保存正文',async()=>{
  setActivePinia(createPinia());
  useProjectStore()._currentProject='demo';
  const store=useSceneStore();
  const open=async(text:string,revision:string)=>{
    api.fetchStoryFile.mockResolvedValue({content:'# 雨夜\n[甲]\n'+text,revision});
    await store.loadStory('结句.arc');
    const view=mount(RouteReplay,{global:{stubs:{teleport:true}}});
    async function click(label:string) {
      await view.findAll('button').find(b=>b.text()===label)!.trigger('click');
      await flushPromises();
    }
    await click('routeReplay.title');
    return {view,click};
  };
  const first=await open('明天见。','before');
  await first.click('fogHarbor.next');
  const {loadCreativeCache,storyReplayKey}=await import('@/utils/creativeLocalCache');
  const key=storyReplayKey(store._currentStoryIdentity()!.key);
  await vi.waitFor(()=>expect(loadCreativeCache<{endingDigest?:string}>(key)?.endingDigest).toBeTruthy());
  expect(JSON.stringify(loadCreativeCache(key))).not.toContain('明天见。');
  first.view.unmount();
  const after=await open('不再见。','after');
  await after.click('routeReplay.retest');
  await vi.waitFor(()=>expect(after.view.text()).toContain('routeReplay.ending.changed'));
  await after.click('routeReplay.ending.read');
  expect(store.currentNode?.txt).toBe('不再见。');
  after.view.unmount();
});

const review = vi.hoisted(() => ({ proposeReplayEdit: vi.fn(), decide: vi.fn() }));
vi.mock('@/services/changes', () => review);
const api = vi.hoisted(() => ({ fetchStoryFile: vi.fn(), saveStory: vi.fn() }));
vi.mock('@/services/api', async () => ({
  ...await vi.importActual<typeof import('@/services/api')>('@/services/api'), ...api,
}));
vi.mock('vue-i18n', async () => ({
  ...await vi.importActual<typeof import('vue-i18n')>('vue-i18n'), useI18n: () => ({ t: (k: string) => k }),
}));

it('回到选择改走分支，跨入口恢复且不会保存正文或执行动作', async () => {
  setActivePinia(createPinia());
  useProjectStore()._currentProject = 'demo';
  const store = useSceneStore();
  const content = `# 港口
[旁白]
出发吗
<choice>
  <opt text="出发">
    [旁白]
    走
    @act light:main
  </opt>
  <opt text="停留">
    [旁白]
    等待
  </opt>
</choice>`;
  api.fetchStoryFile.mockResolvedValue({ content, revision: 'one' });
  await store.loadStory('回看.arc');
  const open = () => mount(RouteReplay, { global: { stubs: { teleport: true } } });
  let view = open();
  async function click(label: string) {
    const action = view.findAll('button').find(b => b.text() === label);
    expect(action, label).toBeDefined();
    await action!.trigger('click');
    await flushPromises();
  }
  await click('routeReplay.title');
  await click('出发');
  expect(store.currentNode?.txt).toBe('走');
  expect(store.nodeParent).toMatchObject({ optn: '出发' });
  expect(view.text()).toContain('light');
  await click('#1 · 出发');
  const history=view.getComponent({name:'RouteReadingHistory'});
  const panel=history.get('details');
  panel.element.open=true;
  await panel.trigger('toggle');
  await history.get('input[type=search]').setValue('走');
  expect(history.text()).toContain('routeReplay.noResult');
  await history.findAll('input[type=checkbox]')[1].setValue(true);
  await history.get('button').trigger('click');
  expect(store.currentNode?.txt).toBe('走');
  await click('fogHarbor.previousChoice');
  await click('routeReplay.resume');
  expect(store.currentNode?.txt).toBe('走');
  await click('fogHarbor.previousChoice');
  await click('routeReplay.tryFork');
  await click('停留');
  expect(store.currentNode?.txt).toBe('等待');
  await view.get('input[placeholder="sandbox.name"]').setValue('另一种结局');
  await click('sandbox.save');
  expect(view.text()).toContain('routeReplay.saved');
  await click('survey.back');
  await click('routeReplay.resume');
  expect(store.currentNode?.txt).toBe('走');
  await click('routeReplay.compare');
  expect(view.text()).toContain('routeReplay.fork');
  expect(store.currentNode?.txt).toBe('走');
  await click('routeReplay.peek');
  expect(store.currentNode?.txt).toBe('出发吗');
  await click('routeReplay.resume');
  expect(store.currentNode?.txt).toBe('等待');
  await click('survey.back');
  expect(store.currentNode?.txt).toBe('走');
  await click('fogHarbor.previousChoice');
  await click('停留');
  await click('fogHarbor.previousChoice');
  expect(store.currentNode?.txt).toBe('出发吗');
  await click('停留');
  expect(store.currentNode?.txt).toBe('等待');
  const survey = view.getComponent({ name: 'RouteSurvey' });
  survey.vm.$emit('preview', [0, null], 1);
  await flushPromises();
  expect(store.currentNode?.txt).toBe('走');
  await click('survey.back');
  expect(store.currentNode?.txt).toBe('等待');
  survey.vm.$emit('preview', [0, null], 1);
  await flushPromises();
  await click('fogHarbor.previousChoice');
  view.unmount();
  view = open();
  await click('routeReplay.title');
  expect(store.currentNode?.txt).toBe('等待');
  view.unmount();
  api.fetchStoryFile.mockResolvedValue({ content: content.replace('停留', '离开'), revision: 'changed' });
  await store.loadStory('回看.arc');
  view = open();
  await click('routeReplay.title');
  await click('routeReplay.retest');
  expect(view.text()).toContain('routeReplay.changed');
  expect(view.text()).toContain('routeReplay.drift.options');
  await click('routeReplay.drift.try');
  await click('离开');
  expect(store.currentNode?.txt).toBe('等待');
  await click('survey.back');
  await click('routeReplay.drift.try');
  await click('出发');
  await click('routeReplay.drift.adopt');
  expect(view.text()).toContain('routeReplay.drift.kept');
  view.unmount();
  api.fetchStoryFile.mockResolvedValue({ content, revision:'one' });
  await store.loadStory('回看.arc');
  view=open();
  await click('routeReplay.title');
  expect(store.currentNode?.txt).toBe('等待');
  await click('fogHarbor.previousChoice');
  expect(view.getComponent(RouteKnowledge).props('retestedFrom')).toBe('');
  expect(store.currentNode?.txt).toBe('出发吗');
  await click('routeReplay.resume');
  view.unmount();
  api.fetchStoryFile.mockResolvedValue({ content: content.replace('等待', '等到天亮'), revision: 'two' });
  await store.loadStory('回看.arc');
  view = open();
  await click('routeReplay.title');
  expect(store.currentNode?.txt).toBe('出发吗');
  expect(view.text()).toContain('fogHarbor.stale');
  await click('routeReplay.retest');
  expect(view.text()).toContain('routeReplay.retested');
  expect(view.text()).toContain('routeReplay.ending.partial');
  expect(view.getComponent(RouteKnowledge).props('retestedFrom')).toBe('one');
  expect(store.currentNode?.txt).toBe('等到天亮');
  await click('fogHarbor.previousChoice');
  view.unmount();
  view = open();
  await click('routeReplay.title');
  expect(store.currentNode?.txt).toBe('出发吗');
  expect(view.getComponent(RouteKnowledge).props('retestedFrom')).toBe('one');
  await click('出发');
  expect(view.getComponent(RouteKnowledge).props('retestedFrom')).toBe('');
  expect(api.saveStory).not.toHaveBeenCalled();
  view.unmount();
});

it('在选中的重复台词提交审阅，采纳后从实际保存稿复测同一分支', async () => {
  setActivePinia(createPinia());
  useProjectStore()._currentProject = 'demo';
  const store = useSceneStore();
  const content = '# 岸\n[旁白]\n选路\n<choice>\n<opt text="左">\n[旁白]\n等我\n</opt>\n<opt text="右">\n[旁白]\n等我\n</opt>\n</choice>';
  api.fetchStoryFile.mockResolvedValueOnce({ content, revision: 'first' });
  await store.loadStory('改句.arc');
  const item = { request_id: 'test', digest: 'd', status: 'pending', proposal: { path: '改句.arc', base: 'first' } };
  review.proposeReplayEdit.mockResolvedValueOnce(item);
  review.decide.mockResolvedValueOnce({ ...item, status: 'committed', revision: 'second' });
  const view = mount(RouteReplay, { global: { stubs: { teleport: true } } });
  async function click(label: string) {
    await view.findAll('button').find(b => b.text() === label)!.trigger('click');
    await flushPromises();
  }
  await click('routeReplay.title');
  await click('右');
  await click('routeReplay.edit');
  await view.get('textarea').setValue('先走');
  await click('routeReplay.submit');
  expect(review.proposeReplayEdit).toHaveBeenCalledWith('demo', expect.objectContaining({
    address: [0, 0, 1, 0], steps: [1], search: '等我', replacement: '先走', base: 'first',
  }));
  expect(store.currentNode?.txt).toBe('等我');
  api.fetchStoryFile.mockResolvedValueOnce({ content: content.replace('等我\n</opt>\n</choice>', '先走\n</opt>\n</choice>'), revision: 'second' });
  await click('routeReplay.apply');
  expect(review.decide).toHaveBeenCalledWith('demo', item, 'apply', [0]);
  expect(store.currentNode?.txt).toBe('先走');
  expect(view.getComponent(RouteKnowledge).props('retestedFrom')).toBe('first');
  await click('fogHarbor.previousChoice');
  await click('左');
  expect(store.currentNode?.txt).toBe('等我');
  expect(api.saveStory).not.toHaveBeenCalled();
  view.unmount();
});
