import type { PresentationAsset } from './presentationService';
import { fetchWithAuth } from './apiClient';

type Channel = 'cli' | 'mcp';
export type ChangeItem = {
  request_id: string;
  digest: string;
  status: 'pending' | 'committed' | 'conflict' | 'rejected' | 'verify';
  source: Channel | 'reverse' | 'author' | 'native';
  revision?: string;
  has_backup?: boolean;
  relocated_from?: string;
  impact?: {
    kind: 'arc' | 'novel' | 'character' | 'worldview' | 'outline';
    image_swap?: { before: PresentationAsset; after: PresentationAsset; fingerprint: string; affected_lines: number[]; affected_count: number };
    outline_scene?: string;
    character_name?: string;
    lines: number;
    dialogues: { line: number; scene: string; choices: string[] }[];
    options: number;
    jumps: number;
    actions: number;
    visuals: number;
  } | null;
  locations?: { line: number; column: number }[];
  proposal: { group?: string; requires?: string[]; path: string; base: string; edits: { search: string; replacement: string; offset?: number }[] };
  selected?: number[];
};
export type DependencyStatus = ChangeItem['status'] | 'partial' | 'stale' | 'unavailable';
export interface ReviewGrants {
  grant_ends?: Partial<Record<Channel,number>>;
  enabled: boolean;
  mcp_enabled: boolean;
}
export interface ReviewActivity extends ReviewGrants {
  cursor: string;
}
export type Inbox = ReviewGrants & {
  cursor?: string;
  details?: Record<string, { display_path:string; updated:number; phrases?:Record<number,{search:string;replacement:string}> }>;
  items: ChangeItem[];
  total: number;
  pinned?: ChangeItem[];
  pages?: Record<string, number>;
  dependencies?: Record<string, DependencyStatus>;
};
export type ReviewAction = 'apply' | 'reverse' | 'reject';

