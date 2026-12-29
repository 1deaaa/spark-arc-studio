import type { SavedExcerpt, StageReference } from './excerptDrafts';
import { excerptFrames, excerptRows } from './excerptScene';
import { exact, field } from './ideaFile';

export type TakeFields = { translation:string; actor:string; pronunciation:string; duration_ms:number|null };
export type Take = TakeFields & { source:string; speaker:string };
export type DialogueCue = { track?:string; key:string; line:number|null; takes:Record<string,Take> };
export type CueEdit = TakeFields & {key:string};
export type RecordingRequest = {action:'recording';track?:string;language:string;edits:CueEdit[];rebind?:string;target?:number};
export type LocalClip = { file:File; source:string; speaker:string; track:string };
export type Caption = {translation:string;duration_ms:number|null};
const format='sparkarc.recording.v1';
export const languageTag=/^[a-zA-Z]{2,8}(-[a-zA-Z0-9]{1,8}){0,3}$/;
export const maxSheetBytes=4*1024*1024;

export function takeFields(take?:TakeFields):TakeFields {
  return {translation:take?.translation ?? '',actor:take?.actor ?? '',
    pronunciation:take?.pronunciation ?? '',duration_ms:take?.duration_ms ?? null};
}

export type RecordingTrack = {key:string;branch:number|null;phase:'main'|'choice'|'after';label:string;text:string;start:number};
export type Captions = {main:(Caption|undefined)[]; branches:(Caption|undefined)[][]};

export function recordingTracks(item:StageReference) {
  const tracks:RecordingTrack[]=[{key:'main',branch:null,phase:'main',label:'',text:item.text,start:0}];
  if (!item.fork) return tracks;
  for (const [i,branch] of item.branches.entries()) {
    const label=branch.label.trim();
    if (!label || item.branches.some((other,j)=>i!==j && other.label.trim()===label)) continue;
    tracks.push({key:'choice:'+label,branch:i,phase:'choice',label,text:branch.outcome,start:0});
    if (branch.consequence) tracks.push({key:'after:'+label,branch:i,phase:'after',label,
      text:branch.consequence.text,start:excerptRows(branch.outcome).length});
  }
  return tracks;
}

// 关闭分支只影响播放，保存仍按选项名保留轨道。只提示有录制资料、且原句无法唯一匹配的行。
export function branchRecordingRisks(item:StageReference, branches:StageReference['branches']) {
  const cues=item.cues?.filter(c=>c.line!==null && c.track && c.track!=='main' && Object.keys(c.takes).length);
  if(!cues?.length) return [];
  const next=new Map(recordingTracks({...item,fork:true,branches}).map(t=>[t.key,t.text]));
  return recordingTracks({...item,fork:true}).flatMap(track=>{
    const text=next.get(track.key);
    if(track.branch===null || track.text===text) return [];
    const lines=track.text.split('\n').map(s=>s.trim());
    const updated=(text??'').split('\n').map(s=>s.trim());
    if(lines.length===updated.length && lines.every((line,i)=>line===updated[i])) return [];
    const counts=new Map<string,number>();
    for(const line of [...lines,...updated]) counts.set(line,(counts.get(line)??0)+1);
    const remaining=new Set(updated);
    return cues.flatMap(cue=>{
      if(cue.track!==track.key || cue.line===null) return [];
      const source=lines[cue.line];
      if(source && remaining.has(source) && counts.get(source)===2) return [];
      return [{key:cue.key,label:track.label,source,languages:Object.keys(cue.takes)}];
    });
  });
}

function needsReview(take:Take,source:string,speaker:string) {
  return take.source!==source || take.speaker!==speaker;
}

// 逐句同步不重排段落。映射时保留原文行号和播放序号，空行不占播放位置。
export function lineImpacts(item:SavedExcerpt,text:string,targets:ReadonlySet<number>) {
  const rows=excerptRows(text);
  const frames=excerptFrames(rows,item.shots ?? []);
  const direct=new Map(item.shots?.map(shot=>[shot.line,shot]));
  const cues=new Map(item.cues?.filter(c=>(c.track??'main')==='main').map(c=>[c.line,c]));
  return rows.flatMap((row,index)=>{
    if (!targets.has(row.id)) return [];
    const frame=frames[index];
    const shot=direct.get(row.id);
    const inherited=(['bg','illustration'] as const).filter(k=>frame[k] && !shot?.[k]);
    const assigned=(['bg','sprite','illustration'] as const).filter(k=>frame[k] && shot?.[k]);
    const covered=!!frame.illustration && !!(frame.bg || frame.sprite);
    const languages=Object.entries(cues.get(row.id)?.takes ?? {})
      .filter(([,take])=>needsReview(take,row.text.trim(),item.speaker.trim())).map(([lang])=>lang);
    const locked=item.locked_frames?.includes(row.id) ?? false;
    const review=!!shot && shot.caption!==row.text;
    if (!languages.length && !review && !locked && !inherited.length) return [];
    return [{id:row.id,index,quote:row.text,locked,review,assigned,covered,inherited,languages}];
  });
}

