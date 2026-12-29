import {flushPromises,mount} from '@vue/test-utils';
import {expect,it,vi} from 'vitest';
import {excerptEvidence,futureEchoes} from '@/services/excerptEvidence';
import {readNotes,locateNotes,type NovelNote} from '@/services/novelSearch';
import ExcerptEvidence from '../ExcerptEvidence.vue';

const paths=['序','夜航','结局'];
const units=new Map(paths.map((path,i)=>[String(i),path]));
vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));
vi.mock('@/components/stores/fileStore',()=>({useFileStore:()=>({pathsByUnit:units})}));
vi.mock('@/composables/useStoryFileOptions',()=>({useStoryFileOptions:()=>({flatOptions:{value:paths.map(value=>({value}))}})}));
vi.mock('@/services/novelSearch',async original=>({
  ...await original<typeof import('@/services/novelSearch')>(),readNotes:vi.fn(),locateNotes:vi.fn(),
}));

function note(unit:string,offset:number,matched:string):NovelNote {
  return {id:unit+offset,kind:'clue',version:1,text:'作者留的谜底',resolved:false,
    hit:{path:unit,display_path:'旧标题',revision:'v1',unit_id:unit,body_digest:'a',offset,
      line:1,column:1,matched,before:'前缀',after:'下文秘密'}};
}
const source=note('1',3,'🌧甲').hit;
it('按目录和码点核对已保存原文，排除跨界片段、旧版本和不明确章节',()=>{
  const old=note('1',2,'雪');
  old.hit.body_digest='old';
  const checked={skipped:1,notes:[note('2',0,'答案'),note('0',8,'序言'),note('1',1,'前文'),old,
    note('1',3,'🌧'),note('1',4,'甲乙'),note('1',5,'乙'),note('9',0,'遗失')]};
  const report=excerptEvidence(source,checked,paths,units)!;
  expect(report.skipped).toBe(4);
  expect(report.groups.before.map(row=>row.hit.matched)).toEqual(['前文','序言']);
  expect(report.groups.within.map(row=>row.hit.matched)).toEqual(['🌧']);
  expect(report.groups.later.map(row=>row.hit.matched)).toEqual(['乙','答案']);
  expect(excerptEvidence(source,checked,[...paths,'夜航'],units)).toBeNull();
});

it('只提示当前台词中完整重现的后文线索，不以常见名或作者笔记代替原句',()=>{
  const key=note('2',1,'信封有两层');
  const name=note('2',2,'小雪。');
  const cast={...note('2',3,'守塔人'),kind:'character' as const};
  expect(futureEchoes('小雪。守塔人说，信封有两层。',[key,name,cast])).toEqual([key]);
  expect(futureEchoes('作者留的谜底，信封有三层。',[key])).toEqual([]);
});

it('展开才查证，后文按需查看，切换来源回到前文，不把不确定候选当证据',async()=>{
  const notes=[note('0',0,'灯亮'),note('1',7,'沉船'),note('1',2,'未确认')];
  vi.mocked(readNotes).mockResolvedValue(notes);
  vi.mocked(locateNotes).mockResolvedValue(notes.map((row,i)=>({id:row.id,status:i===2?'review':'intact',current:row.hit})));
  const view=mount(ExcerptEvidence,{props:{project:'夜航',source,dialogue:'灯亮了',busy:false}});
  expect(readNotes).not.toHaveBeenCalled();
  const panel=view.get('details');
  (panel.element as HTMLDetailsElement).open=true;
  await panel.trigger('toggle');
  await flushPromises();
  expect(view.get('blockquote').text()).toBe('灯亮');
  expect(view.text()).not.toMatch(/未确认|沉船|下文秘密|作者留的谜底/);
  await view.findAll('button')[2].trigger('click');
  expect(view.get('blockquote').text()).toBe('沉船');
  await view.setProps({source:note('1',4,'甲').hit});
  expect(view.text()).not.toContain('沉船');
  expect(locateNotes).toHaveBeenCalledTimes(1);
  view.unmount();
});
