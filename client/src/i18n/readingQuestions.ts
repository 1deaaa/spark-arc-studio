import card from './readingQuestions.json';

export type ReadingQuestion=keyof typeof card.questions;
export const questions=Object.keys(card.questions) as ReadingQuestion[];
export const format=card.format;

export function readingQuestions(language:keyof typeof card.evidence) {
  return {
    ...Object.fromEntries(questions.map(id=>[id,card.questions[id][language]])),
    evidence:card.evidence[language],
  };
}