function trackLines(item:StageReference,part:RecordingTrack) {
  const cues=new Map(item.cues?.filter(cue=>(cue.track??'main')===part.key).map(cue=>[cue.line,cue]));
  const speaker=part.branch===null ? item.speaker.trim() : '';
  return excerptRows(part.text).map(row=>({
    line:row.id, source:row.text.trim(), speaker, cue:cues.get(row.id),
  }));
}

export function recordingRows(item:StageReference,language:string,track='main') {
  const part=recordingTracks(item).find(row=>row.key===track);
  if (!part) return [];
  return trackLines(item,part).map(({cue,...row})=>{
    const take=cue?.takes[language];
    const stale=!!take && needsReview(take,row.source,row.speaker);
    return {...row,key:cue?.key,take,stale};
  });
}

// 只查已绑定且启用的轨道。按实际存有的录制语言遍历，不生成语言与台词的笛卡尔积。
export function recordingReviews(item:StageReference) {
  if (!item.cues?.length) return [];
  return recordingTracks(item).flatMap(part=>trackLines(item,part).flatMap(({cue,source,speaker},index)=>{
    if (!cue) return [];
    const takes=Object.entries(cue.takes).flatMap(([language,take])=>
      needsReview(take,source,speaker) ? [{language,take}] : []);
    return takes.length ? [{track:part.key,index,key:cue.key,source,speaker,takes}] : [];
  }));
}

export function recordingTrackTitle(track: string, t: (key: string) => string) {
  if (track === 'main') return t('recording.shared');
  return track.slice(track.indexOf(':')+1) + ' · ' + t(track.startsWith('after:') ? 'recording.later' : 'recording.immediate');
}

export interface Retake {
  key: string;
  language: string;
  track: string;
  index: number | null;
  speaker: string;
  source: string;
  previous: string;
  previousSpeaker: string;
  translation: string;
  recording: boolean;
}

// 每种语言可能来自不同一版原句。录制资料不代表音频文件已交付。
export function retakePlan(item: StageReference) {
  const rows: Retake[] = [];
  let kept = 0, inactive = 0;
  const active = new Set(recordingTracks(item).map(track => track.key));
  for (const cue of item.cues ?? []) {
    const track = cue.track ?? 'main';
    for (const [language, take] of Object.entries(cue.takes)) {
      if (cue.line === null) {
        rows.push(retakeRow(cue.key, language, track, take, null, '', ''));
      } else if (!active.has(track)) inactive++;
      else kept++;
    }
  }
  for (const row of recordingReviews(item)) {
    for (const { language, take } of row.takes) {
      rows.push(retakeRow(row.key, language, row.track, take, row.index, row.source, row.speaker));
      kept--;
    }
  }
  return { rows, kept, inactive };
}

export function retakeSheet(item: Pick<StageReference,'version'> & { id:string }, rows: Retake[],
  preview: boolean, language: string, track: string) {
  return { format:'sparkarc.retakes.v1', excerpt:item.id, version:item.version, preview,
    language:language || null, track:track || null, rows };
}

type TranslationEdit = Pick<Retake, 'key'|'language'|'track'|'source'|'speaker'|'translation'>;
export type TranslationRequest = { action:'translations'; excerpt:string; edits:TranslationEdit[] };
const translationFormat = 'sparkarc.retake-translations.v1';

export function translationForm(item: SavedExcerpt, rows: Retake[]) {
  const lines = rows.flatMap(({ key,language,track,source,speaker,translation,index }) =>
    index === null ? [] : [{ key,language,track,source,speaker,translation }]);
  return { format:translationFormat, excerpt:item.id, version:item.version, lines };
}

export function returnedTranslations(raw: string, item: SavedExcerpt, rows: Retake[]) {
  const data: unknown = JSON.parse(raw);
  if (!exact(data,['format','excerpt','version','lines']) || data.format !== translationFormat ||
    data.excerpt !== item.id || data.version !== item.version || !Array.isArray(data.lines) ||
    !data.lines.length || data.lines.length > rows.length) throw new Error('invalid_return');
  const allowed = new Map(rows.filter(row => row.index !== null).map(row => [row.key + ':' + row.language, row]));
  return data.lines.map(line => {
    if (!exact(line,['key','language','track','source','speaker','translation']) ||
        typeof line.key !== 'string' || typeof line.language !== 'string') throw new Error('invalid_return');
    const id = line.key + ':' + line.language;
    const row = allowed.get(id);
    if (!row || line.key !== row.key || line.language !== row.language || line.track !== row.track ||
        line.speaker !== row.speaker || line.source !== row.source) throw new Error('invalid_source');
    allowed.delete(id);
    const { key,language,track,source,speaker } = row;
    const translation = field(line.translation,2048).trim();
    const edit: TranslationEdit = { key,language,track,source,speaker,translation };
    return { id, row, edit };
  });
}

