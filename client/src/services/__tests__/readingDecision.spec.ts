import { expect,it } from 'vitest';
import { decisionFor } from '../readingDecision';
import { replyFormat } from '../readingLetter';

it('只带勾选的反馈和对应路线，改共用剧情时扩至全部，换稿后失效',()=>{
  const routes = [{id:'boat',choices:['登船']},{id:'shore',choices:['留下']}];
  const reply = {version:'a',format:replyFormat,id:'b'.repeat(32),line:2,branch:1,question:'为何',before:'找人',after:'道别'};
  const selected = decisionFor(routes,[reply],'a',false)!;
  expect(selected.active).toEqual([routes[1]]);
  expect(selected.decision.evidence).toEqual([{route:'shore',paragraph:3,question:'为何',expectation:'找人',reaction:'道别'}]);
  expect(decisionFor(routes,[reply],'a',true)?.active).toEqual(routes);
  expect(decisionFor(routes,[reply],'b',true)).toBeUndefined();
});
