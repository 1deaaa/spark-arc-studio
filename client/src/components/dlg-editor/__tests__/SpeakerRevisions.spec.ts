import {reactive} from 'vue';
import {mount,flushPromises} from '@vue/test-utils';
import {it,expect,vi} from 'vitest';
import {parseArc} from '@/services/arcParser';
import SpeakerRevisions from '../SpeakerRevisions.vue';

const {send,show,scene}=vi.hoisted(()=>({send:vi.fn(),show:vi.fn(),scene:{
  scriptData:[] as ReturnType<typeof parseArc>,currentScene:null as ReturnType<typeof parseArc>[number]|null,
  _currentStoryIdentity:()=>({key:'demo',filePath:'开头.arc',projectName:'书'}),
  flushStorySave:vi.fn().mockResolvedValue(true),replayRevision:()=> 'a'.repeat(64),
}}));
vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));
vi.mock('../../stores/sceneStore',()=>({useSceneStore:()=>scene}));
vi.mock('@/services/changes',()=>({proposeSpeakerEdits:send}));
vi.mock('../ChangeReview.vue',()=>({default:{template:'<aside/>',methods:{openProposal:show}}}));

it('先查本场，切换范围取消旧勾选，只有指定人物与所选分支送审',async()=>{
  scene.scriptData=parseArc('# 开头\n[乙]\n等我\n<choice>\n<opt text="左">\n[甲]\n等我\n</opt>\n<opt text="右">\n[甲]\n等我\n</opt>\n</choice>\n# 尾声\n[甲]\n等我');
  scene.currentScene=scene.scriptData[0];
  send.mockResolvedValue({request_id:'review1'});
  const view=mount(SpeakerRevisions);
  try {
    const fold=view.get('details');
    fold.element.open=true;
    await fold.trigger('toggle');
    await view.get('select').setValue('甲');
    await view.get('[aria-label="voiceEdit.from"]').setValue('我');
    await view.get('[aria-label="terms.to"]').setValue('$&');
    const picks=()=>view.findAll('.quote input');
    expect(picks()).toHaveLength(2);
    await picks()[0].setValue(true);
    await view.get('input[type=checkbox]').setValue(true);
    expect(picks()).toHaveLength(3);
    expect(picks()[0].element).toMatchObject({checked:false});
    await picks()[1].setValue(true);
    await view.get('button.action').trigger('click');
    await flushPromises();
    const request=send.mock.calls[0][1];
    expect(request.speaker).toBe('甲');
    expect(request.lines).toEqual([{scene:'开头',scene_index:0,ordinal:2,choices:['右'],search:'等我',replacement:'等$&'}]);
    expect(show).toHaveBeenCalledWith('review1','author');
  } finally {view.unmount();}
});

const chat=vi.hoisted(()=>({currentAgentId:'agent_scriptwriter',activeProjectName:'书',
  runningAgentIds:new Set(),history:[] as {role:string;content:string}[]}));
vi.mock('../../stores/chatStore',()=>({useChatStore:()=>reactive(chat)}));
vi.mock('@/composables/useAgentRegistry',()=>({useAgentRegistry:()=>({registry:{value:[]},load:vi.fn()})}));

it('同一组台词可对照两稿，逐句混选，稿件变化后拒绝送审',async()=>{
  scene.scriptData=parseArc('# 秘密场景\n[乙]\n这句不外发\n[甲]\n等我\n[甲]\n等我');
  scene.currentScene=scene.scriptData[0];
  send.mockClear().mockResolvedValue({request_id:'accepted'});
  const view=mount(SpeakerRevisions);
  try {
    const fold=view.get('details');
    fold.element.open=true;
    await fold.trigger('toggle');
    await view.get('[aria-pressed=false]').trigger('click');
    await view.get('select').setValue('甲');
    for (const pick of view.findAll('.quote input')) await pick.setValue(true);
    await view.get('button.action').trigger('click');
    await vi.waitFor(()=>expect(view.find('.polish').exists()).toBe(true));
    const brief=(view.get('.polish textarea[readonly]').element as HTMLTextAreaElement).value;
    expect(brief).not.toContain('秘密场景');
    expect(brief).not.toContain('这句不外发');
    const {id,lines}=JSON.parse(brief.split('\n')[1]);
    expect(lines).toEqual([{n:1,text:'等我'},{n:2,text:'等我'}]);
    const reply=(a:string,b:string)=>JSON.stringify({id,edits:[{n:1,text:a},{n:2,text:b}]});

    const action=(key:string)=>view.findAll('.polish button').find(item=>item.text()===key);
    const history=reactive(chat).history;
    history.push({role:'user',content:'其他委托'},{role:'assistant',content:reply('慢点','等等')});
    await flushPromises();
    expect(action('voiceEdit.take')).toBeUndefined();
    history[0].content=brief;
    await flushPromises();
    await action('voiceEdit.take')!.trigger('click');
    await action('voiceEdit.compare')!.trigger('click');
    await view.findAll('.polish textarea').at(-1)!.setValue(reply('别走','留下'));
    expect(action('revealStudy.send')).toBeUndefined();
    const rows=view.findAll('.comparison');
    await rows[0].findAll('input')[2].setValue(true);
    await rows[1].findAll('input')[1].setValue(true);
    expect(view.get('.reading').text()).toContain('这句不外发');
    expect(view.get('.reading').text()).toContain('别走');
    await view.get('.reading input').setValue(true);
    expect(view.get('.reading').text()).not.toContain('别走');
    vi.spyOn(scene,'replayRevision').mockReturnValueOnce('b'.repeat(64));
    await action('revealStudy.send')!.trigger('click');
    await flushPromises();
    expect(send).not.toHaveBeenCalled();
    expect(view.text()).toContain('reviewDesk.stale');
    await action('revealStudy.send')!.trigger('click');
    await flushPromises();
    expect(send.mock.calls[0][1].lines.map((l:{replacement:string})=>l.replacement)).toEqual(['别走','等等']);
  } finally {view.unmount();vi.restoreAllMocks();}
});

