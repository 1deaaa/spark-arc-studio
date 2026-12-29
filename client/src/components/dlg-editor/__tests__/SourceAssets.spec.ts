import { mount, flushPromises } from '@vue/test-utils';
import { expect, it, vi } from 'vitest';
import ExcerptSources from '../ExcerptSources.vue';
import {findSourceMatches,checkExcerptSources, type SavedExcerpt} from '@/services/excerptDrafts';
import {takeFields} from '@/services/recordingSheet';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));
vi.mock('@/services/excerptDrafts',()=>({checkExcerptSources:vi.fn(),findSourceMatches:vi.fn()}));
vi.mock('../ExcerptEvidence.vue',()=>({default:{template:'<div />'}}));

it('仅列待核对原句的实际画面、录制语言和独立待重连资料，原行号不当作播放序号',async()=>{
  const hit={path:'夜.md',display_path:'夜',line:1,revision:'旧',column:1,offset:0,matched:'雨',before:'',after:''};
  const take={...takeFields(),speaker:'我',source:'一封信',actor:'阿澄'};
  const item:SavedExcerpt={id:'x',version:2,text:'第一句\n\n第二句\n第三句',speaker:'我',hit,
    line_sources:{0:hit},fork:true,branches:[{label:'上船',outcome:'终点'}],
    reference:{version:1,speaker:'我',text:'旧版',shots:[{line:0,bg:'旧图',caption:'旧版'}],fork:false,branches:[]},
    locked_frames:[2],shots:[{line:0,bg:'pier',caption:'第一句'},{line:null,sprite:'old',caption:'原来的人物'}],
    cues:[{key:'a',line:2,takes:{ja:take}},{key:'b',line:0,takes:{fr:take}},
      {key:'c',track:'choice:上船',line:2,takes:{es:take}},{key:'d',line:null,takes:{en:take}}]};
  vi.mocked(checkExcerptSources).mockResolvedValue([
    {line:null,status:'missing',display_path:null},{line:0,status:'verified',display_path:'夜'},
  ]);
  const view=mount(ExcerptSources,{props:{item,project:'书',current:1,busy:false,
    payload:{manifest:{assets:{pier:{id:'pier',type:'background',title:'雨中码头',url:'/pier.png'}}}}}});
  await view.get('button').trigger('click');
  await flushPromises();
  const panel=view.get('details');
  panel.element.open=true;
  await panel.trigger('toggle');
  expect(panel.text()).toContain('雨中码头');
  expect(panel.text()).not.toMatch(/第一句|旧图| · fr| · es/);
  const [second,third]=panel.findAll('.line');
  expect(second.text()).toContain('imageUse.inherited');
  expect(second.text()).toContain('imageUse.locked');
  expect(second.text()).not.toContain('上船');
  expect(third.text()).toContain('上船');
  expect(panel.text()).toContain('阿澄');
  await second.findAll('button')[1].trigger('click');
  expect(view.emitted('visit')).toEqual([[1,'ja']]);
  await panel.findAll('button').find(button=>button.text().includes('原来的人物'))!.trigger('click');
  expect(view.emitted('detached')).toEqual([[1]]);
  view.unmount();
});

it('同文出处由作者指定，翻页清除旧选择，仅提交位置和版本',async()=>{
  const hit={path:'夜.md',unit_id:'稿',body_digest:'原稿',display_path:'夜',line:1,revision:'旧',column:1,
    offset:0,matched:'雨',before:'',after:''};
  const item:SavedExcerpt={id:'x',version:2,text:'手改台词',speaker:'我',hit,fork:false,branches:[]};
  vi.mocked(checkExcerptSources).mockResolvedValue([{line:null,status:'changed',display_path:'夜'}]);
  const first={...hit,revision:'新',before:'甲',offset:1};
  vi.mocked(findSourceMatches).mockResolvedValueOnce({items:[first],more:true})
    .mockResolvedValueOnce({items:[{...first,before:'乙',offset:9}],more:false});
  const view=mount(ExcerptSources,{props:{item,project:'书',current:0,busy:false}});
  async function click(key:string){
    await view.findAll('button').find(b=>b.text().includes(key))!.trigger('click');
    await flushPromises();
  }
  await click('sourceAudit.title');
  expect(findSourceMatches).not.toHaveBeenCalled();
  await click('sourceAudit.find');
  expect(view.text()).not.toContain('sourceAudit.bind');
  await click('甲');
  await click('sourceAudit.next');
  expect(vi.mocked(findSourceMatches).mock.lastCall?.slice(2,5)).toEqual([null,2,'新']);
  expect(view.text()).not.toContain('sourceAudit.bind');
  await click('乙');
  expect(view.emitted('relink')).toBeUndefined();
  await click('sourceAudit.bind');
  expect(view.emitted('relink')).toEqual([[{action:'relink',line:null,
    anchor:{path:'夜.md',unit_id:'稿',revision:'新',offset:9,matched:'雨'}}]]);
  view.unmount();
});
