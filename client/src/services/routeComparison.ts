import {inspectReplay,type ReplayStep} from './arcReplay';
import type {ArcScene} from './arcParser';
import {addressOf} from './routeKnowledge';

// 同稿内按选择序号分岔，按节点地址重遇。重复文案或同名选项都不能证明在同一位置。
export function compareWalks(scenes:ArcScene[],current:ReplayStep[],saved:ReplayStep[]) {
  const left=inspectReplay(scenes,current)?.history;
  const right=inspectReplay(scenes,saved)?.history;
  if (!left || !right) return null;
  let at=0;
  while (at<current.length && at<saved.length && current[at]===saved[at]) at++;
  if (at===current.length && at===saved.length) return {kind:'same' as const};
  const node=left[at].position.node;
  const start={at,text:node.txt,scene:scenes[left[at].position.cursor.scene].scene};
  if (at===saved.length) return {...start,kind:'shorter' as const};
  if (at===current.length) return {...start,kind:'longer' as const};

  const positions=new Map<string,number>();
  for (let i=right.length-1;i>at;i--) positions.set(addressOf(right[i].position.cursor).join('.'),i);
  let shared:{text:string;current:number;saved:number}|undefined;
  for (let i=at+1;i<left.length;i++) {
    const match=positions.get(addressOf(left[i].position.cursor).join('.'));
    if (match===undefined) continue;
    shared={text:left[i].position.node.txt,current:i,saved:match};
    break;
  }
  return {...start,kind:'fork' as const,shared,
    paths:[
      {key:'recorded',choice:left[at].choice,number:Number(current[at])+1,next:left[at+1]?.position.node.txt},
      {key:'savedPath',choice:right[at].choice,number:Number(saved[at])+1,next:right[at+1]?.position.node.txt},
    ]};
}
