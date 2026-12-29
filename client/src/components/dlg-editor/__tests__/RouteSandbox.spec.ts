import { expect, it, vi } from 'vitest';
import { mount, flushPromises } from '@vue/test-utils';
import RouteBag from '../RouteBag.vue';
import {adjustCount} from '@/services/routeKnowledge';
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

it('记下整条路线后沿用原开局比较，指回第一次不同的访问',async({onTestFinished})=>{
  onTestFinished(()=>{request.mockReset();localStorage.clear();});
  request.mockReset();
  const path={steps:[null],index:1,cursors:[{scene:0,frames:[{index:0}]}]};
  const reply=(revision:string,after:string)=>({ok:true,json:async()=>({
    revision,state:'end',stops:[],outcomes:{limited:false,entries:[
      {step:0,kind:'variable',key:'钥匙',before:'0',after,arguments_digest:null},
    ]},
  })});
  let view=mount(RouteSandbox,{props:{revision:'a',...path}});
  const click=async(name:string)=>{
    await view.findAll('button').find(b=>b.text().startsWith('outcome.'+name))!.trigger('click');
    await flushPromises();
  };
  await view.findAll('textarea')[0].setValue('{"钥匙":0}');
  request.mockResolvedValueOnce(reply('a','1'));
  await click('run');
  await click('save');
  view.unmount();
  view=mount(RouteSandbox,{props:{revision:'b',...path}});
  await view.findAll('textarea')[0].setValue('{"钥匙":5}');
  request.mockResolvedValueOnce(reply('b','2'));
  await click('compare');
  expect(JSON.parse(request.mock.calls[1][1].body)).toMatchObject({
    track_outcomes:true,revision:'b',sandbox:{variables:{钥匙:0}},
  });
  expect(view.text()).toContain('0 → 1');
  expect(view.text()).toContain('0 → 2');
  const task=JSON.parse(view.get<HTMLTextAreaElement>('textarea[readonly]').element.value.split('\n\n').at(-1)!);
  expect(task).toMatchObject({step:0,previous:{revision:'a',entry:{after:'1'}},
    recording:{revision:'b',steps:[null],sandbox:{variables:{钥匙:0}}}});
  expect(JSON.stringify(task)).not.toContain('潮声');
  await click('first');
  expect(view.emitted('seek')).toEqual([[0]]);
  await view.setProps({steps:[]});
  expect(view.text()).toContain('outcome.mismatch');
  expect(view.text()).not.toContain('outcome.first');
  view.unmount();
});

it('临时补给和插入事件可以逐步撤回，不改原开局和排队事件',async({onTestFinished})=>{
  request.mockReset();
  onTestFinished(()=>{request.mockReset();});
  const view=mount(RouteSandbox,{props:{
    revision:'t',steps:[null],index:1,cursors:[{scene:0,frames:[{index:0}]}],
  }});
  const [stock,events]=view.findAll('textarea');
  await stock.setValue('{"票":1}');
  await events.setValue('晚钟');
  const click=async(key:string)=>{
    await view.findAll('button').find(btn=>btn.text().startsWith('outcome.'+key))!.trigger('click');
    await flushPromises();
  };
  const paused=(trial:unknown)=>Response.json({revision:'t',state:'line',stops:[],paused_at:0,
    pause:{},outcomes:{entries:[],limited:false},trial});
  request.mockResolvedValueOnce(paused({key:'票',count:3,insert_at:null}))
    .mockResolvedValueOnce(paused({key:'开门',count:null,insert_at:0}))
    .mockResolvedValueOnce(Response.json({revision:'t',state:'end',stops:[],outcomes:{entries:[],limited:false}}));
  await click('run');
  await click('tryCount');
  await click('tryEvent');
  expect(JSON.parse(request.mock.calls[2][1].body).sandbox).toEqual({variables:{票:3},events:['开门','晚钟']});
  expect(view.text()).toContain('outcome.end');
  expect(stock.element.value).toBe('{"票":1}');
  expect(events.element.value).toBe('晚钟');
  await click('undo');
  expect(view.text()).toContain('outcome.tryEvent');
  await click('undo');
  expect(view.text()).not.toContain('outcome.temporary');
  expect(request).toHaveBeenCalledTimes(3);
  view.unmount();
});

it('按当前访问试算并定位缺失输入，重填后丢弃旧响应', async () => {
  const props = {
    revision: 'v1', steps: [null, null, null], index: 1,
    cursors: [0, 1, 2].map(index => ({ scene: 0, frames: [{ index }] })),
  };
  const view = mount(RouteSandbox, { props });
  const [variables, events] = view.findAll('textarea');
  await variables.setValue('bad');
  await view.findAll('button').find(btn=>btn.text()==='sandbox.run')!.trigger('click');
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
  await view.findAll('button').find(btn=>btn.text()==='sandbox.run')!.trigger('click');
  await flushPromises();
  expect(JSON.parse(request.mock.calls[0][1].body)).toEqual({
    revision: 'v1', format: 'sparkarc.route.v1', steps: [null, null],
    sandbox: { variables: { score: 1 }, events: ['bell', 'rain'] },
  });
  expect(view.text()).toContain('stone');
  await view.findAll('button').find(btn=>btn.text()==='sandbox.seek')!.trigger('click');
  expect(view.emitted('seek')).toEqual([[0]]);
  let finish!: (value: typeof response) => void;
  request.mockReturnValueOnce(new Promise(resolve => { finish = resolve; }));
  await view.findAll('button').find(btn=>btn.text()==='sandbox.run')!.trigger('click');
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
  await view.get('input[placeholder="sandbox.name"]').setValue('潮声');
  await click('sandbox.save');
  await view.get('input[placeholder="sandbox.name"]').setValue('潮声');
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


it('背包按剧本提示数量，保留其他类型的状态，同一事件可重复加入',async()=>{
  const bag=mount(RouteBag,{props:{
    scenes:[{scene:'门前',guide:'',intro:'',thought:'',dia:[],conditions:{var:'票',op:'>=',value:2},trigger_event:'敲门'}],
    played:'',values:'{"现身":true}',events:'敲门',
  }});
  const click=(label:string)=>bag.findAll('button').find(button=>button.text()===label)!.trigger('click');
  await click('× 2');
  expect(JSON.parse(String(bag.emitted('update:values')![0][0]))).toEqual({现身:true,票:2});
  await click('敲门');
  expect(bag.emitted('update:events')).toEqual([['敲门\n敲门']]);
  expect(adjustCount('{"票":0}', '票', null)).toBe('{}');
  expect(adjustCount('{}', '票', 0)).toBe('{"票":0}');
  expect(adjustCount('{"票":"有"}','票',1)).toBeNull();
  expect(adjustCount('{"票":','票',0)).toBeNull();
  expect(adjustCount('{}','票',2147483648)).toBeNull();
  expect(adjustCount('{}','__proto__',1)).toBe('{"__proto__":1}');
  bag.unmount();
});
