import { offlineDocument } from './offlineDocument';
import type { letterCaptions } from './letterCaptions';
import type { ArcScene } from './arcParser';
import { excerptForks } from './excerptScene';
import { gameDigest } from './gameReport';
import template from './readingLetter.html?raw';

// 只投影读者能看到的内容，避免把原文引用、文件名、构思、动作参数或素材地址装进读者稿。
export function readerCopy(scenes: ArcScene[], pause: number) {
  const lines = scenes[0].dia.map(node => node.txt);
  const branches = excerptForks(scenes).map(fork => ({
    label: fork.optn, lines: fork.dia.map(node => node.txt), changes: fork.changes,
  }));
  return {
    speaker: scenes[0].dia[0]?.speaker ?? '', lines, branches,
    pause: branches.length ? lines.length : Math.max(1, Math.min(pause, lines.length)),
  };
}

export type ReadingTurn={label:string;at:number};
export type ReaderBranch=ReturnType<typeof readerCopy>['branches'][number] & {turns?:ReadingTurn[]};
export type ReaderCopy = Omit<ReturnType<typeof readerCopy>,'branches'> & {
  branches:ReaderBranch[];lead?:string[];imprint?:string;
};

// 旧版回信按序列化内容识别版本。统一排布公开字段，避免相同摘录因对象构造顺序不同而错版。
export function readingPassage(lines:string[],branches:ReaderBranch[]=[],pause=lines.length):ReaderCopy {
  return {speaker:'',lines,branches,pause:branches.length ? lines.length : Math.min(pause,lines.length)};
}

// 读者编号从零开始，只有作者端保留到原稿选项的对应关系。改名后禁止回退到全部路线。
export function letterEdition(source:ReaderCopy,scope:string,pause?:number,limit?:number) {
  const indices=source.branches.map((_,index)=>index);
  if (scope==='all') return {copy:source,indices};
  if (scope==='prefix') {
    // 截稿和停笔是两件事。截稿后的读者文件、链接和回信校验均只使用已寄出的段落。
    if (limit===undefined || !Number.isSafeInteger(limit) || limit<1 || limit>=source.lines.length) return null;
    return {copy:{...source,lines:source.lines.slice(0,limit),branches:[],pause:limit},indices:[]};
  }
  if (scope==='opening') {
    const end=source.lines.length;
    return {copy:{...source,branches:[],pause:Math.max(1,Math.min(pause ?? end,end))},indices:[]};
  }
  const matches=indices.filter(i=>'only:'+source.branches[i].label===scope);
  if (matches.length!==1) return null;
  return {copy:{...source,branches:[source.branches[matches[0]]]},indices:matches};
}

export function readingPath(copy:ReaderCopy, branch:number|null) {
  return [...(copy.lead ?? []), ...copy.lines, ...(branch === null ? [] : copy.branches[branch]?.lines ?? [])];
}
export const replyFormat = 'sparkarc.letter.reply.v1';
export const letterKeys = ['letter', 'mark', 'predict', 'reveal', 'finish', 'reflection', 'save', 'copy',
  'saved', 'manual', 'privacy', 'first', 'after', 'chosen', 'sendBack', 'earlier', 'suspect', 'certain', 'unknown', 'inspect', 'readText', 'unfold', 'found',
  'readingTools', 'readingSize', 'readingInk', 'readingStill', 'readingKeys', 'readingSkip', 'readingReset',
  'tapNote','marginFull','marginFocus','noteReading','exactReply','positionOnly','marked','unseen','replyMeta','receiptPreview','attachPaper','paperLimit','replayNote',
  'margins', 'marginHint', 'addMargin', 'removeMargin', 'remark', 'rewrite', 'pickQuote'] as const;

export async function letterVersion(copy: ReaderCopy) {
  // 同一稿的不同停笔位置独立统计，换标题或提问仍可在原稿查看，每封回信保留原问题。
  return gameDigest([replyFormat, copy]);
}

// 只为手头稿的几种可发范围建索引。不尝试猜测其他稿件或扫描全部停笔位置。
export async function letterEditions(source:ReaderCopy,pause?:number,limit?:number) {
  const scopes=source.branches.length ? ['all','opening',...source.branches.map(b=>'only:'+b.label)] : ['all'];
  if (letterEdition(source,'prefix',pause,limit)) scopes.push('prefix');
  return Promise.all(scopes.map(async scope=>{
    const edition=letterEdition(source,scope,pause,limit);
    if (!edition) throw new Error('invalid_scope');
    return {scope,copy:edition.copy,version:await letterVersion(edition.copy)};
  }));
}

