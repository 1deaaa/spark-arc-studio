import { fetchWithAuth } from './apiClient';

type Channel = 'cli' | 'mcp';
export type ChangeItem = {
  request_id: string;
  digest: string;
  status: 'pending' | 'committed' | 'conflict' | 'rejected' | 'verify';
  source: Channel | 'reverse' | 'author' | 'native';
  revision?: string;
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
export type DependencyStatus = ChangeItem['status'] | 'partial' | 'stale' | 'unavailable';
export type Inbox = {
  enabled: boolean;
  mcp_enabled: boolean;
  items: ChangeItem[];
  total: number;
  pinned?: ChangeItem[];
  pages?: Record<string, number>;
  dependencies?: Record<string, DependencyStatus>;
};
export type ReviewAction = 'apply' | 'reverse' | 'reject';

async function request<T>(project: string, route: string, body?: object): Promise<T> {
  const response = await fetchWithAuth('/api/changes/' + encodeURIComponent(project) + route, body ? {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  } : {});
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}

export function getInbox(project: string, page: number, pinned: string[] = []) {
  const query = new URLSearchParams({ offset: String((page - 1) * 10) });
  for (const key of pinned) query.append('pinned', key);
  return request<Inbox>(project, '?' + query);
}
export const setAccess = (project: string, enabled: boolean, channel: Channel) => request(project, '/access', { enabled, channel });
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

export type Comparison = {
  display_path?: string;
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
