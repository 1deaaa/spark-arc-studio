import { mount, flushPromises } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import ChangeReview from '../ChangeReview.vue';

vi.mock('@/components/controls', () => ({
  UiModal: { template: '<div v-if="show"><slot/></div>', props: ['show'] },
  UiCard: { template: '<div><slot/><slot name="footer"/></div>' },
  UiSpace: { template: '<div><slot/></div>' },
  UiButton: { template: '<button><slot/></button>' },
  UiPagination: { template: '<button @click="$emit(\'update:page\',2)">page-2</button>' },
}));

const api = vi.hoisted(() => ({
  getReviewActivity: vi.fn(), compareChange: vi.fn(), index: vi.fn(), applyBatch: vi.fn(), getOriginal: vi.fn(), decide: vi.fn(), getInbox: vi.fn(), setAccess: vi.fn(), revokeAccess: vi.fn(), refresh: vi.fn(),
}));
vi.mock('@/services/semanticSearchService', async importOriginal => ({
  ...await importOriginal<typeof import('@/services/semanticSearchService')>(),
  fetchSemanticSearchSingleStatus: api.index,
}));
vi.mock('@/services/changes', () => api);
vi.mock('@/components/stores/sceneStore', () => ({
  useSceneStore: () => ({ refreshReviewedStory: api.refresh }),
}));
vi.mock('vue-i18n', () => ({ useI18n: () => ({
  t: (key: string, params?: object) => key + JSON.stringify(params || {}),
}) }));

it('大纲提案显示同名场景所属位置与改动范围',async()=>{
  const item={request_id:'outline',digest:'one',status:'pending',source:'mcp',
    proposal:{path:'setting:outline',base:'v1',edits:[{search:'靠岸',replacement:'离岸'}]},
    impact:{kind:'outline',outline_scene:'1.2 · 夜航 › 港口',lines:1},locations:[{line:4,column:3}]};
  api.getInbox.mockResolvedValueOnce({items:[item],total:1});
  const view=mount(ChangeReview,{props:{project:'试读'}});
  await view.findAll('button').find(b=>b.text().includes('reviewDesk.title'))!.trigger('click');
  await flushPromises();
  expect(view.get('article').text()).toContain('1.2 · 夜航 › 港口');
  expect(view.get('article').text()).not.toContain('reviewDesk.proseLines');
  view.unmount();
});

it('换图对照能区分汇合后的条件画面，改选时撤下旧范围', async()=>{
  const image={id:'bg',type:'background',path:'bg/a.png',title:'天明'};
  const impact={kind:'arc',lines:1,dialogues:[],image_swap:{before:image,after:{...image,id:'night'},
    affected_lines:[8,14],affected_count:2,fingerprint:'one'}};
  const entry={request_id:'swap',digest:'v',source:'author',status:'pending',impact,
    proposal:{path:'夜.arc',base:'rev',edits:[{search:'@show bg:bg',replacement:'@show bg:night'}]}};
  const shot={scene:'夜班',speaker:'青',quote:'等潮水',choices:[],line:8,sources:[8],conditional:false};
  api.getInbox.mockResolvedValueOnce({items:[entry],total:1});
  api.compareChange.mockResolvedValueOnce({impact,selected:[0],stale:false,status:'pending',
    original:'雨',candidate:'夜',current:'雨',images:{sources:{8:['留在港口']},shots:[
      shot,{...shot,line:14,quote:'天亮了',conditional:true}
    ]}});
  const view=mount(ChangeReview,{props:{project:'试读'}});
  const click=async(key:string)=>{
    await view.findAll('button').find(b=>b.text().includes(key))!.trigger('click');
    await flushPromises();
  };
  await click('reviewDesk.title');
  const box=view.get('[data-edit] input');
  await box.setValue(true);
  await click('reviewDesk.readShots');
  expect(view.text()).toContain('等潮水');
  await click('reviewDesk.onlyBranches');
  expect(view.text()).not.toContain('等潮水');
  expect(view.text()).toContain('天亮了');
  expect(view.text()).toContain('留在港口');
  await box.setValue(false);
  expect(view.text()).not.toContain('天亮了');
  view.unmount();
});

