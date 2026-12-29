import { fetchWithAuth } from './apiClient';
import type { TranslationRequest, DialogueCue, RecordingRequest, VoiceGuide } from './recordingSheet';
import { passageReference, novelBodyOffset, type NovelHit, type PassageReference } from './novelSearch';
import type { ExcerptBranch, ExcerptShot } from './excerptScene';

export interface ExcerptScript {
  intent?: string;
  shots?: ExcerptShot[];
  locked_lines?: number[];
  locked_frames?: number[];
  speaker: string;
  text: string;
  fork: boolean;
  branches: ExcerptBranch[];
}

export type StageReference=Pick<ExcerptScript,'speaker'|'text'|'fork'|'branches'|'shots'> & {
  version:number; cues?:DialogueCue[];
};

export interface SavedExcerpt extends ExcerptScript {
  reference?:StageReference;
  cues?: DialogueCue[];
  id: string;
  version: number;
  hit: NovelHit;
  line_sources?: Record<number, NovelHit>;
  previous_sources?: Record<number, NovelHit>;
  previous?: { hit: NovelHit; text: string } | null;
}

export type Anchor = Pick<NovelHit, 'unit_id' | 'path' | 'revision' | 'offset' | 'matched'>;

function endpoint(project: string) {
  return '/api/manuscript/' + encodeURIComponent(project) + '/excerpts';
}

export interface PassageImpact {
  status: 'verified' | 'changed';
  revision: string;
  unchecked: number;
  uses: {
    excerpt: string; version: number; source_line: number; whole: boolean;
    lines: number[]; locked: number[];
    rules: { branch: number; field: 'cost'|'reward'|'event'|'quest'|'requires'|'excludes'; name: string }[];
  }[];
}

export type ImpactResult = PassageImpact | 'unavailable' | 'invalid';

/** 只投递引用和版本。原句、路径、规则名与对白留在作者的工作台。 */
export function adaptationBrief(project: string, hits: NovelHit[], reports: ImpactResult[],
  selected: number[], partial: boolean) {
  const passages: PassageReference[] = [];
  const baseline: Pick<PassageImpact['uses'][number], 'excerpt' | 'version'>[][] = [];
  const unchecked = new Map<string, number>();
  let unresolved = 0;
  for (const [index, hit] of hits.entries()) {
    const row = reports[index];
    const reference = passageReference(hit);
    if (!row || typeof row === 'string' || row.status !== 'verified' || !reference) {
      unresolved++;
      continue;
    }
    unchecked.set(reference.unit_id, row.unchecked);
    if (!selected.includes(index) || !row.uses.length) continue;
    passages.push(reference);
    baseline.push(row.uses.map(({ excerpt, version }) => ({ excerpt, version })));
  }
  return {
    project_name: project, passages, baseline,
    scope: { partial, page_hits: hits.length, unresolved, unchecked: [...unchecked.values()].reduce((a, b) => a + b, 0) },
  };
}

export async function inspectSearchPage(project: string, hits: NovelHit[], signal: AbortSignal): Promise<ImpactResult[]> {
  const references = hits.map(passageReference);
  const input = references.filter(ref => ref !== null);
  if (!input.length) return hits.map(() => 'unavailable');
  const response = await fetchWithAuth('/api/manuscript/' + encodeURIComponent(project) + '/passage/impacts', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ input }), signal,
  });
  if (!response.ok) throw new Error(String(response.status));
  const { items } = await response.json();
  if (!Array.isArray(items) || items.length !== input.length) throw new Error('Incomplete impact response');
  let index = 0;
  return references.map(ref => ref ? items[index++] : 'unavailable');
}

export async function inspectImpact(project: string, hit: NovelHit, signal: AbortSignal): Promise<PassageImpact> {
  const reference = passageReference(hit);
  if (!reference) throw new Error('Missing passage reference');
  const response = await fetchWithAuth('/api/manuscript/' + encodeURIComponent(project) + '/passage/impact', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(reference), signal,
  });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

export async function listExcerpts(project: string, signal: AbortSignal): Promise<SavedExcerpt[]> {
  const response = await fetchWithAuth(endpoint(project), { signal });
  if (!response.ok) throw new Error(String(response.status));
  return (await response.json()).items;
}

