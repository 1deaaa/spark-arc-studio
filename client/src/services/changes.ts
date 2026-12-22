import { fetchWithAuth } from './apiClient';

type Channel = 'cli' | 'mcp';
export type ChangeItem = {
  request_id: string;
  digest: string;
  status: 'pending' | 'committed' | 'conflict' | 'rejected' | 'verify';
  source: Channel | 'reverse';
  has_backup?: boolean;
  impact?: {
    kind: 'arc' | 'novel';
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
type Inbox = { enabled: boolean; mcp_enabled: boolean; items: ChangeItem[]; total: number };
export type ReviewAction = 'apply' | 'reverse' | 'reject';

async function request<T>(project: string, route: string, body?: object): Promise<T> {
  const response = await fetchWithAuth('/api/changes/' + encodeURIComponent(project) + route, body ? {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  } : {});
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

export const getInbox = (project: string, page: number) => request<Inbox>(project, '?offset=' + (page - 1) * 10);
export const setAccess = (project: string, enabled: boolean, channel: Channel) => request(project, '/access', { enabled, channel });
export const decide = (project: string, item: ChangeItem, action: ReviewAction, selected: number[]) =>
  request<ChangeItem>(project, '/decision', { request_id: item.request_id, digest: item.digest, action, selected });

export type BatchRow = { request_id: string; status: 'committed' | 'conflict' | 'verify' | 'skipped' };

export const applyBatch = (project: string, items: ChangeItem[], selected: Record<string, number[]>) =>
  request<{ complete: boolean; items: BatchRow[] }>(project, '/batch', {
    items: items.map(({ request_id, digest }) => ({ request_id, digest, action: 'apply', selected: selected[request_id] })),
  });

export const getOriginal = (project: string, key: string) =>
  request<{ path: string; content: string }>(project, '/original/' + encodeURIComponent(key));

export type Comparison = {
  original: string;
  current: string;
  candidate: string;
  stale: boolean;
  status: ChangeItem['status'];
  selected?: number[];
  impact?: ChangeItem['impact'];
};

export function compareChange(project: string, item: ChangeItem, selected?: number[]) {
  const query = new URLSearchParams({ digest: item.digest });
  selected?.forEach(index => query.append('selected', String(index)));
  return request<Comparison>(project, '/compare/' + encodeURIComponent(item.request_id) + '?' + query);
}