it('世界观改动在审批页独立标注，不混成小说正文',async()=>{
  const item={request_id:'world',digest:'world',status:'pending',source:'cli',
    proposal:{path:'setting:worldview',base:'v1',edits:[{search:'封港',replacement:'开放'}]},
    impact:{kind:'worldview',lines:1},locations:[{line:2,column:3}]};
  api.getInbox.mockResolvedValueOnce({items:[item],total:1});
  const view=mount(ChangeReview,{props:{project:'试读'}});
  await view.findAll('button').find(b=>b.text().includes('reviewDesk.title'))!.trigger('click');
  await flushPromises();
  expect(view.get('article').text()).toContain('reviewDesk.worldLabel');
  expect(view.get('article').text()).toContain('reviewDesk.worldLines');
  view.unmount();
});

it('同名角色的提案显示姓名和编号，明确只改设定', async () => {
  const item = {
    request_id: 'profile', digest: 'one', status: 'pending', source: 'native',
    proposal: { path: 'character:7', base: 'v1', edits: [{ search: '山里', replacement: '海边' }] },
    impact: { kind: 'character', character_name: '青', lines: 1 }, locations: [{ line: 1, column: 1 }],
  };
  api.getInbox.mockResolvedValueOnce({ items: [item], total: 1 });
  const view = mount(ChangeReview, { props: { project: '试读' } });
  await view.findAll('button').find(b => b.text().includes('reviewDesk.title'))!.trigger('click');
  await flushPromises();
  const row = view.get('article').text();
  expect(row).toContain('reviewDesk.characterLabel{"name":"青","id":"7"}');
  expect(row).toContain('reviewDesk.characterLines');
  view.unmount();
});

it('同句只核对同稿同位置，选中后只预勾这处，不提交，过期时转去核对',async()=>{
  const item={
    request_id:'writer',digest:'one',status:'pending',source:'native',
    proposal:{path:'雨.md',base:'v1',edits:[{search:'走',replacement:'去'},{search:'等我',replacement:'别走'}]},
    locations:[{line:1,column:1},{line:2,column:3}],
  };
  const second={...item,request_id:'external',source:'cli',digest:'two',
    proposal:{...item.proposal,edits:[{search:'等我',replacement:'留步'}]},locations:[item.locations[1]]};
  const items=[second,item,{...second,request_id:'other',proposal:{...second.proposal,path:'雪.md'}},
    {...second,request_id:'old',proposal:{...second.proposal,base:'v0'}},
    {...second,request_id:'later',locations:[{line:3,column:3}]}];
  api.getInbox.mockResolvedValueOnce({items,total:5});
  api.decide.mockClear();
  const state={original:'走\n🌧「等我」\n🌧「等我」',status:'pending',impact:{kind:'novel'},revision:'v1',stale:false};
  api.compareChange.mockResolvedValueOnce({...state,selected:[0]})
    .mockResolvedValueOnce({...state,selected:[1]})
    .mockResolvedValueOnce({...state,selected:[0]})
    .mockResolvedValueOnce({...state,selected:[1],revision:'v2',stale:true});
  const view=mount(ChangeReview,{props:{project:'试读'}});
  const button=(key:string)=>view.findAll('button').find(b=>b.text().includes(key))!;
  await button('reviewDesk.title').trigger('click');
  await flushPromises();
  await view.findAll('article')[0].get('input').setValue(true);
  await view.findAll('article')[2].get('input').setValue(true);
  async function choose(stale=false) {
    await button('wording.open').trigger('click');
    await flushPromises();
    const leaves=view.findAll('.leaves button');
    expect(leaves).toHaveLength(2);
    const leaf=leaves.find(b=>b.text().includes('别走'))!;
    expect(leaf.text()).toContain('🌧「别走」');
    expect(leaf.text()).not.toContain('writer');
    await leaf.trigger('click');
    await button('blindRead.reveal').trigger('click');
    expect(leaf.text()).toContain('writer');
    if (!stale) expect(view.text()).toContain('wording.replace');
    await button('wording.select').trigger('click');
    await flushPromises();
  }
  await choose();
  expect(api.compareChange).toHaveBeenLastCalledWith('试读',item,[1],expect.anything());
  const checked=()=>view.findAll('article input:checked').map(el=>(el.element as HTMLInputElement).value);
  expect(checked()).toEqual(['1','0']);
  await choose(true);
  expect(checked()).toEqual(['0']);
  expect(view.text()).toContain('relocation.versions');
  expect(view.get('.revision').text()).toContain('别走');
  expect(api.decide).not.toHaveBeenCalled();
  view.unmount();
});

