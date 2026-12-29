import { parseNovelDocument, serializeNovelDocument } from '@/utils/novelDocument';

/** 只裁掉连续相同的首尾，不把长篇切成逐字差异矩阵。 */
function changedSpan(base: string[], revised: string[]) {
  let start = 0;
  while (start < base.length && base[start] === revised[start]) start++;
  let tail = 0;
  while (tail < Math.min(base.length, revised.length) - start &&
    base[base.length - 1 - tail] === revised[revised.length - 1 - tail]) tail++;
  return { start, end: base.length - tail, tail, lines: revised.slice(start, revised.length - tail) };
}

/** 单句对照只标出首尾之间的变化范围，按码点切分以免拆开代理对。 */
export function compareDialogue(original:string, revised:string) {
  const base=Array.from(original);
  const {start,end,lines}=changedSpan(base,Array.from(revised));
  return {prefix:base.slice(0,start).join(''), removed:base.slice(start,end).join(''),
    inserted:lines.join(''), suffix:base.slice(end).join('')};
}

export function compareExcerpt(base: string, current: string) {
  const before = base.split('\n');
  const after = current.split('\n');
  const { start, tail } = changedSpan(before, after);
  const slice = (lines: string[]) => lines.slice(Math.max(0, start - 2), lines.length - tail + 2).join('\n');
  return { same: base === current, line: start + 1, parts: { base: slice(before), current: slice(after) } };
}

export function editableNovel(text: string) {
  const { body, conception } = parseNovelDocument(text);
  return text.trim() === serializeNovelDocument(body, conception);
}

/** 两侧各视作一个改动区间。必须有未改行隔开，重叠、相邻或涉及特殊排版时保留人工判断。 */
export function suggestNovelMerge(base: string, current: string, draft: string) {
  if (![base, current, draft].every(editableNovel)) return null;
  if (current === base || current === draft) return draft;
  if (draft === base) return current;
  const original = base.split('\n');
  const [first, second] = [current, draft].map(text => changedSpan(original, text.split('\n')))
    .sort((a, b) => a.start - b.start);
  if (first.end >= second.start) return null;
  const result = original.slice(0, first.start).concat(first.lines, original.slice(first.end, second.start),
    second.lines, original.slice(second.end)).join('\n');
  return editableNovel(result) ? result : null;
}
