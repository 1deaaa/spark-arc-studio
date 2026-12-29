import { parseWorldviewMarkdown, parseWorldviewFields, updateWorldviewField, type WorldviewField } from '../utils/worldviewMarkdown.ts';
import { propertySpec } from '../utils/worldviewCards.ts';

export const worldLimit = 1024 * 1024;
const format = 'sparkarc.world.v1';
export type WorldEntry = { title:string; body:string };
export type SeriesWorld = { format:typeof format; series:string; edition:string; entries:WorldEntry[] };

function record(value:unknown, keys:string[]):value is Record<string,unknown> {
  return !!value && typeof value==='object' && !Array.isArray(value) &&
    Object.keys(value).length===keys.length && keys.every(key=>Object.hasOwn(value,key));
}

function label(value:unknown):value is string {
  return typeof value==='string' && !!value && value===value.trim() &&
    value.length<=160 && !/[\u0000-\u001f\u007f\u2028\u2029]/.test(value);
}

export function parseSeriesWorld(raw:string):SeriesWorld {
  if (new TextEncoder().encode(raw).length>worldLimit) throw new Error('world_size');
  const value:unknown = JSON.parse(raw);
  if (!record(value,['format','series','edition','entries']) || value.format!==format ||
    !label(value.series) || !label(value.edition) || !Array.isArray(value.entries) ||
    !value.entries.length || value.entries.length>256) throw new Error('world_format');
  const titles = new Set<string>();
  const entries = value.entries.map((entry:unknown) => {
    if (!record(entry,['title','body']) || !label(entry.title) || titles.has(entry.title) ||
      typeof entry.body!=='string' || entry.body.includes('\0')) throw new Error('world_entry');
    titles.add(entry.title);
    const body = entry.body.replace(/\r\n/g,'\n').trimEnd();
    // 一条资料只允许成为一个章节，禁止正文夹带其他同级标题。
    if (body.includes('\r') || parseWorldviewMarkdown('## '+entry.title+'\n'+body).sections.length!==1)
      throw new Error('world_heading');
    return {title:entry.title,body};
  });
  return {format,series:value.series,edition:value.edition,entries};
}

export function exportSeriesWorld(series:string, edition:string, selected:WorldEntry[]) {
  const raw = JSON.stringify({format,series:series.trim(),edition:edition.trim(),
    entries:selected.map(({title,body})=>({title,body}))},null,2);
  parseSeriesWorld(raw);
  return raw;
}

export function worldDependencies(entries:WorldEntry[], available:string[]) {
  const names = new Set(available);
  const missing = new Set<string>();
  for (const {body} of entries) {
    for (const {label,value} of parseWorldviewFields(body))
      if (value && propertySpec(label).kind==='link' && !names.has(value)) missing.add(value);
  }
  return [...missing];
}

export function compareWorld<T extends WorldEntry & {legacy?:boolean}>(sections:T[], entries:WorldEntry[]) {
  const unique = new Map<string, T|null>();
  for (const section of sections) {
    if (!section.legacy) unique.set(section.title,unique.has(section.title) ? null : section);
  }
  return entries.map(entry=>{
    const local = unique.get(entry.title);
    const status = local===null ? 'ambiguous' : !local ? 'new' : local.body===entry.body ? 'same' : 'changed';
    return {entry,local,status} as const;
  });
}

function uniqueFields(body:string) {
  const fields = new Map<string,WorldviewField|null>();
  for (const field of parseWorldviewFields(body)) {
    fields.set(field.label,fields.has(field.label) ? null : field);
  }
  return fields;
}

// 快照可以只含一部分设定。没有旧条目时无法区分新增、漏选和改名。
function originOf(local:string|undefined, incoming:string, prior?:string) {
  if (prior===undefined) return 'unknown';
  if (prior===local) return 'upstream';
  if (prior===incoming) return 'localOnly';
  return 'diverged';
}

export function compareEditions(sections:WorldEntry[], entries:WorldEntry[], base?:SeriesWorld) {
  const previous = new Map(base?.entries.map(row=>[row.title,row]));
  return compareWorld(sections,entries).map(row=>{
    const prior=previous.get(row.entry.title);
    const origin=base && row.status!=='same' && row.status!=='ambiguous'
      ? originOf(row.local?.body,row.entry.body,prior?.body) : undefined;
    const fields=row.local && row.status==='changed' ? fieldSuggestions(row.local,row.entry,prior) : [];
    return {...row, prior, origin, fields};
  });
}

export function incomingChanges(rows:ReturnType<typeof compareEditions>) {
  return rows.map(row=>({
    whole:row.origin==='upstream',
    fields:row.origin==='diverged' ? row.fields.filter(f=>f.origin==='upstream').map(f=>f.label) : [],
  }));
}