it('重复台词按位置展示，组内取消一项后仅提交保留项', async () => {
  const item = {
    request_id: 'undo', digest: 'd', source: 'reverse', status: 'pending',
    proposal: { path: '港口.arc', base: 'v1', edits: [
      { search: '好', replacement: '不同意' }, { search: '好', replacement: '不行' },
    ] },
    impact: {
      kind: 'arc', lines: 2, options: 3, jumps: 1, actions: 0, visuals: 1,
      dialogues: [{ line: 5, scene: '港口', choices: ['上岸'] }, { line: 6, scene: '港口', choices: ['等船', '点灯'] }],
    },
    locations: [{ line: 5, column: 1 }, { line: 6, column: 1 }],
  };
  const saved = { ...item, impact: { ...item.impact, lines: 1, dialogues: item.impact.dialogues.slice(1) }, status: 'committed', selected: [1] };
  api.getInbox.mockResolvedValueOnce({ items: [item], total: 1 })
    .mockResolvedValueOnce({ items: [saved], total: 1 });
  api.index.mockResolvedValueOnce({ projectName: '示例', enabled: true, indexExists: true,
    needsRebuild: true, buildState: { status: 'ready' } });
  api.decide.mockResolvedValue(saved);
  const view = mount(ChangeReview, {
    props: { project: '示例' },
  });
  await view.get('button').trigger('click');
  await flushPromises();
  expect(view.text()).toContain('reviewDesk.undoSource');
  expect(view.text()).toContain('"line":6');
  const [group, first, second] = view.findAll('input');
  await group.setValue(true);
  expect(second.element.checked).toBe(true);
  await first.setValue(false);
  expect(group.element.indeterminate).toBe(true);
  const original = '# 港口\n[旁白]\n好\n好';
  api.compareChange.mockResolvedValueOnce({ original, candidate: original.replace(/好$/, '不行'),
    selected: [1], impact: { ...item.impact, lines: 1, dialogues: [{ line: 4, scene: '港口', choices: [] }] },
    status: 'pending' });
  await view.findAll('button').find(b => b.text().includes('reviewDesk.retest'))!.trigger('click');
  await flushPromises();
  expect(api.compareChange).toHaveBeenCalledWith('示例', item, [1]);
  expect(view.get('select').text()).toContain('不行');
  expect(view.findAll('option')).toHaveLength(1);
  await first.setValue(true);
  expect(view.find('select').exists()).toBe(false);
  await first.setValue(false);
  await view.findAll('button').find(b => b.text().includes('reviewDesk.apply'))!.trigger('click');
  await flushPromises();
  expect(view.text()).toContain('components.semanticSearchCard.statusPendingUpdate');
  expect(view.text()).toContain('等船 → 点灯');
  expect(view.text()).toContain('reviewDesk.recheck');
  expect(view.text()).not.toContain('上岸');
  expect(api.decide).toHaveBeenCalledWith('示例', item, 'apply', [1]);
  expect(api.refresh).toHaveBeenCalledWith('v1');
  expect(view.text()).toContain('reviewDesk.written{"count":1,"total":2}');
  view.unmount();
});

it('从聊天回执直达对应页，突出准确提案而不自动勾选', async () => {
  const id = 'native-' + 'b'.repeat(32);
  const item = { request_id: id, digest: 'd', status: 'pending', source: 'native',
    proposal: { path: '海.arc', edits: [{ search: '天', replacement: '海' }] } };
  api.getInbox.mockResolvedValueOnce({ total: 15, items: [], pages: { [id]: 2 } })
    .mockResolvedValueOnce({ total: 15, items: [{ ...item, request_id: 'other' }, item] });
  const view = mount(ChangeReview, { props: { project: '海', dialogOnly: true } });
  view.vm.openProposal(id);
  await flushPromises();
  expect(api.getInbox).toHaveBeenLastCalledWith('海', 2);
  expect(view.findAll('article')[0].text()).toContain(id);
  expect(view.findAll('input').every(box => !box.element.checked)).toBe(true);
  view.unmount();
});

