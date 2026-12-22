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