function retakeRow(key: string, language: string, track: string, take: Take,
  index: number | null, source: string, speaker: string): Retake {
  return { key, language, track, index, source, speaker, previous:take.source,
    previousSpeaker:take.speaker, translation:take.translation,
    recording: !!(take.actor || take.pronunciation || take.duration_ms != null) };
}

// 旧录制的各语言可能来自不同版本。按原句找候选，不能据同文推断同一位置。
export function recordingTargets(item:StageReference,orphan:DialogueCue) {
  if (orphan.line!==null) return [];
  const sources=new Set(Object.values(orphan.takes).map(take=>take.source.trim()).filter(Boolean));
  return recordingTracks(item).flatMap(part=>{
    const rows=trackLines(item,part);
    if (rows.length>256) return [];
    return rows.flatMap(({source,speaker,cue,line},index)=>{
      if (!sources.has(source)) return [];
      return [{track:part.key,index,line,source,speaker,
        before:rows[index-1]?.source,after:rows[index+1]?.source,
        occupied:!!cue && Object.keys(cue.takes).length>0,
        review:Object.entries(orphan.takes).filter(([,take])=>needsReview(take,source,speaker)).map(([lang])=>lang),
      }];
    });
  });
}

// 预览与试演使用相同顺序。后续台词接在本分支末尾，选择和等待本身不占字幕时长。
export function stageCaptions(item:StageReference,language:string,changes:Record<string,TakeFields>):Captions {
  const result:Captions={main:[],branches:[]};
  for (const track of recordingTracks(item)) {
    const lines=recordingRows(item,language,track.key).map(row=>
      row.key ? changes[row.key] ?? (row.stale ? undefined : row.take) : undefined);
    if (track.branch===null) result.main=lines;
    else (result.branches[track.branch]??=[]).push(...lines);
  }
  return result;
}

// 节奏仅用于排练提示，录制时间由作者指定。
export function readingDuration(text:string) {
  const words=text.match(/[a-zA-Z0-9]+|[^\s]/gu)?.length ?? 0;
  const breaks=text.match(/[。！？…，、,.!?]/gu)?.length ?? 0;
  return Math.max(1800,650+words*190+breaks*230);
}

export function recordingSheet(item:SavedExcerpt,language:string,track='main') {
  const rows=recordingRows(item,language,track);
  if (!rows.length || rows.some(row=>!row.key)) throw new Error('incomplete');
  return JSON.stringify({format,excerpt:item.id,language,...(track!=='main' && {track}),lines:rows.map(row=>({
    key:row.key,source:row.source,speaker:row.speaker,review:row.stale,
    ...takeFields(row.take),
  }))},null,2);
}

export function validClipTime(ms:unknown):ms is number {
  return typeof ms==='number' && Number.isInteger(ms) && ms>=300 && ms<=120000;
}

export function returnedSheet(raw:string,item:SavedExcerpt,language:string,track='main') {
  const data:unknown=JSON.parse(raw);
  if (!exact(data,['format','excerpt','language','lines'],['track']) || data.format!==format ||
      (data.track===undefined ? 'main' : data.track)!==track ||
      data.excerpt!==item.id || data.language!==language || !Array.isArray(data.lines) ||
      data.lines.length>256 || !data.lines.length) throw new Error('invalid_sheet');
  const current=new Map(recordingRows(item,language,track).map((row,index)=>[row.key,{...row,index}]));
  const seen=new Set<string>();
  const candidates:{index:number;source:string;incoming:CueEdit;original?:Take}[]=[];
  let skipped=0;
  for (const value of data.lines) {
    if (!exact(value,['key','source','speaker','translation','actor','pronunciation','duration_ms','review']) ||
        typeof value.key!=='string' || seen.has(value.key) || typeof value.review!=='boolean') throw new Error('invalid_key');
    const {key,duration_ms}=value;
    if (duration_ms!==null && !validClipTime(duration_ms)) throw new Error('invalid_duration');
    seen.add(key);
    const row=current.get(key);
    if (!row || value.source!==row.source || value.speaker!==row.speaker) {skipped++;continue;}
    const fields={translation:field(value.translation,2048,true).trim(),actor:field(value.actor,80,true).trim(),
      pronunciation:field(value.pronunciation,320,true).trim(),duration_ms};
    if (JSON.stringify(fields)===JSON.stringify(takeFields(row.take))) continue;
    candidates.push({index:row.index,source:row.source,incoming:{key,...fields},original:row.take});
  }
  return {candidates,skipped};
}