export function printLetter(copy: ReaderCopy, version: string, meta: {
  locale: string; title: string; question: string; color: string;
  words: Record<typeof letterKeys[number], string>;
  translations?:ReturnType<typeof letterCaptions>;
  translationLabel?:string;
  revisit?:ReturnType<typeof readerPosition>;
}) {
  return offlineDocument(template, { copy, version, format: replyFormat, ...meta });
}

export type Margin = { at:number; comment:string; suggestion:string };
type PaperPreferences={size:number; ink:boolean; still:boolean};
export interface ReaderReply {
  paper?:PaperPreferences;
  margins?: Margin[];
  id: string;
  format: string;
  version: string;
  question: string;
  line: number | null;
  branch: number | null;
  inspection?: 'light' | 'text' | 'skip';
  suspicion?: number;
  confirmation?: number;
  before: string;
  after: string;
}

// 只给作者本地的回看窗口传入阅读位置，不把回信原话、批注或编号写入试读信。
export function readerPosition(copy:ReaderCopy,note:ReaderReply) {
  const lead=copy.lead?.length ?? 0;
  const focus=note.margins?.[0]?.at ?? note.confirmation ?? note.suspicion ??
    (note.line!==null ? lead+note.line : lead+copy.pause-1);
  return {focus,branch:note.branch,exposed:note.inspection==='text'||note.inspection==='light',paper:note.paper};
}

// 读者回信是未验证的个人陈述，只允许定位与展示，不能写回故事或充当引擎运行证明。
export function parseReply(raw:string,version:string,copy:ReaderCopy,
  editions?:Awaited<ReturnType<typeof letterEditions>>):ReaderReply {
  if (raw.length > 16384) throw new Error('invalid');
  let obj;
  try { obj = JSON.parse(raw); } catch { throw new Error('invalid'); }
  const matching=editions?.find(item=>item.version===obj?.version);
  if (matching) {
    copy=matching.copy;
    version=matching.version;
  }
  const fits = (text: unknown, max: number) => typeof text === 'string' && text.length <= max;
  const index = (n: unknown, length: number) => typeof n === 'number' && Number.isInteger(n) && n >= 0 && n < length;
  if (!obj || obj.format !== replyFormat || !fits(obj.id, 32) || !/^[a-f0-9]{32}$/.test(obj.id)
      || !fits(obj.before, 800) || !fits(obj.after, 800) || !fits(obj.question, 240)) throw new Error('invalid');
  if (Number.isSafeInteger(obj.pause) && obj.pause > 0 && obj.pause <= copy.lines.length && obj.pause !== copy.pause)
    throw new Error('pause:' + obj.pause);
  if (obj.version !== version) throw new Error('different');
  // 批注位置按读者实际看到的铺垫、正文、所选结局顺序编号。正文从签名对应的稿本取。
  let margins:Margin[] | undefined;
  if (obj.margins !== undefined) {
    if (!Array.isArray(obj.margins) || obj.margins.length > 4) throw new Error('invalid');
    const length = readingPath(copy,obj.branch).length;
    margins = obj.margins.map((entry:unknown) => {
      if (!entry || typeof entry!=='object') throw new Error('invalid');
      const {at,comment,suggestion} = entry as Margin;
      if (!index(at,length) || !fits(comment,180) || !fits(suggestion,180) ||
          !(comment.trim() || suggestion.trim())) throw new Error('invalid');
      return {at,comment,suggestion};
    });
  }
  if ((obj.line !== null && !index(obj.line, copy.pause)) ||
      (copy.branches.length ? !index(obj.branch, copy.branches.length) : obj.branch !== null) ||
      (obj.branch === null && obj.line === null && !(obj.before.trim() || obj.after.trim()) && obj.suspicion === undefined && obj.confirmation === undefined && !margins?.length)) throw new Error('invalid');
  const { id, format, question, line, branch, before, after, suspicion, confirmation, inspection } = obj;
  if (copy.imprint ? !['light','text','skip'].includes(inspection) : inspection !== undefined) throw new Error('invalid');
  if (suspicion !== undefined && (!copy.lead || !index(suspicion,copy.lead.length+copy.pause))) throw new Error('invalid');
  if (confirmation !== undefined && (!copy.lead || !index(confirmation,readingPath(copy,branch).length) ||
      (suspicion !== undefined && suspicion > confirmation))) throw new Error('invalid');
  let paper:PaperPreferences|undefined;
  if (obj.paper!==undefined) {
    const style=obj.paper;
    if (!style || typeof style!=='object' || Object.keys(style).length!==3 ||
        !Number.isInteger(style.size) || style.size<16 || style.size>30 || style.size%2!==0 ||
        typeof style.ink!=='boolean' || typeof style.still!=='boolean') throw new Error('invalid');
    paper={size:style.size,ink:style.ink,still:style.still};
  }
  return { id, format, question, version, line, branch, before, after, suspicion, confirmation, inspection, margins,
    ...(paper && {paper}) };
}
