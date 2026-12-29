import { expect, it } from 'vitest';
import type { NovelNote } from '@/services/novelSearch';
import { copyNote, itinerary } from '../storyJourney';
import { threadGroups, threadTrail, readerQuotes, threadReviews, readerThreads, viewpointMap, novelContinuity, storyOrder, orderedNotes, rhythmWindows } from '../novelContinuity';

it('只在读到明确关联的兑现原句后收束，改序和标记版本变化不沿用旧结论', () => {
  const seed = appearance('前',0,'灯');
  seed.kind = 'clue';
  seed.resolved = true;
  seed.text = '作者秘密';
  const payoff = appearance('中',1,'亮了');
  payoff.hit.unit_id = 'u';
  payoff.hit.after = '下一句';
  payoff.moment = { aspect:'payoff', subject:'', strand:'', order:null, payoff_for:{ id:seed.id, version:1 } };
  const read = (at:number) => readerThreads(
    orderedNotes([payoff,seed],['前','中','后'],new Map([['u','中']]),'中'),
    { at, unit:'u', revision:'v', body:'🌧亮了下一句' });
  const first = read(2)[0].hit;
  const quotes = readerQuotes([{ ...first, path:'私有路径',display_path:'剧透', before:'那盏' },payoff.hit],[0,0,9]);
  expect(quotes).toEqual(['那盏灯']);
  expect(read(2)).toEqual([{ hit:seed.hit }]);
  expect(read(3)[0].payoff).toMatchObject({ matched:'亮了', before:'🌧', after:'' });
  expect(JSON.stringify(read(3))).not.toMatch(/下一句|作者秘密|resolved/);
  expect(readerThreads(orderedNotes([seed,payoff],['中','前','后'],new Map([['u','中']]),'后'))[0].payoff).toBeUndefined();
  const inspect = (paths:string[]) => threadReviews([seed,payoff],
    orderedNotes([seed,payoff],paths,new Map([['u','中']])));
  expect(inspect(['前','中'])).toEqual([]);
  expect(inspect(['中','前'])[0].issue).toBe('sequence');
  expect(inspect(['中'])[0].issue).toBe('missing');
  seed.version++;
  expect(inspect(['前','中'])[0].issue).toBe('changed');
  expect(read(3)[0].payoff).toBeUndefined();
});

function appearance(chapter: string, offset: number, text = '阿晚'): NovelNote {
  return {
    id: chapter + offset, kind: 'character', version: 1, text, resolved: false,
    hit: { path: chapter, display_path: chapter, revision: 'v', offset, line: 1, column: offset + 1,
      matched: text, before: '', after: '' },
  };
}

it('同名角色按目录与行内位置查找上一章最近记录，排除未来出场和已回收伏笔', () => {
  const current = appearance('中', 1);
  const last = appearance('前', 30);
  const clue: NovelNote = { ...appearance('前', 3, '雨'), kind: 'clue' };
  const summary = novelContinuity([
    appearance('后', 3), appearance('中', 4), last, appearance('前', 12), appearance('前', 5, '小何'),
    { ...clue, resolved: true }, { ...clue, hit: appearance('后', 6).hit }, clue, current,
  ], ['前', '中', '后'], '中');
  expect(summary.cast).toEqual([{ current, previous: last }]);
  expect(summary.clues).toEqual([clue]);
});

it('读者在本章只看光标前完整的同版标注，连上下文也不能越过揭晓处', () => {
  const clue = appearance('中', 2, '灯');
  clue.text = '作者知道答案';
  Object.assign(clue.hit, {unit_id:'u', after:'亮。凶手是她'});
  const notes = [appearance('前',0),clue,
    {...clue,hit:{...clue.hit,revision:'old'}},
    {...clue,hit:{...clue.hit,matched:'灯亮。凶手'}},
    {...clue,hit:{...clue.hit,offset:5,matched:'凶手'}}];
  const cut = {unit:'u',revision:'v',at:4,body:'🌧\n灯亮。凶手是她'};
  const {evidence} = novelContinuity(notes,['前','中'],'中',new Map([['u','中']]),cut);
  expect(evidence).toEqual([notes[0].hit,{...clue.hit,before:'🌧\n',after:'亮'}]);
  expect(JSON.stringify(evidence)).not.toMatch(/凶手|作者/);
  expect(clue.hit.after).toBe('亮。凶手是她');
});

it('目录不存在或展示名歧义时不猜测顺序', () => {
  const notes = [appearance('重名', 1), appearance('已删除', 0), appearance('中', 1)];
  const paths = ['重名', '重名', '中'];
  expect(novelContinuity(notes, paths, '中')).toMatchObject({
    skipped: 2, cast: [{ current: notes[2], previous: undefined }],
  });
  expect(novelContinuity(notes, paths, '重名').available).toBe(false);
  expect(novelContinuity(notes, paths, null).available).toBe(false);
});

it('移卷后按当前章节顺序查找上次出场，旧路径有同名副本也不回退', () => {
  const past = appearance('旧址', 0);
  past.hit.unit_id = 'a';
  const current = appearance('中', 1);
  const paths = ['新址', '中', '旧址'];
  const summary = novelContinuity([past, current], paths, '中', new Map([['a', '新址']]));
  expect(summary.cast[0].previous?.hit.display_path).toBe('新址');
  expect(past.hit.display_path).toBe('旧址');
  expect(novelContinuity([past, current], paths, '旧址', new Map()).skipped).toBe(1);
});

