import type {ReaderFocus} from './gameTrial';
import type { ReaderReply } from './readingLetter';

export type LetterRoute = { id:string; choices:string[] };
export type ReadingPositions=ReadonlyMap<string,readonly (ReaderFocus|undefined)[]>;
export interface ReadingDecision {
  focus?:ReaderFocus;
  version:string;
  routes:string[];
  evidence: { route:string; paragraph:number|null; question:string; expectation:string; reaction:string }[];
}

// 回信只提供不可信的体验证据。操作意图由作者另填，路线编号从本次编译结果派生。
export function decisionFor(routes:readonly LetterRoute[], replies:ReaderReply[], version:string, shared:boolean) {
  if (!version || !routes.length || !replies.length || replies.some(note=>note.version !== version)) return;
  const evidence:ReadingDecision['evidence'] = [];
  for (const note of replies) {
    if (note.branch === null && routes.length !== 1) return;
    const route = routes[note.branch ?? 0];
    if (!route) return;
    evidence.push({ route:route.id, paragraph:note.line === null ? null : note.line+1, question:note.question,
      expectation:note.before, reaction:note.after });
  }
  const active = routes.filter(route => shared || evidence.some(item=>item.route === route.id));
  return { active, decision:{version,routes:active.map(route=>route.id),evidence} };
}