// 离线报告只指向来稿的条目和行号，文件内的标题、人物名和正文不进入日志。
export function seriesReport(previous:SeriesWorld, book:SeriesWorld, incoming:SeriesWorld) {
  if (previous.series!==book.series || book.series!==incoming.series) throw new Error('series_mismatch');
  const rows=compareEditions(book.entries,incoming.entries,previous);
  const selected=incomingChanges(rows);
  return { entries:rows.map((row,i)=>{
    const labels=new Set(selected[i].fields);
    const lines=labels.size ? parseWorldviewFields(row.entry.body)
      .filter(field=>labels.has(field.label)).map(field=>field.lineIndex+1) : [];
    return { n:i+1, state:row.origin ?? row.status, in_book:!!row.local, in_previous:!!row.prior, whole:selected[i].whole, lines };
  }) };
}

// 仅同名且结构一致的唯一字段可以更新，重复字段交给作者手动处理。
export function fieldSuggestions(local:WorldEntry, entry:WorldEntry, prior?:WorldEntry) {
  const existing = uniqueFields(local.body);
  const old = prior && uniqueFields(prior.body);
  const changes: {label:string; value:string; previous?:WorldviewField;
    origin?:ReturnType<typeof originOf>; baseline?:string}[] = [];
  for (const [label,field] of uniqueFields(entry.body)) {
    const previous = existing.get(label);
    if (!label || !field || previous===null || previous?.value===field.value) continue;
    const change={label,value:field.value,previous};
    if (old) {
      const baseline=old.get(label)?.value;
      changes.push({...change,baseline,origin:originOf(previous?.value,field.value,baseline)});
    } else changes.push(change);
  }
  return changes;
}

export function selectWorldFields(local:WorldEntry, suggestions:ReturnType<typeof fieldSuggestions>) {
  let body = local.body;
  for (const {label,value,previous} of suggestions) {
    if (previous) body = updateWorldviewField(body,previous.lineIndex,{value});
    else body += (body ? '\n' : '') + '- ' + label + '：' + (value ? ' '+value : '');
  }
  return { title:local.title,body };
}

/** 仅在作者确认后按当前文档重新配对。未选择的同名模块与前言原样保留。 */
export function applySeriesWorld(source:string, entries:WorldEntry[]) {
  const updates = compareWorld(parseWorldviewMarkdown(source).sections,entries);
  const extra:string[] = [];
  const newline = source.includes('\r\n') ? '\r\n' : '\n';
  const edits = new Map<number, {end:number; body:string}>();
  for (const {entry,local,status} of updates) {
    if (status==='ambiguous') throw new Error('world_ambiguous');
    if (status==='new') extra.push('## '+entry.title+newline+entry.body.replace(/\n/g,newline));
    if (status==='changed' && local)
      edits.set(local.startOffset,{end:local.endOffset,body:entry.body.replace(/\n/g,newline)});
  }
  let offset = 0, skipUntil = 0;
  const chunks:string[] = [];
  for (const line of source.split('\n')) {
    const start = offset;
    offset += line.length + (line.endsWith('\r') ? 0 : 1);
    if (start < skipUntil) continue;
    chunks.push(line);
    const change = edits.get(start);
    if (change) {
      chunks.push(change.body + newline + (line.endsWith('\r') ? '\r' : ''));
      skipUntil = change.end;
    }
  }
  const result = chunks.join('\n');
  return result + (extra.length && result ? newline+newline : '') + extra.join(newline+newline);
}

// 只标出不再原样保留的非空行。重复行按出现次数抵消，不把段落调序当成删除。
function replacedLines(before:string, after:string) {
  const remaining=new Map<string,number>();
  for(const line of after.split('\n')) remaining.set(line,(remaining.get(line) ?? 0)+1);
  return before.split('\n').filter(line=>{
    if(!line.trim()) return false;
    const count=remaining.get(line) ?? 0;
    if(!count) return true;
    remaining.set(line,count-1);
    return false;
  });
}

export function previewSeriesWorld(source:string, entries:WorldEntry[]) {
  const result=applySeriesWorld(source,entries);
  const original=compareWorld(parseWorldviewMarkdown(source).sections,entries);
  const merged=compareWorld(parseWorldviewMarkdown(result).sections,entries);
  const changes=original.map(({entry,local},i)=>{
    const current=merged[i].local;
    if(!current || current.body!==entry.body.trimEnd()) throw new Error('world_merge');
    const replaced=local ? replacedLines(local.body,current.body) : [];
    // 只有唯一字段才对应新值。自由段落和被移除的字段仅按原句查找。
    const changes=local ? fieldSuggestions(local,current) : [];
    const lookups=changes.flatMap(({label,previous,value})=>previous?.value
      ? [{label,search:previous.value,replacement:value}] : []);
    const phrases=new Set(lookups.map(row=>row.search));
    for (const line of replaced) {
      const search=(parseWorldviewFields(line)[0]?.value ?? line).trim();
      if(search && !phrases.has(search)){
        phrases.add(search);
        lookups.push({label:'',search,replacement:''});
      }
    }
    return {title:entry.title,body:current.body,added:!local,replaced,lookups};
  });
  return {result,changes};
}
