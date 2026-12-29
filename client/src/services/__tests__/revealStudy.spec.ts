import { expect, it } from 'vitest';
import {aliasCandidates,termsForAlias} from '../termSheet';
import type { NovelNote, StoryMoment } from '../novelSearch';
import { threadSuggestions, threadQuotes, threadStudy, identityStudy, knowledgeShifts, knowledgeAt, witnessPositions, readingMarks, revealEffect, revisionGroups } from '../revealStudy';

function mention(path: string, offset: number, revision = 'a') {
  return { path, display_path: path, revision, offset, line: 1, column: offset + 1, before: '', after: '', matched: '阿晚' };
}
const page = { scanned: 3, skipped: [], next_cursor: null };
it('推演以目录和码点排序，翻页重叠去重，不混入同名歧义或刚换版本的章节', () => {
  const result = readingMarks([
    { ...page, items: [mention('丙', 3), mention('甲', 8), mention('甲', 1), mention('乙', 0)] },
    { ...page, items: [mention('乙', 4, 'b'), mention('丙', 3), mention('丁', 0)] },
  ], ['甲','乙','丙','丁','丁']);
  expect(result.marks.map(m => m.hit.offset)).toEqual([1,8,3]);
  expect(result.skipped).toEqual(['乙','丁']);
  const [a,b,c] = result.marks;
  const groups = revisionGroups(result.marks, {
    [a.key]: { locked: true, replacement: '小晚' }, [b.key]: { replacement: '笔友' }, [c.key]: { replacement: '阿晚' },
  });
  expect(groups).toEqual([{ path: '甲', base: 'a', label: '甲', edits: [{ offset: 8, search: '阿晚', replacement: '笔友' }] }]);
});
it('按读完该处的状态比较两稿，在人物得知的那一句分段，反向试改可逆',()=>{
  const forward=knowledgeShifts(4,1,2);
  expect(forward).toEqual([
    {first:1,last:1,original:'neitherKnows',revised:'readerOnly'},
    {first:2,last:3,original:'personOnly',revised:'bothKnow'},
  ]);
  expect(knowledgeShifts(1,4,2)).toEqual(forward.map(row=>({...row,original:row.revised,revised:row.original})));
  expect(knowledgeShifts(1,0,-1)[0].original).toBe('personOnly');
  expect(knowledgeShifts(1,0,Infinity)[0].revised).toBe('readerOnly');
  expect(knowledgeShifts(2,0,2)).toHaveLength(1);
  expect(knowledgeShifts(2,0,undefined)).toEqual([]);
  expect(knowledgeShifts(2,2,0)).toEqual([]);
});

it('提前与延后只改变中间读者前提，两个端点留给作者分别判断', () => {
  const effects = (from: number, to: number) => [0,1,2,3,4].map(i => revealEffect(i,from,to));
  expect(effects(3,1)).toEqual(['outside','new','knows','old','outside']);
  expect(effects(1,3)).toEqual(['outside','old','unsure','new','outside']);
  expect(effects(2,2)).toEqual(['outside','outside','same','outside','outside']);
});

it('身份推演按作者的主体区分同名人，保护说谎、重叠和失效的原句',()=>{
  function note(offset:number,matched:string,aspect:StoryMoment['aspect'],subject='守塔人'):NovelNote {
    return {id:matched+offset+subject,kind:'character',version:1,text:'私记',resolved:false,
      moment:{subject,aspect,order:null,strand:''},hit:{...mention('港口',offset),matched}};
  }
  const notes = [note(0,'阿晚','alias'),note(2,'阿晚','alias','同桌'),note(3,'小马','lie'),
    note(8,'陆先生','mistake'),note(9,'先生','alias'),note(13,'阿帆','reveal'),note(27,'信使','alias')];
  const locations=notes.map(n=>({id:n.id,current:n.hit.offset===27?null:n.hit,status:'verified' as const}));
  const session=identityStudy('守塔人',notes,locations,['港口']);
  const {marks}=readingMarks(session.pages,['港口']);
  expect(marks.map(m=>m.hit.matched)).toEqual(['阿晚','小马','陆先生','先生','阿帆']);
  expect(session.anchor).toBe(marks[4].key);
  expect(session.choices[marks[1].key].locked).toBe(true);
  expect(session.identity?.points[marks[3].key].overlap).toBe(true);
  expect(session.identity?.skipped[0].hit.matched).toBe('信使');
  for(const mark of marks) session.choices[mark.key]={...session.choices[mark.key],replacement:'他'};
  expect(revisionGroups(marks,session.choices)[0].edits.map(e=>e.offset)).toEqual([0,13]);
});

