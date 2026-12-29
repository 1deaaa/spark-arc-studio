import { expect, it, vi } from 'vitest';
import { flushPromises, mount } from '@vue/test-utils';
import ProfilePassages from '../RelatedPassages.vue';
import type { ChangeItem } from '@/services/changes';

const api = vi.hoisted(() => ({ send: vi.fn(), open: vi.fn() }));
vi.mock('@/services/apiClient', () => ({ fetchWithAuth: api.send }));
vi.mock('@/components/stores/fileStore', () => ({
  useFileStore: () => ({ activeFormatFilter: 'novel', openVerifiedManuscript: api.open }),
}));
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key }) }));
vi.mock('@/components/controls', () => ({ UiButton: { template: '<button><slot/></button>' } }));

const item: ChangeItem = {
  source: 'native', status: 'pending', request_id: 'id', digest: 'digest',
  impact: { kind: 'character', character_name: '林', lines: 2, dialogues: [], actions: 0, options: 0, visuals: 0, jumps: 0 },
  proposal: { base: 'v1', path: 'character:7', edits: [
    { search: '十六岁', replacement: '十七岁' }, { search: '海边', replacement: '山里' },
  ] },
};
function page(word: string, next: string | null = null, skipped = ['风.md']) {
  const hit = { format: 'novel', matched: word, path: '海.__spark__.md', display_path: '海.md',
    before: '她才', after: '。', offset: 2, unit_id: 'one', revision: 'v1' };
  return { ok: true, json: async () => ({ items: [hit, { ...hit, offset: 90 },
    { ...hit, path: '夜.arc', display_path: '夜', format: 'arc',
      arc: { scene: '渡口', speaker: '青', choices: ['离开', '折返'], kind: 'dialogue', scene_index: 0, ordinal: 2, start: 0, length: 6 } }], scanned: 2, skipped, next_cursor: next }) };
}

it('按需查小说和剧本，合并同章上下文，按当前编辑格式和稳定身份打开', async () => {
  api.send.mockReset().mockResolvedValueOnce(page('十六岁', '2:9')).mockResolvedValueOnce(page('十六岁', null, []));
  const view = mount(ProfilePassages, { props: { project: '城', item, writer: true } });
  const button = (key: string) => view.findAll('button').find(b => b.text().includes(key))!;
  expect(api.send).not.toHaveBeenCalled();
  await button('checkPassages').trigger('click');
  await flushPromises();
  expect(JSON.parse(api.send.mock.calls[0][1].body)).toEqual({ query: '十六岁', scope: 'all', cursor: '0:0', windows: 3 });
  expect(view.text()).toContain('她才十六岁。');
  expect(view.text()).toContain('风.md');
  expect(view.text()).toMatch(/渡口.*离开.*折返.*青/);
  expect(view.findAll('header')).toHaveLength(2);
  expect(view.findAll('button').filter(b => b.text().includes('openCurrent'))).toHaveLength(1);
  await button('novelSearch.more').trigger('click');
  await flushPromises();
  expect(JSON.parse(api.send.mock.calls[1][1].body).cursor).toBe('2:9');
  expect(view.text()).toContain('风.md');
  api.open.mockResolvedValueOnce(false).mockResolvedValueOnce(true);
  await button('openCurrent').trigger('click');
  await flushPromises();
  expect(api.open).toHaveBeenCalledWith('城', { path: '海.md', unitId: 'one', revision: 'v1' }, expect.anything());
  expect(view.emitted('opened')).toBeUndefined();
  expect(view.text()).toContain('openFailed');
  await button('openCurrent').trigger('click');
  await flushPromises();
  expect(view.emitted('opened')).toHaveLength(1);
  view.unmount();
});

it('正文审批后仍可精确复查其他章节，不把正文当成先行设定',async()=>{
  api.send.mockReset().mockResolvedValueOnce(page('十六岁'));
  const entry:ChangeItem={...item,status:'committed',selected:[0,1],
    impact:{...item.impact!,kind:'novel',character_name:undefined}};
  const view=mount(ProfilePassages,{props:{project:'城',item:entry}});
  await view.get('button').trigger('click');
  await flushPromises();
  expect(view.text()).toContain('她才十六岁');
  expect(view.text()).not.toContain('reviewDesk.tryChapter');
  expect(view.text()).not.toContain('reviewDesk.tryDialogue');
  view.unmount();
});

it('大纲先查变化短语，改动只带入作者选中的位置',async()=>{
  api.send.mockReset().mockResolvedValueOnce(page('白桦镇'));
  const draft: ChangeItem={...item,status:'committed',selected:[0],
    impact:{...item.impact!,kind:'outline',character_name:undefined,lines:1},
    proposal:{path:'setting:outline',base:'v1',edits:[{search:'他住在白桦镇。',replacement:'他住在远帆港。'}]}};
  const view=mount(ProfilePassages,{props:{project:'城',item:draft,phrases:{0:{search:'白桦镇',replacement:'远帆港'}}}});
  const click=async(key:string)=>view.findAll('button').find(b=>b.text().includes(key))!.trigger('click');
  await click('checkPassages');
  await flushPromises();
  expect(JSON.parse(api.send.mock.calls[0][1].body).query).toBe('白桦镇');
  await click('tryChapter');
  await view.findAll('input[type=checkbox]')[0].setValue(true);
  expect(view.get('ins').text()).toBe('远帆港');
  await click('submitPassages');
  expect(view.emitted('submit')?.[0][0]).toMatchObject({requires:['id'],edits:[{search:'白桦镇',replacement:'远帆港',offset:2}]});
  view.unmount();
});