it('分开读者已读范围、倒叙时间与同名人物身份', () => {
  const entry = (chapter: string, order: number, subject: string, name: string): NovelNote => ({
    ...appearance(chapter, order, name),
    moment: { subject, order, aspect: 'alias', strand: '旧城' },
  });
  const past = entry('前', 20, '甲', '小雨');
  const other = entry('前', 21, '乙', '阿晚');
  const current = entry('中', 10, '甲', '阿晚');
  const reveal = entry('后', 1, '甲', '真名');
  const data = novelContinuity([reveal, current, past, other], ['前', '中', '后'], '中');
  expect(data.cast).toEqual([{ current, previous: past }]);
  expect(storyOrder(data.timeline)).toEqual([current, past, other]);
  expect(data.timeline).toEqual([past, other, current]);
  expect(data.evidence).toEqual([past.hit, other.hit]);
});

it('全书分区保留空章，区分视角、兑现与未解决的承诺，不改变读者截止位置', () => {
  const paths = Array.from({length:35}, (_,i) => '章'+i);
  const notes:NovelNote[] = [
    { ...appearance(paths[0],1), kind:'clue' },
    { ...appearance(paths[5],2), kind:'clue',resolved:true },
    { ...appearance(paths[34],1), moment:{subject:'阿晚',aspect:'pov',order:null,strand:'海'} },
    { ...appearance(paths[34],2), kind:'clue', moment:{subject:'甲',aspect:'payoff',order:null,strand:'海'} },
  ];
  const book = orderedNotes(notes,paths,new Map());
  expect(rhythmWindows(book,'promise').flatMap(x=>x.notes)).toEqual([notes[0]]);
  expect(rhythmWindows(book,'reveal','甲','海').at(-1)).toMatchObject({start:30,end:34,notes:[notes[3]]});
  expect(rhythmWindows(book,'pov','阿晚').flatMap(x=>x.notes)).toEqual([notes[2]]);
  expect(rhythmWindows(book,'cast')[3].notes).toEqual([]);
  expect(novelContinuity(notes,paths,paths[1]).evidence).toEqual([notes[0].hit]);
});

it('倒叙的末班船按跨日最短行程核对，转述、断链和环不制造矛盾', () => {
  function stop(path:string, day:number, clock:string, from_note:string|null, minutes:number) {
    return { ...appearance(path,0), moment:{ subject:'雨', strand:'', aspect:'event' as const, order:null,
      journey:{ place:path, at:clock ? {day,clock} : null, until:null, from_note, minutes, reported:false } } };
  }
  const start = stop('家',1,'23:50',null,0);
  const middle = stop('桥',1,'',start.id,20);
  const end = stop('码头',2,'00:15',middle.id,15);
  const notes = [end,middle,start];
  const book = itinerary(notes);
  expect(book.narrative[0].short).toBe(10);
  expect(book.sources(book.narrative[0]).map(s => s.note)).toEqual([start,middle,end]);
  expect(book.timed.map(s => s.note)).toEqual([start,end]);
  expect(book.gaps[0].note).toBe(middle);
  const draft = copyNote(end);
  draft.moment!.journey!.until = {day:2,clock:'00:28'};
  expect(itinerary([draft,middle,start]).narrative[0].short).toBeUndefined();
  expect(end.moment.journey.until).toBeNull();
  start.moment.journey.reported = true;
  expect(itinerary(notes).narrative[0].reason).toBe('upstream');
  expect(itinerary([end]).narrative[0].reason).toBe('missing');
  middle.moment.journey.from_note = end.id;
  expect(itinerary(notes).narrative[0].reason).toBe('cycle');
});

it('只计算相邻具名视角之间的交接，不跨未标明视角的整章推断', () => {
  const notes = ['甲','乙','戊'].map(subject => ({...appearance(subject,0),
    moment:{ subject, aspect:'pov' as const, strand:'', order:null }}));
  const result = viewpointMap(orderedNotes(notes,['甲','乙','丙','丁','戊'],new Map()));
  expect([...result.switches]).toEqual([[notes[1].id,notes[0]]]);
  expect(result.gaps).toEqual([{start:2,end:3}]);
});

it('作者按手排章节追踪同一伏笔的多处兑现，无法核实的旧句单列，读者仍只读首次有效回应',()=>{
  const seed=appearance('开场',0,'钥匙');
  seed.kind='clue';
  const payoffs=['终章','先读','旧章'].map(path=>{
    const note=appearance(path,3,path);
    note.moment={aspect:'payoff',subject:'',strand:'',order:null,payoff_for:{id:seed.id,version:1}};
    return note;
  });
  const paths=['开场','先读','终章','旧章'];
  const notes=[seed,...payoffs];
  const book=orderedNotes(notes,paths,new Map());
  const group=threadGroups(notes,book)[0];
  const inspect=()=>threadTrail(group,notes.slice(0,3),paths,new Map());
  expect(inspect().rows.map(r=>[r.note.hit.display_path,r.current,r.issue])).toEqual([
    ['先读',true,undefined],['终章',true,undefined],['旧章',false,'missing']]);
  expect(readerThreads(book)[0].payoff).toEqual(payoffs[1].hit);
  seed.version++;
  expect(inspect().rows[1].issue).toBe('changed');
  paths.reverse();
  expect(inspect().rows[0].issue).toBe('sequence');
  expect(threadTrail(group,payoffs,paths,new Map()).rows.every(row=>row.issue==='missing')).toBe(true);
});
