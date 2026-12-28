import type { ReviewRoute } from './gameTrial';

const kinds = ['novel', 'character', 'relation', 'worldview', 'synopsis', 'beats', 'outline'] as const;
interface Citation {
  kind: typeof kinds[number];
  character_id?: string;
  line: number;
  column: number;
  length: number;
  digest: string;
  quote?: string;
}

export interface ReviewNote {
  scene: string;
  route: string;
  step: number;
  line: number;
  reason: string;
  question: string;
  references: Citation[];
}
export interface StoryReview { id: string; notes: ReviewNote[] }

function hash(value: unknown) {
  return typeof value === 'string' && /^[0-9a-f]{64}$/.test(value);
}

function positive(value: number) {
  return Number.isSafeInteger(value) && value > 0;
}

function validCitation(ref: Citation) {
  return ref && kinds.includes(ref.kind) && positive(ref.line) && positive(ref.column) &&
    positive(ref.length) && ref.length <= 320 && hash(ref.digest) &&
    (ref.quote === undefined || (typeof ref.quote === 'string' && Array.from(ref.quote).length === ref.length)) &&
    (ref.kind === 'character' || ref.kind === 'relation'
      ? typeof ref.character_id === 'string' && /^[0-9]{1,20}$/.test(ref.character_id)
      : ref.character_id === undefined);
}

export function parseReview(value: unknown, routes: ReviewRoute[]): StoryReview {
  const review = value as StoryReview;
  if (!review || !hash(review.id) || !Array.isArray(review.notes) || !review.notes.length || review.notes.length > 64)
    throw new Error('invalid_review');
  for (const note of review.notes) {
    if (!note || !routes.some(route => route.id === note.route) || typeof note.scene !== 'string' ||
        !note.scene || Array.from(note.scene).length > 256 || !positive(note.line) ||
        !Number.isInteger(note.step) || note.step < 0 || note.step >= 4096 ||
        typeof note.reason !== 'string' || !note.reason.trim() || Array.from(note.reason).length > 512 ||
        typeof note.question !== 'string' || Array.from(note.question).length > 256 ||
        !Array.isArray(note.references) || note.references.length > 8 || !note.references.every(validCitation))
      throw new Error('invalid_note');
  }
  return review;
}