it('同一份正文的不同提案不可跨组批量写入', async () => {
  const items = ['x', 'y'].map(request_id => ({
    request_id, digest: request_id, source: 'cli', status: 'pending',
    proposal: { path: '同稿.md', edits: [{ search: '夜', replacement: '昼' }] },
  }));
  api.getInbox.mockResolvedValueOnce({ items, total: 2 });
  const view = mount(ChangeReview, { props: { project: '海' } });
  await view.get('button').trigger('click');
  await flushPromises();
  for (const box of view.findAll('input')) await box.setValue(true);
  expect(view.get('[role="alert"]').text()).toContain('同稿.md');
  const apply = view.findAll('button').find(b => b.text().startsWith('reviewDesk.batch'))!;
  expect(apply.attributes('disabled')).toBeDefined();
  view.unmount();
});

it('跨页对读不占审批选择，取回参照后能勾选，摘要变化自动解除',async()=>{
  const items=['native','mcp'].map((source,i)=>({
    request_id:source,digest:'d'+i,source,status:'pending',
    proposal:{path:'灯.md',base:'v1',edits:[{search:'灯',replacement:i?'船灯':'渔火'}]},
    locations:[{line:1,column:1}],
  }));
  const next={items:[items[1]],pinned:[items[0]],pages:{native:1},total:11};
  api.getInbox.mockResolvedValueOnce({items:[items[0]],total:11})
    .mockResolvedValueOnce(next)
    .mockResolvedValueOnce({...next,pinned:[{...items[0],digest:'other'}]});
  const state={status:'pending',revision:'v1',stale:false,impact:{kind:'novel'},selected:[0],original:'灯'};
  api.compareChange.mockResolvedValueOnce(state).mockResolvedValueOnce(state);
  const view=mount(ChangeReview,{props:{project:'港'}});
  const click=async (key:string)=>{
    await view.findAll('button').find(b=>b.text().startsWith(key))!.trigger('click');
    await flushPromises();
  };
  await click('reviewDesk.title');
  await click('wording.pin');
  await click('page-2');
  expect(api.getInbox).toHaveBeenLastCalledWith('港',2,[],'native');
  expect(view.text()).not.toContain('reviewDesk.selectionCount');
  await click('wording.open');
  await view.findAll('.leaves button').find(b=>b.text().includes('渔火'))!.trigger('click');
  await click('blindRead.reveal');
  await click('wording.select');
  expect(view.get('article.focused').text()).toContain('渔火');
  expect(view.get<HTMLInputElement>('article.focused input').element.checked).toBe(true);
  await click('reviewDesk.refresh');
  expect(view.text()).toContain('wording.lost');
  expect(view.text()).not.toContain('reviewDesk.selectionCount');
  expect(view.text()).not.toContain('wording.open');
  view.unmount();
});

it('跨页查看依赖、恢复已选项，刷新后丢弃被替换的记录', async () => {
  const [parent, child] = ['a', 'b'].map((request_id, i) => ({
    request_id, digest: 'v1', source: 'cli', status: 'pending',
    proposal: { path: request_id + '.md', requires: i ? ['a'] : [], edits: [{ search: '夜', replacement: '昼' }] },
  }));
  const common = { total: 11, dependencies: { a: 'pending' }, pages: { a: 2, b: 1 } };
  api.getInbox.mockResolvedValueOnce({ ...common, items: [child] })
    .mockResolvedValueOnce({ ...common, items: [parent], pinned: [child] })
    .mockResolvedValueOnce({ ...common, items: [child], pinned: [parent] })
    .mockResolvedValueOnce({ ...common, items: [child], pinned: [{ ...parent, digest: 'v2' }] });
  const view = mount(ChangeReview, { props: { project: '海' } });
  const click = async (key: string) => {
    await view.findAll('button').find(b => b.text().startsWith('reviewDesk.' + key))!.trigger('click');
    await flushPromises();
  };
  await click('title');
  await view.get('input').setValue(true);
  expect(view.get('[role="alert"]').text()).toContain('b.md');
  await click('goPage');
  expect(api.getInbox).toHaveBeenLastCalledWith('海', 2, ['b']);
  await view.get('input').setValue(true);
  expect(view.find('[role="alert"]').exists()).toBe(false);
  await click('goPage');
  expect(view.get('input').element.checked).toBe(true);
  expect(view.text()).toContain('reviewDesk.batch{');
  await click('refresh');
  expect(view.get('[role="alert"]').text()).toContain('reviewDesk.prerequisite');
  await click('clear');
  expect(view.get('input').element.checked).toBe(false);
  view.unmount();
});

