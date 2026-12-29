import { fetchWithAuth } from '@/services/apiClient';
import VoiceHandoff from '../VoiceHandoff.vue';
import { downloadBlob } from '@/utils/downloadBlob';
import { flushPromises, mount } from '@vue/test-utils';
import { nextTick } from 'vue';
import { afterEach, expect, it, vi } from 'vitest';
import { rehearsalClips, voiceRoutes } from '@/services/clipTimes';
import { gameCaptions, voiceRequest, type VoiceMap } from '@/services/gameVoice';
import type { SavedExcerpt } from '@/services/excerptDrafts';
import { compileExcerpt } from '@/services/excerptScene';
import { recordingRows } from '@/services/recordingSheet';
import ExcerptStage from '../ExcerptStage.vue';

vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));
vi.mock('@/services/apiClient', () => ({ fetchWithAuth: vi.fn() }));
vi.mock('@/utils/downloadBlob', () => ({ downloadBlob: vi.fn() }));
afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it('按原句、说话人和分支匹配，保留无录音行的位置', () => {
  const rows = recordingRows({ text: '雨停了\n开门', version: 1, speaker: '澄', fork: false, branches: [],
    cues: [{ key: 'a', line: 1, takes: {} }] }, 'zh-cn');
  const file = new File(['voice'], 'a.wav');
  const take = { source: '开门', speaker: '澄', track: 'main', file };
  const clips = new Map([['a', take]]);
  expect(rehearsalClips(rows, 'main', clips)).toEqual([undefined, file]);
  expect(rehearsalClips(rows, 'choice:留下', clips)[1]).toBeUndefined();
  for (const patch of [{ speaker: '沐' }, { source: '关门' }, { stale: true }]) {
    expect(rehearsalClips([{ ...rows[1], ...patch }], 'main', clips)[0]).toBeUndefined();
  }
});

it('声音结束才换句，换路线后旧事件无效，听排停止即释放本地地址', async () => {
  vi.useFakeTimers();
  const revoke = vi.fn();
  vi.stubGlobal('URL', class extends URL {
    static createObjectURL = vi.fn(() => 'blob:test');
    static revokeObjectURL = revoke;
  });
  const players: FakeAudio[] = [];
  class FakeAudio {
    constructor() { players.push(this); }
    play = vi.fn(async () => {});
    pause = vi.fn();
    removeAttribute = vi.fn();
    onended?: () => void;
    onerror?: () => void;
  }
  vi.stubGlobal('Audio', FakeAudio);
  const file = new File(['voice'], 'a.wav');
  const scenes = compileExcerpt('渡口', '澄', '雨停了\n开门', [
    { label: '留下', outcome: '等到天亮' }, { label: '离开', outcome: '末班船' },
  ])!.scenes;
  const view = mount(ExcerptStage, { props: { scenes } });
  view.vm.rehearse(0, 1, null, [file, file]);
  await nextTick();
  await vi.advanceTimersByTimeAsync(5000);
  expect(view.text()).toContain('雨停了');
  players[0].onended!();
  await nextTick();
  expect(view.text()).toContain('开门');
  const late = players[1].onended!;
  view.vm.rehearse(0, 0, 1, [file]);
  await nextTick();
  expect(players[1].pause).toHaveBeenCalled();
  late();
  await nextTick();
  expect(view.text()).toContain('末班船');
  expect(players[2].pause).not.toHaveBeenCalled();
  players[2].onerror!();
  await nextTick();
  expect(view.text()).toContain('listen.playError');
  expect(revoke).toHaveBeenCalledTimes(3);
  view.vm.rehearse(0, 1, null, [file, file]);
  await nextTick();
  view.unmount();
  expect(revoke).toHaveBeenCalledTimes(4);
});

it('连听走指定路线，事件确认前不会越过门槛或串入另一选项', async () => {
  vi.useFakeTimers();
  const branches = [
    { label: '留下', outcome: '看日出' },
    { label: '离开', outcome: '走向渡口', consequence: { cost: '', reward: '信', event: '汽笛', text: '收到来信' } },
  ];
  const item = { version: 1, speaker: '', text: '天亮之前', fork: true, branches,
    cues: [{ key: 'stay', track: 'choice:留下', line: 0, takes: {} }] };
  const file = new File(['voice'], 'stay.wav');
  const plans = voiceRoutes(item, 'zh-cn', new Map([['stay', {
    speaker: '', source: '看日出', track: 'choice:留下', file,
  }]]));
  expect(plans[0].voiced).toBe(1);
  expect(plans[1].voiced).toBe(0);
  expect(plans[1].gaps.map(gap => gap.phase)).toEqual(['main', 'choice', 'after']);
  const scenes = compileExcerpt('渡口', '', item.text, branches)!.scenes;
  const view = mount(ExcerptStage, { props: { scenes } });
  view.vm.rehearseRoute(plans[1].route);
  await nextTick();
  await vi.advanceTimersByTimeAsync(30000);
  expect(view.text()).toContain('走向渡口');
  expect(view.text()).toContain('listen.wait');
  expect(view.text()).not.toContain('收到来信');
  await view.get('.next').trigger('click');
  expect(view.text()).toContain('收到来信');
  await vi.advanceTimersByTimeAsync(10000);
  expect(view.emitted('rehearsed')).toHaveLength(1);
  view.unmount();
});

