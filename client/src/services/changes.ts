import { fetchWithAuth } from './apiClient';

type Channel = 'cli' | 'mcp';
export type ChangeItem = {
  request_id: string;
  digest: string;
  status: 'pending' | 'committed' | 'conflict' | 'rejected';
  source: Channel | 'reverse';
  locations?: { line: number; column: number }[];
  proposal: { path: string; base: string; edits: { search: string; replacement: string; offset?: number }[] };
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
