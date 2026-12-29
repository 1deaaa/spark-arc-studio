import {gameDigest, textDigest} from './gameReport';
import {trialChoice, trialMoments, trialPrefix, type GameTrial, type TrialPath} from './gameTrial';

const format='sparkarc.trial.bookmark.v1';
const maxBytes=256*1024;
const caseFormat='sparkarc.trial.case.v1';
const pairFormat='sparkarc.trial.pair.v1';

export interface TrialBookmark {
  format:typeof format;
  source:string;
  position:number;
  path:TrialPath;
  checkpoint:string;
}

// 书签只记重放输入和落点校验值，不信任从文件恢复的背包结算值或宿主动作。
async function checkpoint(trial:GameTrial, position:number, path:TrialPath) {
  const here=trial.visits[position];
  if (position>trial.visits.length || (!here && trial.status==='choice')) throw new Error('bookmark_position');
  const reached=trial.visits.slice(0,position+1);
  const {counters}=trialMoments(trial)[position];
  return gameDigest([format,trial.receipt.revision,position,path.initial,path.choices,path.events,
    reached.map(v=>v.at),here ? null : [trial.status,trial.pending,trial.key],counters]);
}

export async function createBookmark(source:string,trial:GameTrial,path:TrialPath,position:number):Promise<TrialBookmark> {
  const prefix=trialPrefix(path,trial.visits[position]);
  // 路线有时使用原文选项名，统一换成序号，书签不需要保存台词。
  const choices:number[]=[];
  for (let i=0;i<position;i++) {
    const choice=trialChoice(trial,path,i);
    if (choice===undefined) throw new Error('bookmark_choice');
    if (choice) choices.push(choice.at);
  }
  prefix.choices=choices;
  return {format,source:await textDigest(source),position,path:prefix,checkpoint:await checkpoint(trial,position,prefix)};
}

export function bookmarkFile(mark:TrialBookmark, source?:string, after?:TrialBookmark) {
  if (after && (source === undefined || after.source !== mark.source)) throw new Error('bookmark_source');
  const payload = source === undefined ? mark : {format:after ? pairFormat : caseFormat,source,mark,after};
  const blob = new Blob([JSON.stringify(payload)],{type:'application/json'});
  if (blob.size > maxBytes) throw new Error('bookmark_size');
  return blob;
}

export async function readBookmark(source:string,file:File):Promise<TrialBookmark> {
  if (file.size>maxBytes) throw new Error('bookmark_size');
  const input=JSON.parse(await file.text());
  // 对照包从等待处继续，保留作者是否触发事件的选择。两份记录的配对由离线复测命令核验。
  const packaged=input?.format===caseFormat || input?.format===pairFormat;
  if (packaged && input.source!==source) throw new Error('bookmark_source');
  const data=packaged ? input.mark : input;
  const {initial,choices,events}=data?.path ?? {};
  const name=(s:unknown)=>typeof s==='string' && !!s.trim() && Array.from(s).length<=128;
  if (data?.format!==format || !Number.isInteger(data.position) || data.position<0 || data.position>4096 ||
      !initial || typeof initial!=='object' || Array.isArray(initial) || Object.keys(initial).length>32 ||
      !Object.entries(initial).every(([k,v])=>name(k) && typeof v==='number' && Number.isInteger(v) && v>=-2147483648 && v<=2147483647) ||
      !Array.isArray(choices) || choices.length>data.position || !choices.every(n=>Number.isSafeInteger(n) && n>=0) ||
      !Array.isArray(events) || events.length>128 || !events.every(name) ||
      typeof data.checkpoint!=='string' || !/^[0-9a-f]{64}$/.test(data.checkpoint)) throw new Error('bookmark_invalid');
  if (data.source!==await textDigest(source)) throw new Error('bookmark_source');
  return {format,source:data.source,position:data.position,checkpoint:data.checkpoint,path:{initial,choices,events}};
}

export async function matchesBookmark(trial:GameTrial,bookmark:TrialBookmark) {
  const {position,path}=bookmark;
  const visit=trial.visits[position];
  if (visit && (visit.choices!==path.choices.length || visit.events!==path.events.length)) return false;
  return bookmark.checkpoint===await checkpoint(trial,position,path);
}