export async function previewRecordings(project: string, item: SavedExcerpt, script: ExcerptScript,
  signal: AbortSignal): Promise<DialogueCue[]> {
  const { text, speaker, fork, branches } = script;
  const response = await fetchWithAuth(endpoint(project) + '/' + encodeURIComponent(item.id) + '/recording-preview', {
    method:'POST', headers:{ 'Content-Type':'application/json' }, signal,
    body:JSON.stringify({ version:item.version, text, speaker, fork, branches }),
  });
  if (!response.ok) throw new Error(String(response.status));
  const positions: Record<string, number | null> = await response.json();
  return (item.cues ?? []).filter(cue => Object.keys(cue.takes).length).map(cue => {
    if (!Object.hasOwn(positions, cue.key)) throw new Error('Incomplete cue preview');
    return { ...cue, line: positions[cue.key] };
  });
}

export async function findVoices(project:string,query:{language:string;speaker:string;term:string;offset:number},
  signal:AbortSignal):Promise<VoiceGuide> {
  const response=await fetchWithAuth(endpoint(project)+'/recording-guide',{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(query),signal,
  });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

export async function putExcerpt(project: string, id: string, version: number, script: ExcerptScript,
  anchor?: Anchor, detach = false): Promise<SavedExcerpt> {
  return writeExcerpt(project, id, { ...script, version, anchor, ...(detach && { detach_lines: true }) });
}

export type LinePair = { source: number; target: number };
export type RelinkSource = {action:'relink'; line:number|null; anchor:Anchor};
export type Review = RelinkSource | TranslationRequest | RecordingRequest | {action:'reference';operation:'pin'|'clear'} | { action: 'review'; anchor: Anchor; text: string; detach_lines?: boolean }
  | { action:'rewrite'; target:number; text:string }
  | { action: 'lines'; anchor: Anchor; pairs: LinePair[] } | { action: 'undo' };

export async function reviewExcerpt(project: string, item: SavedExcerpt, review: Review) {
  return writeExcerpt(project, item.id, { ...review, version: item.version });
}

async function writeExcerpt(project: string, id: string, payload: object): Promise<SavedExcerpt> {
  const response = await fetchWithAuth(endpoint(project) + '/' + id, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

// 浏览器会把段间换行渲染为 br 或块级元素，Range 文本中可能没有换行。
// 用选区前的可见字符数定位，不按第一次出现的同名句猜测。
export function excerptOffset(editor: HTMLElement, body: string, range: Range, matched: string): number {
  if (!matched || !editor.contains(range.commonAncestorContainer)) return -1;
  const prefix = document.createRange();
  prefix.selectNodeContents(editor);
  prefix.setEnd(range.startContainer, range.startOffset);
  const flat = (s: string) => s.replace(/[\r\n]/g, '').replace(/\u00a0/g, ' ');
  const raw = flat(range.toString());
  const left = flat(prefix.toString()).length + raw.length - raw.trimStart().length;
  if (flat(body) !== flat(editor.textContent || '') || flat(matched) !== raw.trim()) return -1;
  return novelBodyOffset(body, left, matched);
}

export type SourcePage = {items: NovelHit[]; more:boolean};
export async function findSourceMatches(project:string, item:SavedExcerpt, line:number|null,
  start:number, revision:string|undefined, signal:AbortSignal):Promise<SourcePage> {
  const query=new URLSearchParams({version:String(item.version),start:String(start)});
  if(line!==null) query.set('line',String(line));
  if(revision) query.set('revision',revision);
  const response=await fetchWithAuth(`${endpoint(project)}/${item.id}/matches?${query}`,{signal});
  if(!response.ok) throw new Error(String(response.status));
  return response.json();
}

export interface SourceCheck {
  line: number | null;
  current?: NovelHit | null;
  status: 'verified' | 'intact' | 'candidate' | 'removed' | 'changed' | 'missing' | 'legacy' | 'unavailable';
  display_path: string | null;
}

export async function checkExcerptSources(project: string, item: SavedExcerpt, signal: AbortSignal): Promise<SourceCheck[]> {
  const response = await fetchWithAuth(`${endpoint(project)}/${item.id}/sources?version=${item.version}`, { signal });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}
