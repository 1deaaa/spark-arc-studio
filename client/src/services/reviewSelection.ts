import type { ChangeItem, DependencyStatus, Inbox } from './changes';

export type Selection = Record<string, number[]>;
export const batchLimit = 10;

export function reviewItems(inbox?: Inbox) {
  return inbox ? [...inbox.items, ...(inbox.pinned ?? [])].filter(item => item.status === 'pending') : [];
}

// 重新取得同一项目内的待审记录后才还原勾选，不把旧内容和审批状态带到新页面。
export function restoreSelection(inbox: Inbox, previous: ChangeItem[], selection: Selection): Selection {
  const checked: Selection = Object.create(null);
  const known = new Map(previous.map(item => [item.request_id, item.digest]));
  for (const item of reviewItems(inbox)) {
    const key = item.request_id;
    checked[key] = item.digest && known.get(key) === item.digest ? [...(selection[key] ?? [])] : [];
  }
  return checked;
}

export function dependencyStatus(inbox: Inbox, key: string): DependencyStatus {
  const status = inbox.dependencies;
  if (status && Object.prototype.hasOwnProperty.call(status, key)) return status[key];
  const parent = inbox.items.find(item => item.request_id === key);
  if (parent?.status === 'committed' && parent.selected?.length !== parent.proposal.edits.length) return 'partial';
  return parent?.status ?? 'unavailable';
}

export function reviewBlockers(inbox: Inbox, chosen: ChangeItem[], selection: Selection) {
  const selected = new Map(chosen.map(item => [item.request_id, item]));
  return chosen.flatMap(item => (item.proposal.requires ?? []).flatMap(key => {
    const status = dependencyStatus(inbox, key);
    if (status === 'committed') return [];
    const parent = selected.get(key);
    if (status === 'pending' && parent && selection[key]?.length === parent.proposal.edits.length) return [];
    return [{ key, status, dependent: item.request_id, path: item.proposal.path }];
  }));
}