function stamp(ms:number) {
  const pad=(n:number,length=2)=>String(n).padStart(length,'0');
  return pad(Math.floor(ms/3600000))+':'+pad(Math.floor(ms/60000)%60)+':'+pad(Math.floor(ms/1000)%60)+'.'+pad(ms%1000,3);
}

export type CaptionMode='translated'|'original'|'both';
type RecordingRow=ReturnType<typeof recordingRows>[number];

function captionIssue(row:RecordingRow,mode:CaptionMode) {
  if (!row.key) return 'noKey';
  if (row.stale) return 'review';
  if (mode!=='original' && !row.take?.translation.trim()) return 'missingText';
  if (!validClipTime(row.take?.duration_ms)) return 'missingTime';
}

// 不用排练估时替代真实时长，也不把未确认的旧翻译写进成品字幕。
export function subtitleFile(rows:RecordingRow[],mode:CaptionMode='translated') {
  if (!rows.length) return null;
  const parts=['WEBVTT'];
  let time=0;
  for (const row of rows) {
    if (captionIssue(row,mode)) return null;
    const {key,take,source}=row;
    const start=stamp(time);
    time+=take!.duration_ms!;
    const lines=mode==='both'?[source,take!.translation]:[mode==='original'?source:take!.translation];
    const text=lines.flatMap(value=>value.split(/\r\n?|\n/)).filter(line=>line.trim()).join('\n')
      .replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
    parts.push([key,start+' --> '+stamp(time),text].join('\n'));
  }
  return parts.join('\n\n')+'\n';
}

export function captionPlan(item:StageReference,language:string,scope:{part:string}|{route:string},mode:CaptionMode){
  const tracks=recordingTracks(item);
  const parts='part' in scope ? tracks.filter(part=>part.key===scope.part)
    : tracks.filter(part=>part.phase==='main' || part.label===scope.route);
  // 分支改名、重名或删除后不能把开场误报成完整路线。
  if (!parts.length || ('route' in scope && !parts.some(part=>part.phase==='choice'))) return null;
  const rows=parts.flatMap(part=>recordingRows(item,language,part.key).map((row,index)=>({...row,part,index})));
  if(!rows.length || parts.some(part=>!part.text.trim()))return null;
  const issues=rows.flatMap(row=>{
    const reason=captionIssue(row,mode);
    return reason?[{part:row.part.key,index:row.index,reason,source:row.source}]:[];
  });
  return {issues,count:rows.length,seconds:rows.reduce((sum,row)=>sum+(row.take?.duration_ms??0),0)/1000,
    file:issues.length?null:subtitleFile(rows,mode)};
}

export function localClips(files:File[],rows:ReturnType<typeof recordingRows>,track:string,
  clips:Map<string,LocalClip>,single?:string) {
  const next=new Map(clips);
  const allowed=new Map(rows.map(row=>[row.key,row]));
  const keys=files.map(file=>single ?? file.name.replace(/\.[^.]+$/,''));
  const seen=new Set<string>(), repeated=new Set<string>();
  for (const key of keys) {
    if (seen.has(key)) repeated.add(key);
    seen.add(key);
  }
  let added=0;
  for (const [i,file] of files.entries()) {
    const key=keys[i],row=allowed.get(key);
    if (!row || !file.size || !/\.(wav|ogg|m4a|mp3|flac)$/i.test(file.name) || repeated.has(key) ||
        (!single && clips.has(key))) continue;
    next.set(key,{file,source:row.source,speaker:row.speaker,track});
    added++;
  }
  return {clips:next,added,skipped:files.length-added};
}

export type VoiceReference = {
  field:'actor'|'pronunciation'; value:string; speaker:string; example:string; key:string; count:number;
};
export type VoiceGuide = {
  references:VoiceReference[]; total:number; matched:number; skipped:number; next_offset:number|null;
};

// 录制提示可能包含整句语气。只给同一人物、同一词的空位提议，留给作者逐句确认。
export function voiceTargets(rows:ReturnType<typeof recordingRows>,changes:Record<string,TakeFields>,
  ref:VoiceReference,term:string,current:number) {
  const word=term.trim();
  return rows.flatMap((row,index)=>{
    const key=row.key;
    if (!key || row.stale || row.speaker!==ref.speaker || !row.source.includes(word)) return [];
    if (ref.field==='pronunciation' && !word && index!==current) return [];
    if (row.take?.[ref.field] || changes[key]?.[ref.field]) return [];
    return [{key,index,source:row.source}];
  });
}
