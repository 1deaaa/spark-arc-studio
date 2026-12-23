import type { ReplayStep } from './arcReplay';
import type { Evidence, KnowledgePage } from './routeKnowledge';

export type ReviewRoute = { revision: string; steps: ReplayStep[]; trace: string };
export type Resolution = { revision: string; evidence: Evidence };
export type Review = ReviewRoute & {
  step: number;
  evidence: Evidence;
  resolution?: Resolution;
};

export function matchesReview(review: Review, current: ReviewRoute) {
  return !!current.trace && review.trace === current.trace &&
    JSON.stringify(review.steps) === JSON.stringify(current.steps);
}

export function sameFinding(a: Review, b: Review) {
  return a.revision === b.revision && a.step === b.step && matchesReview(a, b) &&
    (a.evidence.perspective ?? 'belief') === (b.evidence.perspective ?? 'belief') &&
    a.evidence.character === b.evidence.character && a.evidence.fact === b.evidence.fact;
}

// 只认相同访问的新版本证据。跳过台词、未知、例外和同版改标注都不能自动关闭问题。
export function resolutionFor(review: Review, current: ReviewRoute, page: KnowledgePage | null): Resolution | null {
  if (review.resolution || review.revision === current.revision || page?.revision !== current.revision ||
      !matchesReview(review, current) || page.state === 'invalid' || page.state === 'stale' || page.pause) return null;
  const stop = page.stops.find(item => item.step === review.step);
  const evidence = stop?.observations.find(item =>
    (item.perspective ?? 'belief') === (review.evidence.perspective ?? 'belief') &&
    item.character === review.evidence.character && item.fact === review.evidence.fact);
  if (evidence?.result !== 'valid' || evidence.evidence_step == null ||
      evidence.evidence_step < 0 || evidence.evidence_step >= review.step || !evidence.basis.trim()) return null;
  return { revision: current.revision, evidence };
}

export function readReviews(value: unknown): Review[] {
  const valid = (e: Evidence) => e && typeof e.character === 'string' && typeof e.fact === 'string' &&
    typeof e.basis === 'string' && Number.isSafeInteger(e.evidence_step);
  if (!Array.isArray(value)) return [];
  return value.filter((item: Review) => item && typeof item.trace === 'string' && item.trace &&
    typeof item.revision === 'string' && Array.isArray(item.steps) && Number.isSafeInteger(item.step) &&
    valid(item.evidence) && item.evidence.result === 'conflict' &&
    (!item.resolution || (typeof item.resolution.revision === 'string' &&
      valid(item.resolution.evidence) && item.resolution.evidence.result === 'valid')));
}