it('仅为已完整采纳的设定提供小说试改，逐处勾选后仅送出所选位置', async () => {
  api.send.mockReset().mockResolvedValueOnce(page('十六岁'));
  const view = mount(ProfilePassages, { props: { project: '城', item: { ...item, status: 'committed', selected: [0] } } });
  const buttons = (key: string) => view.findAll('button').filter(b => b.text().includes(key));
  await buttons('checkPassages')[0].trigger('click');
  await flushPromises();
  expect(buttons('tryChapter')).toHaveLength(0);
  await view.setProps({ item: { ...item, status: 'committed', selected: [0, 1] } });
  expect(buttons('tryChapter')).toHaveLength(1);
  await buttons('tryChapter')[0].trigger('click');
  expect(view.findAll('ins')).toHaveLength(0);
  await view.findAll('input[type=checkbox]')[1].setValue(true);
  expect(view.get('ins').text()).toBe('十七岁');
  expect(view.emitted('submit')).toBeUndefined();
  await buttons('submitPassages')[0].trigger('click');
  expect(view.emitted('submit')?.[0][0]).toMatchObject({
    path: '海.__spark__.md', base: 'v1', requires: ['id'],
    edits: [{ search: '十六岁', replacement: '十七岁', offset: 90 }],
  });
  view.unmount();
});

it('剧本只勾选对白，保留路线、说话人和句内码点位置', async () => {
  const result = await page('十六岁').json();
  const hit = result.items[2];
  hit.offset = 82;
  if (!('arc' in hit)) throw new Error('缺少剧本位置');
  const arc = { ...hit.arc, start: 80 };
  result.items = [{ ...hit, offset: 60, arc: { ...arc, kind: 'option', start: 60 } }, { ...hit, arc }];
  api.send.mockReset().mockResolvedValueOnce({ ok: true, json: async () => result });
  const view = mount(ProfilePassages, { props: { project: '城', item: { ...item, status: 'committed', selected: [0, 1] } } });
  const button = (key: string) => view.findAll('button').find(b => b.text().includes(key))!;
  await button('checkPassages').trigger('click');
  await flushPromises();
  await button('tryDialogue').trigger('click');
  expect(view.findAll('input[type=checkbox]')).toHaveLength(1);
  await view.get('input[type=checkbox]').setValue(true);
  await button('submitPassages').trigger('click');
  expect(view.emitted('submit')?.[0][0]).toMatchObject({
    format: 'arc', path: '夜.arc', requires: ['id'],
    edits: [{ speaker: '青', scene: '渡口', scene_index: 0, choices: ['离开', '折返'], ordinal: 2,
      search: '十六岁', replacement: '十七岁', offset: 2 }],
  });
  view.unmount();
});

it('切换设定会取消旧检索，迟到的结果不会混进新稿', async () => {
  let finish!: (result: ReturnType<typeof page>) => void;
  api.send.mockReset().mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }))
    .mockResolvedValueOnce(page('海边')).mockResolvedValueOnce(page('山里'));
  const view = mount(ProfilePassages, { props: { project: '城', item } });
  await view.get('button').trigger('click');
  await view.get('select').setValue('1');
  await flushPromises();
  expect(api.send.mock.calls[0][1].signal.aborted).toBe(true);
  expect(JSON.parse(api.send.mock.calls[1][1].body).query).toBe('海边');
  await view.findAll('button').find(b => b.text().includes('afterEdit'))!.trigger('click');
  finish(page('十六岁'));
  await flushPromises();
  expect(view.get('mark').text()).toBe('山里');
  expect(view.text()).not.toContain('openCurrent');
  view.unmount();
});

it('系列设定预览只查证，不触发提案，也不会默认发送来稿',async()=>{
  api.send.mockReset().mockResolvedValueOnce(page('河岸')).mockResolvedValueOnce(page('岛上'));
  const view=mount(ProfilePassages,{props:{project:'城',lookup:{name:'西门',edits:[{search:'河岸',replacement:'岛上'}]}}});
  expect(api.send).not.toHaveBeenCalled();
  await view.get('button').trigger('click');
  await flushPromises();
  expect(JSON.parse(api.send.mock.calls[0][1].body)).toMatchObject({query:'河岸',scope:'all'});
  expect(view.text()).not.toContain('reviewDesk.tryChapter');
  await view.findAll('button').find(b=>b.text().includes('岛上'))!.trigger('click');
  await flushPromises();
  expect(JSON.parse(api.send.mock.calls[1][1].body).query).toBe('岛上');
  expect(view.emitted('submit')).toBeUndefined();
  view.unmount();
});
