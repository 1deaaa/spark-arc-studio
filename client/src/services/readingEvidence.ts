import type { NovelPage } from './novelSearch';

/** 本页人工选段只保留可见文字和出处，不复制令牌、绝对路径、稿件身份或整章。 */
export function readingEvidence(page: NovelPage, selected: number[], hasPrevious: boolean) {
  const picks = new Set(selected);
  const excerpts = page.items.flatMap((hit, index) => picks.has(index) ? [{
    chapter: hit.display_path,
    line: hit.line,
    column: hit.column,
    excerpt: hit.before + hit.matched + hit.after,
  }] : []);
  return {
    excerpts,
    omitted_here: page.items.length - excerpts.length,
    previous_pages: hasPrevious,
    more_pages: !!page.next_cursor,
    unreadable_here: page.skipped.length,
  };
}