it('过期后自动读取三份稿件，重新比较与切换项目不写入', async () => {
  const item = { request_id: 'title', digest: 'd', status: 'pending', source: 'cli',
    proposal: { path: '港口.md', base: 'old', edits: [{ search: '等船', replacement: '上岸' }] } };
  api.getInbox.mockResolvedValueOnce({ items: [item], total: 1 });
  api.decide.mockRejectedValueOnce(new Error('409'));
  const state = { original: '等船', current: '候船', candidate: '上岸', stale: true, status: 'pending' };
  api.compareChange.mockResolvedValueOnce(state).mockResolvedValueOnce({ ...state, current: '出海' });
  const view = mount(ChangeReview, { props: { project: '灯塔' } });
  const click = async (key: string) => {
    await view.findAll('button').find(b => b.text().startsWith('reviewDesk.' + key))!.trigger('click');
    await flushPromises();
  };
  await click('title');
  await view.get('input').setValue(true);
  const before = api.decide.mock.calls.length;
  await click('apply');
  expect(view.findAll('textarea').map(node => node.element.value)).toEqual(['等船', '候船', '上岸']);
  expect(view.text()).toContain('reviewDesk.changedSince');
  await click('again');
  expect(view.findAll('textarea')[1].element.value).toBe('出海');
  expect(api.decide.mock.calls.length).toBe(before + 1);
  await view.setProps({ project: '车站' });
  expect(view.findAll('textarea')).toHaveLength(0);
  view.unmount();
});

it('按入口独立开关授权并显示提案来源', async () => {
  const item = { source: 'mcp', request_id: 'draft', status: 'pending',
    proposal: { path: '正文.md', edits: [{ search: '甲', replacement: '乙' }] } };
  api.getInbox.mockResolvedValueOnce({ enabled: true, mcp_enabled: false, grant_ends:{cli:1700000000}, items: [item], total: 1 })
    .mockResolvedValue({ enabled: true, mcp_enabled: true, items: [item], total: 1 });
  const view = mount(ChangeReview, { props: { project: '港口' } });
  await view.get('button').trigger('click');
  await flushPromises();
  const button = (name: string) => view.findAll('button').find(b => b.text().startsWith(name))!;
  expect(view.get('article').text()).toContain('MCP · draft');
  expect(button('CLI').text()).toContain('reviewDesk.disable');
  expect(button('MCP').text()).toContain('reviewActivity.grant');
  expect(view.text()).toContain('reviewActivity.until');
  await view.get('.duration select').setValue('10');
  await button('MCP').trigger('click');
  await flushPromises();
  expect(api.setAccess).toHaveBeenLastCalledWith('港口', true, 'mcp', 10);
  expect(button('MCP').text()).toContain('reviewDesk.disable');
  await button('CLI').trigger('click');
  await flushPromises();
  expect(api.setAccess).toHaveBeenLastCalledWith('港口', false, 'cli', undefined);
  await button('reviewActivity.stopBoth').trigger('click');
  await flushPromises();
  expect(api.revokeAccess).toHaveBeenCalledWith('港口');
  view.unmount();
});

