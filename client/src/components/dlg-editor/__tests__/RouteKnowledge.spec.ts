import { beforeEach, expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import { createPinia, setActivePinia } from 'pinia';
import { useSceneStore } from '../../stores/sceneStore';
import { useProjectStore } from '../../stores/projectStore';
import { buildCreativeCacheKey, saveCreativeCache } from '@/utils/creativeLocalCache';
import {lineBrief,lineCandidate,negotiate} from '@/services/roleRehearsal';
import RouteKnowledge from '../RouteKnowledge.vue';

const send = vi.hoisted(() => vi.fn());
vi.mock('@/services/apiClient', async () => ({
  ...await vi.importActual<typeof import('@/services/apiClient')>('@/services/apiClient'), fetchWithAuth: send,
}));
vi.mock('vue-i18n', async () => ({
  ...await vi.importActual<typeof import('vue-i18n')>('vue-i18n'), useI18n: () => ({ t: (k: string) => k }),
}));

const props = { revision: 'one', steps: [null], index: 1,
  cursors: [0, 1].map(index => ({ scene: 0, frames: [{ index }] })) };

beforeEach(() => {
  setActivePinia(createPinia());
  localStorage.clear();
  send.mockReset();
  useProjectStore()._currentProject = 'demo';
  useSceneStore().currentFilePath = 'story.arc';
});

async function annotate(revision = 'one') {
  const view = mount(RouteKnowledge, { props: { ...props, revision, trace: 'same' } });
  const fields = view.findAll('input');
  await fields[0].setValue('南星');
  await fields[1].setValue('口令');
  const click = (label: string) => view.findAll('button').find(b => b.text().includes(label))!.trigger('click');
  await click('routeKnowledge.add');
  return { view, click };
}

it('固定路线独立保留原标注，删除后的影响可以定位到当前路线', async () => {
  const { view, click } = await annotate();
  await click('routeFacts.pin');
  await click('routeKnowledge.remove');
  expect(send).not.toHaveBeenCalled();
  send.mockResolvedValueOnce(Response.json({
    revision: 'one', state: 'line', next_offset: null, conflicts: 0, unknowns: 1, stops: [],
    impacts: [{
      character: '南星', fact: '口令', perspective: 'belief', group: 'unknown', baseline_step: 1,
      current_step: 1, shared: false,
      baseline: { first_step: 0, evidence_step: 0, known: true, basis: '旧信', uses: 1 },
      current: { first_step: null, evidence_step: null, known: null, basis: '', uses: 1 },
    }],
  }));
  await click('routeFacts.compare');
  await flushPromises();
  const sent = JSON.parse(send.mock.calls[0][1].body);
  expect(sent.notes).toEqual([]);
  expect(sent.baseline.notes[0].fact).toBe('口令');
  expect(view.text()).toContain('旧信');
  await click('routeFacts.affected');
  expect(view.emitted('seek')).toEqual([[1]]);
  view.unmount();
});

it('只复制当前时点的共有事实，不复制其他路线或报告内容', async () => {
  const { view, click } = await annotate();
  const writeText = vi.fn();
  vi.stubGlobal('navigator', { clipboard: { writeText } });
  try {
    await click('routeFacts.pin');
    await view.setProps({ index: 0 });
    const writing = { scope: 'common', through_step: 0, revision: 'one', shared: [{ fact: '雾港' }],
      current: [], uncertain: [], needs_route: true };
    send.mockResolvedValueOnce(Response.json({ writing, impacts: ['其他路线的秘密'] }));
    await click('routeFacts.copyCommon');
    await flushPromises();
    expect(JSON.parse(send.mock.calls[0][1].body).steps).toEqual([]);
    expect(JSON.parse(writeText.mock.calls[0][0])).toEqual(writing);
  } finally {
    vi.unstubAllGlobals();
    view.unmount();
  }
});

it('对戏只保留当前已知信念，切换时点清空，不自动复制或落盘',async()=>{
  const {view,click}=await annotate();
  const writeText=vi.fn();
  vi.stubGlobal('navigator',{clipboard:{writeText}});
  try {
    const note={perspective:'belief',character:'甲',fact:'港口关闭',basis:'不应传给角色的批注',known:true,source_step:0};
    const writing={scope:'current',through_step:1,revision:'one',needs_route:false,
      current:[note,{...note,character:'乙',fact:'还有一艘船'},
        {...note,fact:'未来',source_step:2},{...note,fact:'否认',known:false},
        {...note,fact:'作者知道',perspective:'canon'},{...note,fact:'传闻',basis:''}],
      shared:[{...note,fact:'另一条线'}],uncertain:[{...note,fact:'待核实'}]};
    send.mockResolvedValueOnce(Response.json({writing}));
    await click('rolePlay.open');
    await flushPromises();
    const content=view.text();
    expect(content).toContain('港口关闭');
    expect(content).toContain('还有一艘船');
    for (const word of ['未来','否认','作者知道','传闻','另一条线','待核实',note.basis]) expect(content).not.toContain(word);
    expect(writeText).not.toHaveBeenCalled();
    const reply=view.findAll('label').find(label=>label.text().includes('rolePlay.return'))!;
    await reply.get('input[type="checkbox"]').setValue(true);
    await view.findAll('button').find(b=>b.text()==='rolePlay.copy')!.trigger('click');
    expect(writeText.mock.calls[0][0]).toBe('[乙]\nrolePlay.return');
    await click('rolePlay.rewrite');
    await view.get('.draft textarea').setValue('你真的想听吗？');
    await click('rolePlay.agent');
    expect(view.get('.excerpt').text()).toContain('你真的想听吗？');
    expect(view.get('.excerpt').text()).not.toContain('还有一艘船');
    await click('rolePlay.copyRequest');
    expect(writeText.mock.calls[1][0]).toContain('你真的想听吗？');
    expect(writeText.mock.calls[1][0]).not.toContain('还有一艘船');
    const actions=view.findAll('button').filter(b=>b.text()==='rolePlay.agent');
    await actions[1].trigger('click');
    const first=view.get('.scope input');
    expect(view.get('.excerpt').text()).toContain('你真的想听吗？');
    await first.setValue(false);
    await view.findAll('.scope input').at(-1)!.setValue(true);
    await click('rolePlay.copyRequest');
    const copied=writeText.mock.calls[2][0];
    expect(JSON.parse(copied.slice(copied.indexOf('{')))).toMatchObject({heard:[],line:{speaker:'B'}});
    expect(view.get('.excerpt').text()).not.toContain('你真的想听吗？');
    await click('rolePlay.swap');
    expect(view.text()).not.toContain('你真的想听吗？');
    await view.setProps({index:0});
    expect(view.text()).not.toContain('港口关闭');
    expect(send).toHaveBeenCalledTimes(1);
  } finally {
    vi.unstubAllGlobals();
    view.unmount();
  }
});

it('委托只带当次公开对白与前文，不带底牌、后文和其他字段',()=>{
  const lines=[
    {speaker:'甲',text:'你先说。',fact:'甲的秘密'},
    {speaker:'乙',text:'无可奉告。',basis:'乙的批注'},
    {speaker:'甲',text:'明天见。'},
  ];
  expect(JSON.parse(lineBrief(lines,1,'urgent'))).toEqual({
    format:'sparkarc.rehearsal.line.v1',tone:'urgent',
    heard:[{speaker:'甲',text:'你先说。'}],line:{speaker:'乙',text:'无可奉告。'},
  });
  expect(lineBrief(lines,3,'wry')).toBe('');
  const request=lineBrief(lines,1,'urgent');
  const response={schema_version:'1',command:'agent.line',status:'completed',
    data:{request:JSON.parse(request),status:'completed',candidate:'没什么好说的。'}};
  const read=(brief:string)=>lineCandidate(JSON.stringify(response),brief);
  expect(read(request)).toBe(response.data.candidate);
  expect(read(lineBrief(lines,1,'wry'))).toBeNull();
  expect(read(lineBrief([{speaker:'甲',text:'已改'},lines[1]],1,'urgent'))).toBeNull();
  response.data.status='cancelled';
  expect(read(request)).toBeNull();
  response.data.status='completed';
  response.data.candidate='多行\n对白';
  expect(read(request)).toBeNull();
});

it('交换条件独立，守口与僵持不泄漏底牌',()=>{
  const a={name:'甲',fact:'甲的底牌',step:1};
  const b={name:'乙',fact:'乙的底牌',step:2};
  const quiet=negotiate({card:a,tactic:'wait'},{card:b,tactic:'hold'});
  expect(quiet.every(line=>!line.fact)).toBe(true);
  const trade=negotiate({card:a,tactic:'wait'},{card:b,tactic:'offer'});
  expect(trade.map(line=>line.fact)).toEqual([undefined,b.fact,a.fact]);
  const one=negotiate({card:a,tactic:'offer'},{card:b,tactic:'hold'});
  expect(one.map(line=>line.fact)).toEqual([a.fact,undefined]);
});

it('删除预览不会改写标注，改稿后旧证据只读且不参与检查', async () => {
  const { view, click } = await annotate();
  send.mockResolvedValueOnce(Response.json({ revision: 'one', state: 'line', stops: [], impacts: [] }));
  await click('routeFacts.preview');
  await flushPromises();
  const data = JSON.parse(send.mock.calls[0][1].body);
  expect(data.notes).toEqual([]);
  expect(data.baseline.notes).toHaveLength(1);
  await click('common.cancel');
  expect(view.text()).toContain('口令');
  view.unmount();
  const revised = mount(RouteKnowledge, { props: { ...props, previousVersion: 'one', revision: 'two' } });
  expect(revised.text()).toContain('routeFacts.staleTip');
  expect(revised.text()).toContain('口令');
  expect(revised.text()).not.toContain('routeKnowledge.prefill');
  expect(revised.findAll('button').find(b => b.text() === 'routeKnowledge.run')?.attributes('disabled')).toBeDefined();
  revised.unmount();
});

it('显式检查后才发送标注，结果可定位证据且跨版本隔离', async () => {
  const { view, click } = await annotate();
  expect(send).not.toHaveBeenCalled();
  send.mockResolvedValueOnce(Response.json({
    revision: 'one', state: 'line', next_offset: null, conflicts: 1, unknowns: 0,
    stops: [{ step: 1, address: [0, 1], observations: [
      { character: '南星', fact: '口令', result: 'conflict', evidence_step: 0, basis: '在栈桥' },
    ] }],
  }));
  await click('routeKnowledge.run');
  await flushPromises();
  const sent = JSON.parse(send.mock.calls[0][1].body);
  expect(sent.notes).toEqual([{ address: [0, 1], kind: 'requires', character: '南星', fact: '口令', basis: '' }]);
  expect(view.text()).toContain('在栈桥');
  await click('routeKnowledge.source');
  expect(view.emitted('seek')).toEqual([[0]]);
  view.unmount();
  const same = mount(RouteKnowledge, { props });
  expect(same.text()).toContain('南星');
  same.unmount();
  const next = mount(RouteKnowledge, { props: { ...props, revision: 'two' } });
  expect(next.text()).not.toContain('南星');
  next.unmount();
});

it('存储写入失败仍保留本次标注并明确提示', async () => {
  const quota = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('quota'); });
  try {
    const { view } = await annotate();
    expect(view.text()).toContain('fogHarbor.unavailable');
    expect(view.text()).toContain('南星');
    view.unmount();
  } finally {
    quota.mockRestore();
  }
});