it('游戏配音委托仅关联选中路线，不发送音频、文件名和演员资料', () => {
  const item = { id: 'demo', version: 1, text: '到站', speaker: '', fork: true,
    branches: [{ label: '回家', outcome: '好' }, { label: '留下', outcome: '好' }],
    cues: [{ line: 0, key: 'b', track: 'choice:留下', takes: { zh: {
      source: '好', speaker: '', actor: '私人姓名', translation: '', pronunciation: '', duration_ms: null,
    } } }],
  } as unknown as SavedExcerpt;
  const file = new File(['voice'], 'secret.wav');
  const result = voiceRequest('arc', { id: '2', choices: ['留下'] }, item, 'zh',
    new Map([['b', { file, source: '好', speaker: '', track: 'choice:留下' }]]));
  expect(result.rows).toEqual([
    { key:null, track:'main', source:'到站', speaker:'', review:false, selected:false },
    { key:'b', track:'choice:留下', source:'好', speaker:'', review:false, selected:true },
  ]);
});

it('一次核对全部路线，单条失败时不下载不完整的位置表', async () => {
  const item = { id:'demo', version:1, text:'到站', speaker:'', fork:true, branches:[
    { label:'回家', outcome:'晚安' }, { label:'留下', outcome:'晚安' },
  ] } as unknown as SavedExcerpt;
  const routes = item.branches.map((row,i) => ({ id:String(i), choices:[row.label] }));
  const view = mount(VoiceHandoff, { props:{ item, language:'zh', clips:new Map(), draft:{ arc:'剧本', routes } } });
  (view.get('details').element as HTMLDetailsElement).open = true;
  await view.get('details').trigger('toggle');
  await view.get('select').setValue('-1');
  const map = { revision:'abc', language:'zh', slots:[{ step:0,status:'missing' }] };
  const fetch = vi.mocked(fetchWithAuth);
  fetch.mockResolvedValueOnce(Response.json(map)).mockResolvedValueOnce(new Response('',{status:422}));
  await view.get('button').trigger('click');
  await flushPromises();
  expect(view.findAll('button')).toHaveLength(1);
  expect(view.text()).toContain('voiceMap.error');
  fetch.mockResolvedValueOnce(Response.json(map)).mockResolvedValueOnce(Response.json(map));
  await view.get('button').trigger('click');
  await flushPromises();
  expect(view.findAll('section')).toHaveLength(2);
  await view.findAll('button')[1].trigger('click');
  expect(downloadBlob).toHaveBeenCalledWith(expect.any(Blob), 'SparkArc.zh.all.voice-map.json');
  await view.get('select').setValue('0');
  expect(view.findAll('section')).toHaveLength(0);
  view.unmount();
});

it('字幕独立于配音交付，共用开场去重、跳过过期译文，拒绝混版或冲突的位置', () => {
  const take = { source:'同一句', speaker:'', actor:'私人姓名', translation:'Hello', pronunciation:'秘密', duration_ms:null };
  const item = { id:'x', version:1, text:'同一句', speaker:'', fork:true, branches:[
    {label:'回家',outcome:'同一句'}, {label:'留',outcome:'同一句'},
  ], cues:[
    { key:'a',line:0,takes:{en:take} },
    { key:'b',line:0,track:'choice:回家',takes:{en:{...take,source:'旧版',translation:'Old'}} },
    { key:'c',line:0,track:'choice:留',takes:{en:{...take,translation:'Stay'}} },
  ] } as unknown as SavedExcerpt;
  const map = (at:number,key:string):VoiceMap => ({ format:'sparkarc.voice-map.v1', excerpt:'x', version:1,
    revision:'a'.repeat(64), language:'en', slots:[
      { at:0,step:0,phase:'main',key:'a',status:'missing' },
      { at,step:1,phase:'choice',key,status:'missing' },
    ] });
  const report = gameCaptions(item,'en',[map(1,'b'),map(2,'c')]);
  expect(report?.total).toBe(3);
  expect(report?.file.lines).toEqual([{at:0,text:'Hello'},{at:2,text:'Stay'}]);
  expect(JSON.stringify(report)).not.toMatch(/秘密|私人姓名|同一句|Old/);
  expect(gameCaptions(item,'en',[map(1,'b'),map(1,'c')])).toBeNull();
  expect(gameCaptions(item,'en',[{...map(1,'b'),version:2}])).toBeNull();
});