it('同组跨稿审批核对依赖，部分完成后只刷新已写稿件且可查原稿', async () => {
  const items = ['a', 'b'].map((request_id, i) => ({
    request_id, digest: 'd' + i, source: 'cli', status: 'pending',
    proposal: { path: request_id + '.md', group: '雾港', base: 'v' + i, requires: i ? ['a'] : [],
      edits: [{ search: '夜', replacement: '昼' }, { search: '灯', replacement: '火' }] },
  }));
  api.refresh.mockClear();
  api.getInbox.mockResolvedValueOnce({ items, total: 2 }).mockResolvedValueOnce({
    items: [{ ...items[0], status: 'committed', selected: [0, 1], has_backup: true }, items[1]], total: 2,
  });
  api.applyBatch.mockResolvedValueOnce({ complete: false, items: [
    { request_id: 'a', status: 'committed' }, { request_id: 'b', status: 'verify' },
  ] });
  const view = mount(ChangeReview, { props: { project: '雾港' } });
  const button = (name: string) => view.findAll('button').find(b => b.text().startsWith(name))!;
  await button('reviewDesk.title').trigger('click');
  await flushPromises();
  await button('reviewDesk.selectNamed').trigger('click');
  const apply = view.findAll('button').filter(b => b.text().startsWith('reviewDesk.apply'));
  expect(apply[1].attributes('disabled')).toBeDefined();
  await view.findAll('input')[0].setValue(false);
  expect(view.get('[role="alert"]').text()).toContain('reviewDesk.prerequisite');
  await view.findAll('input')[0].setValue(true);
  await view.findAll('input')[1].setValue(false);
  expect(button('reviewDesk.batch').attributes('disabled')).toBeDefined();
  await view.findAll('input')[1].setValue(true);
  await button('reviewDesk.batch').trigger('click');
  await flushPromises();
  expect(api.applyBatch).toHaveBeenCalledWith('雾港', items, { a: [1, 0], b: [0, 1] });
  expect(api.refresh).toHaveBeenCalledExactlyOnceWith('v0');
  expect(view.text()).toContain('b · reviewDesk.verify');
  api.getOriginal.mockResolvedValueOnce({ content: '夜灯' });
  await button('reviewDesk.original').trigger('click');
  await flushPromises();
  expect(view.get('textarea').element.value).toBe('夜灯');
  view.unmount();
});

it('手改回执核对来源，重连提示不替换勾选，关闭立即停止监听', async () => {
  const item = { request_id:'novel-a',digest:'1',status:'pending',source:'author',
    proposal:{ path:'夜.md',edits:[{search:'灯',replacement:'月'}] } };
  const data = { items:[item],total:1,cursor:'first' };
  api.getInbox.mockResolvedValueOnce(data).mockResolvedValueOnce(data);
  const view = mount(ChangeReview,{props:{ project:'雾港',dialogOnly:true }});
  view.vm.openProposal(item.request_id);
  await flushPromises();
  expect(view.text()).toContain('reviewDesk.unavailable');
  view.vm.openProposal(item.request_id,'author');
  await flushPromises();
  await view.get('input').setValue(true);
  api.getReviewActivity.mockResolvedValueOnce({cursor:'next',enabled:true,mcp_enabled:false});
  window.dispatchEvent(new Event('online'));
  await flushPromises();
  expect(view.text()).toContain('reviewActivity.newer');
  expect(view.get('input').element.checked).toBe(true);
  await view.findAll('button').find(b=>b.text().includes('manuscript.close'))!.trigger('click');
  window.dispatchEvent(new Event('online'));
  await flushPromises();
  expect(api.getReviewActivity).toHaveBeenCalledOnce();
  view.unmount();
});


it('盲读区分文风与事实，揭晓不授权写入', async () => {
  const item = { request_id:'blind', digest:'v', status:'pending', source:'native',
    proposal:{ path:'灯.md', base:'one', edits:[{ search:'灯灭了', replacement:'灯还亮着' }] } };
  api.getInbox.mockResolvedValueOnce({ items: [item], total:1 });
  const writes = api.decide.mock.calls.length;
  const view = mount(ChangeReview, { props:{ project:'夜' } });
  await view.get('button').trigger('click');
  await flushPromises();
  const click = async (key:string) => view.findAll('button').find(b => b.text().startsWith(key))!.trigger('click');
  await click('blindRead.open');
  const reading = view.getComponent({ name:'BlindReading' });
  expect(reading.text()).not.toContain('reviewDesk.baseline');
  const groups = reading.findAll('fieldset');
  await groups[0].findAll('button')[0].trigger('click');
  await groups[1].findAll('button')[1].trigger('click');
  await click('blindRead.reveal');
  expect(reading.text()).toContain('blindRead.disagree');
  expect(reading.text()).toContain('reviewDesk.baseline');
  expect(api.decide.mock.calls.length).toBe(writes);
  view.unmount();
});