async function request<T>(project: string, route: string, body?: object, signal?: AbortSignal): Promise<T> {
  const response = await fetchWithAuth('/api/changes/' + encodeURIComponent(project) + route, body ? {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  } : {signal,cache:'no-store'});
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

export function getReviewActivity(project:string, signal:AbortSignal):Promise<ReviewActivity> {
  return request(project, '/activity?include_grants=true', undefined, signal);
}

export function getInbox(project: string, page: number, pinned: string[] = [], reference?:string) {
  const query = new URLSearchParams({ include_activity:'true', offset: String((page - 1) * 10) });
  for (const key of pinned) query.append('pinned', key);
  if (reference) query.set('reference',reference);
  return request<Inbox>(project, '?' + query);
}
export const setAccess = (project: string, enabled: boolean, channel: Channel, minutes?: number) =>
  request(project, '/access', { enabled, channel, minutes });
export const revokeAccess = (project:string) => request(project, '/revoke-access', {});
// 查前文的位置按可见正文码点提供，回执中的位置已由服务端映射到源文件。
export function proposeNovelEdits(project: string, data: {
  path: string; base: string; group: string; requires?: string[]; edits: { search: string; replacement: string; offset: number }[];
}) {
  return request<ChangeItem>(project, '/novel-edits', data);
}

export type ImageDraftGroup = {
  path:string; base:string; title:string; lines:number[]; unseen:boolean; uncertain:boolean;
};

export function getImageOptions(project:string, asset:string, signal:AbortSignal) {
  return request<PresentationAsset[]>(project, '/image-options?asset=' + encodeURIComponent(asset), undefined, signal);
}

export function proposeImageDraft(project:string, data:Pick<ImageDraftGroup,'path'|'base'|'lines'> & {
  before:string; after:string; request_id:string;
}) {
  return request<ChangeItem>(project, '/image-draft', data);
}

export type SpeakerLine = {
  scene_index:number; scene:string; ordinal:number; choices:string[]; search:string; replacement:string;
};

export type SettingTarget={offset:number}|{group:number;unit:number};

export function proposeSettingDraft(project:string, draft:SettingTarget & {
  base:string; original:string; content:string; request_id:string;
}) {
  return request<ChangeItem>(project,'offset' in draft ? '/world-draft' : '/outline-draft',draft);
}

export function proposeProfileDraft(project: string, draft: {
  character_id: number; name: string; original: string; content: string; request_id: string;
}) {
  return request<ChangeItem>(project, '/profile-draft', draft);
}

export type SettingFollowup = {
  path: string; base: string; group: string; requires: [string];
} & (
  | { format: 'novel'; edits: { search: string; replacement: string; offset: number }[] }
  | { format: 'arc'; edits: (SpeakerLine & { speaker: string; offset: number })[] }
);

export function proposeSettingFollowup(project: string, data: SettingFollowup) {
  const { format, ...proposal } = data;
  if (format === 'novel') return proposeNovelEdits(project, proposal);
  return request<ChangeItem>(project, '/profile-dialogues', proposal);
}

export function proposeSpeakerEdits(project:string,data:{
  request_id:string; path:string; base:string; speaker:string; unit_id?:string; lines:SpeakerLine[];
}) {
  return request<ChangeItem>(project,'/speaker-edits',data);
}

export function proposeReplayEdit(project: string, data: {
  request_id: string; path: string; base: string; steps: (number | null)[]; address: number[];
  search: string; replacement: string;
}) {
  return request<ChangeItem>(project, '/replay-edit', data);
}

export const decide = (project: string, item: ChangeItem, action: ReviewAction, selected: number[]) =>
  request<ChangeItem>(project, '/decision', { request_id: item.request_id, digest: item.digest, action, selected });

export type BatchRow = { request_id: string; status: 'committed' | 'conflict' | 'verify' | 'skipped' };

export const applyBatch = (project: string, items: ChangeItem[], selected: Record<string, number[]>) =>
  request<{ complete: boolean; items: BatchRow[] }>(project, '/batch', {
    items: items.map(({ request_id, digest }) => ({ request_id, digest, action: 'apply', selected: selected[request_id] })),
  });

export const getOriginal = (project: string, key: string) =>
  request<{ path: string; content: string }>(project, '/original/' + encodeURIComponent(key));

export type TargetHit = {
  outline_scene?: string;
  offset: number;
  line: number;
  before: string;
  after: string;
  previous: string;
  following: string;
};

export type TargetChoice = { index: number; offset: number };

export function locateChange(project: string, item: ChangeItem, revision: string, index: number,
  start: number, signal: AbortSignal) {
  const query = new URLSearchParams({ digest: item.digest, revision, index: String(index), start: String(start) });
  return request<{ base: string; hits: TargetHit[]; next: number | null }>(
    project, '/targets/' + encodeURIComponent(item.request_id) + '?' + query, undefined, signal,
  );
}

export function relocateChange(project: string, item: ChangeItem, revision: string, targets: TargetChoice[]) {
  return request<ChangeItem>(project, '/relocate', { request_id: item.request_id, digest: item.digest, revision, targets });
}

export type ImageComparison = {
  sources: Record<number,string[]>;
  shots: {line:number;scene:string;speaker:string;quote:string;choices:string[];sources:number[];conditional:boolean}[];
};

export type Comparison = {
  images?: ImageComparison;
  revision?: string;
  display_path?: string;
  original: string;
  current: string;
  candidate: string;
  stale: boolean;
  status: ChangeItem['status'];
  selected?: number[];
  impact?: ChangeItem['impact'];
};

export function compareChange(project: string, item: ChangeItem, selected?: number[], signal?:AbortSignal) {
  const query = new URLSearchParams({ digest: item.digest });
  selected?.forEach(index => query.append('selected', String(index)));
  return request<Comparison>(project, '/compare/' + encodeURIComponent(item.request_id) + '?' + query, undefined, signal);
}
