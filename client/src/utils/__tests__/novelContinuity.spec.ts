import { expect, it } from 'vitest';
import type { NovelNote } from '@/services/novelSearch';
import { novelContinuity } from '../novelContinuity';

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