const otherScripts=vi.hoisted(()=>({search:vi.fn(),file:vi.fn()}));
vi.mock('@/services/novelSearch',()=>({searchManuscripts:otherScripts.search}));
vi.mock('@/services/storyService',()=>({fetchStoryFile:otherScripts.file}));

it('其他剧本按真实路径、身份和版本逐稿送审，不保存当前稿，错版不替换当前核对对象',async()=>{
  scene.scriptData=parseArc('# 手头\n[甲]\n阿星，你好。');
  scene.currentScene=scene.scriptData[0];
  scene.flushStorySave.mockClear();
  send.mockClear().mockResolvedValue({request_id:'other-review'});
  const file={path:'甲/尾声.arc',display_path:'甲/尾声',unit_id:'b'.repeat(64),revision:'c'.repeat(64),
    arc:{kind:'dialogue',speaker:'甲'}};
  otherScripts.search.mockResolvedValueOnce({items:[file,file,{...file,path:'乙/尾声.arc',display_path:'乙/尾声'},
    {...file,path:'开头.arc'},{...file,path:'未选.arc',arc:{kind:'dialogue',speaker:'乙'}}],skipped:[]});
  otherScripts.file.mockResolvedValueOnce({...file,format:'arc',content:'# 在船上\n[甲]\n阿星回来。\n[乙]\n阿星在吗？'})
    .mockResolvedValueOnce({...file,format:'arc',unit_id:'d'.repeat(64)});
  const view=mount(SpeakerRevisions);
  try {
    const fold=view.get('details');
    fold.element.open=true;
    await fold.trigger('toggle');
    await view.get('[aria-label="voiceEdit.from"]').setValue('阿星');
    await view.get('[aria-label="terms.to"]').setValue('小星');
    const press=(label:string)=>view.findAll('button').find(b=>b.text().includes(label))!.trigger('click');
    await press('voiceEdit.other');
    await flushPromises();
    expect(view.text()).not.toContain('未选.arc');
    await press('甲/尾声');
    await flushPromises();
    expect(view.findAll('.quote')).toHaveLength(1);
    expect(view.text()).toContain('小星回来。');
    await view.get('.quote input').setValue(true);
    await view.get('button.action').trigger('click');
    await flushPromises();
    expect(scene.flushStorySave).not.toHaveBeenCalled();
    expect(send).toHaveBeenCalledWith('书',expect.objectContaining({path:file.path,unit_id:file.unit_id,base:file.revision,
      lines:[expect.objectContaining({scene:'在船上',replacement:'小星回来。'})]}));
    await press('乙/尾声');
    await flushPromises();
    expect(view.text()).toContain('reviewDesk.stale');
    expect(view.text()).toContain('小星回来。');
    await press('voiceEdit.back');
    expect(view.text()).toContain('小星，你好。');
    expect(view.find('button.action').exists()).toBe(false);
  } finally {view.unmount();}
});

it('跨稿润色只交出所选台词，折叠再打开后仍送回所选稿件',async()=>{
  scene.scriptData=parseArc('# 开头\n[甲]\n等我');
  scene.currentScene=scene.scriptData[0];
  scene.flushStorySave.mockClear();
  send.mockClear().mockResolvedValue({request_id:'other-polish'});
  const file={path:'海港.arc',display_path:'海港',unit_id:'d'.repeat(64),revision:'a'.repeat(64)};
  otherScripts.search.mockResolvedValueOnce({items:[{...file,arc:{kind:'dialogue',speaker:'甲'}}],skipped:[]});
  otherScripts.file.mockResolvedValueOnce({...file,format:'arc',content:'# 开头\n[甲]\n等我\n[乙]\n只能在本机看'});
  const view=mount(SpeakerRevisions);
  try {
    const fold=view.get('details');
    const toggle=async(open:boolean)=>{
      fold.element.open=open;
      await fold.trigger('toggle');
    };
    const press=(label:string)=>view.findAll('button').find(b=>b.text()===label)!.trigger('click');
    await toggle(true);
    await view.get('[aria-label="voiceEdit.from"]').setValue('等我');
    await press('voiceEdit.other');
    await flushPromises();
    await press('海港');
    await flushPromises();
    await press('voiceEdit.polish');
    await view.get('.quote input').setValue(true);
    await view.get('button.action').trigger('click');
    await vi.waitFor(()=>expect(view.find('.polish').exists()).toBe(true));
    const brief=(view.get('.polish textarea[readonly]').element as HTMLTextAreaElement).value;
    expect(brief).not.toMatch(/海港|只能在本机看/);
    const {id}=JSON.parse(brief.split('\n')[1]);
    await toggle(false);
    await toggle(true);
    await view.findAll('.polish textarea').at(-1)!.setValue(JSON.stringify({id,edits:[{n:1,text:'等等我'}]}));
    await view.findAll('.comparison input').at(-1)!.setValue(true);
    expect(view.get('.reading').text()).toContain('只能在本机看');
    await press('revealStudy.send');
    await flushPromises();
    expect(scene.flushStorySave).not.toHaveBeenCalled();
    expect(send).toHaveBeenCalledWith('书',expect.objectContaining({path:file.path,unit_id:file.unit_id,base:file.revision}));
  } finally {view.unmount();}
});
