import { expect, it } from 'vitest';
import type { NovelNote } from '@/services/novelSearch';
import { copyNote, itinerary } from '../storyJourney';
import { viewpointMap, novelContinuity, storyOrder, orderedNotes, rhythmWindows } from '../novelContinuity';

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