it('按读完原句的时间区分两条路线，新版原文不会沿用旧证据',()=>{
  const hits=[mention('序',2),mention('桥',3),mention('灯',4)];
  const paths=['序','桥','灯'];
  const {marks}=readingMarks([{...page,items:hits}],paths);
  const actors=['before',marks[1].key,'never',''].map((evidence,id)=>({name:'小晚',id,evidence}));
  const rows=witnessPositions(marks,actors);
  expect(rows.map(r=>knowledgeAt(1,r.at))).toEqual(['knows','learns','unaware','uncertain']);
  expect([0,1,2].map(index=>knowledgeAt(index,rows[1].at))).toEqual(['unaware','learns','knows']);
  const changed=readingMarks([{...page,items:[hits[0],mention('桥',3,'b'),hits[2]]}],paths);
  expect(knowledgeAt(2,witnessPositions(changed.marks,actors)[1].at)).toBe('uncertain');
});

it('只按核对过的主体和别名进入改口，跨人物相互覆盖的片段留在原文',()=>{
  const notes:NovelNote[]=['陆先生','先生','陆先生','陆先生','陆先生','陆先生','陆先生','陆先生'].map((matched,i)=>({
    id:String(i),kind:'character',version:1,text:'称呼',resolved:false,
    moment:{subject:i===1 || i===7?'同桌':'守塔人',aspect:i===3?'lie':i===4?'reveal':'alias',order:null,strand:''},
    hit:{...mention('港口',i===1?1:i*8),matched},
  }));
  const locations=notes.map(note=>({id:note.id,current:note.hit,status:'verified' as const}));
  const session=identityStudy('守塔人',notes,locations,['港口']);
  const {marks}=readingMarks(session.pages,['港口']);
  expect(session.identity?.points[marks[0].key].overlap).toBe(true);
  session.choices[marks.at(-1)!.key]={replacement:'父亲'};
  const groups=aliasCandidates(session.identity!,marks,session.choices);
  const terms=termsForAlias('守塔人',groups.get('陆先生')!);
  expect(terms.pages[0].items.map(hit=>hit.offset)).toEqual([16,40]);
  expect(terms.pages[0].next_cursor).toBeNull();
  expect(aliasCandidates(session.identity!,marks.slice(4),session.choices).get('陆先生')?.map(row=>row.hit.offset)).toEqual([40]);
});

it('伏笔试改只交出勾选且未保护的引文，送审仍按原章与原版本分组',()=>{
  const seed={...mention('私有章',1),matched:'银钥匙',after:'未选的秘密'};
  const last={...mention('结局',2,'b'),matched:'锁开了'};
  const paths=['私有章','结局'];
  const study=threadStudy(seed,[last],paths)!;
  const {marks}=readingMarks(study.pages,paths);
  const [a,b]=marks.map(m=>m.key);
  study.choices[a]={replacement:'铜钥匙'};
  study.choices[b]={locked:true,replacement:'门开了'};
  expect(threadQuotes(marks,study.choices,[b],a)).toEqual([]);
  expect(threadQuotes(marks,study.choices,[b,a],a)).toEqual([{position:1,role:'setup',quote:'银钥匙',reference:true,draft:'铜钥匙'}]);
  expect(revisionGroups(marks,study.choices)).toEqual([{path:'私有章',label:'私有章',base:'a',edits:[{offset:1,search:'银钥匙',replacement:'铜钥匙'}]}]);
  expect(threadStudy(seed,[{...seed,offset:2}],paths)).toBeUndefined();
  expect(threadStudy(seed,[last],paths.reverse())).toBeUndefined();
});

it('伏笔回填核对本次编号与选择范围，拒绝重复、附加操作和未变化的试改',()=>{
  const quotes=[{position:2,role:'payoff',quote:'风停了',draft:'风小了'}];
  const row={position:2,replacement:'叶子不动了',reason:'改成可见动作'};
  const check=(changes:unknown[],request='now')=>threadSuggestions(JSON.stringify({request,changes}),'now',quotes);
  expect(check([row])).toEqual([{...row,before:'风小了'}]);
  expect(()=>check([row],'then')).toThrow();
  expect(()=>threadSuggestions(JSON.stringify({request:'now',changes:[row]}),'now',
    [{...quotes[0],reference:true}])).toThrow();
  for(const changes of [[row,row],[{...row,position:1}],[{...row,action:'save'}],[{...row,replacement:'风小了'}]]) {
    expect(()=>check(changes)).toThrow();
  }
});