it('手动跟踪上一版冲突，只有同一路线的新证据才允许确认关闭', async () => {
  function reply(revision: string, result: string, basis: string) {
    send.mockResolvedValueOnce(Response.json({
      revision, state: 'line', next_offset: null, conflicts: Number(result === 'conflict'), unknowns: 0,
      stops: [{ step: 1, address: [0, 1], observations: [
        { character: '南星', fact: '口令', result, evidence_step: 0, basis },
      ] }],
    }));
  }
  const first = await annotate();
  reply('one', 'conflict', '没有听到');
  await first.click('routeKnowledge.run');
  await flushPromises();
  await first.click('routeKnowledge.track');
  first.view.unmount();
  const next = await annotate('two');
  expect(next.view.text()).toContain('没有听到');
  for (const [result, basis] of [['exception', '作者故意'], ['valid', ''], ['valid', '信里写着']]) {
    reply('two', result, basis);
    await next.click('routeKnowledge.run');
    await flushPromises();
    expect(next.view.text().includes('routeKnowledge.resolve')).toBe(basis === '信里写着');
  }
  await next.view.setProps({ trace: 'different' });
  expect(next.view.text()).not.toContain('routeKnowledge.resolve');
  await next.view.setProps({ trace: 'same' });
  await next.click('routeKnowledge.resolve');
  next.view.unmount();
  const history = mount(RouteKnowledge, { props: { ...props, revision: 'three', trace: 'same' } });
  expect(history.text()).toContain('routeKnowledge.closed');
  expect(history.text()).toContain('信里写着');
  expect(history.text()).toContain('没有听到');
  history.unmount();
});

it('旧稿仅作逐句参考，例外和其他分支不迁移，确认后才使用新版标注', async () => {
  const identity = useSceneStore()._currentStoryIdentity()!;
  const key = buildCreativeCacheKey('route-notes', encodeURIComponent(identity.key), 'one');
  const note = { character: '南星', fact: '口令', kind: 'denied', address: [0, 1], basis: '独自拆信' };
  saveCreativeCache(key, [
    note, { ...note, kind: 'exception', prefix: [null], basis: '梦境' },
    { ...note, address: [2, 1], basis: '其他路线' },
  ]);
  const view = mount(RouteKnowledge, { props: { ...props, revision: 'two', retestedFrom: 'one', index: 0 } });
  const button = (label: string) => view.findAll('button').find(b => b.text().includes(label))!;
  expect(view.text()).toContain('独自拆信');
  expect(view.text()).not.toContain('梦境');
  expect(view.text()).not.toContain('其他路线');
  expect(button('routeKnowledge.prefill').attributes('disabled')).toBeDefined();
  await button('#2').trigger('click');
  expect(view.emitted('seek')).toEqual([[1]]);
  await view.setProps({ index: 1 });
  await button('routeKnowledge.prefill').trigger('click');
  expect(button('routeKnowledge.run').attributes('disabled')).toBeDefined();
  expect(send).not.toHaveBeenCalled();
  const basis = view.findAll('input').find(field => field.element.value === '独自拆信')!;
  await basis.setValue('南星一直留在岸上');
  await button('routeKnowledge.add').trigger('click');
  expect(view.text()).not.toContain('routeKnowledge.prefill');
  send.mockResolvedValueOnce(Response.json({ revision: 'two', state: 'line', stops: [], conflicts: 0, unknowns: 0 }));
  await button('routeKnowledge.run').trigger('click');
  await flushPromises();
  expect(JSON.parse(send.mock.calls[0][1].body)).toMatchObject({
    revision: 'two', notes: [{ ...note, basis: '南星一直留在岸上' }],
  });
  view.unmount();
});
