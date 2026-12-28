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

export type WordingOption = {item:ChangeItem; index:number; replacement:string};
type WordingGroup = {
  location:{line:number;column:number};
  search:string;
  options:WordingOption[];
};

// 省略 offset 的唯一命中也有服务端回传的原稿行列。不能靠同名文件、同一句或当前排序推断位置。
export function wordingGroups(items:ChangeItem[]) {
  const groups=new Map<string,WordingGroup>();
  for (const item of items) {
    if (item.status!=='pending' || item.source==='reverse' || !item.proposal.base) continue;
    const {path,base,edits}=item.proposal;
    edits.forEach(({search,replacement},index)=>{
      const location=item.locations?.[index];
      if (!location || !Number.isSafeInteger(location.line) || location.line<1 ||
          !Number.isSafeInteger(location.column) || location.column<1 || !search) return;
      const key=JSON.stringify([path,base,location.line,location.column,search]);
      let group=groups.get(key);
      if (!group) {
        group={location,search,options:[]};
        groups.set(key,group);
      }
      group.options.push({item,index,replacement});
    });
  }
  return [...groups.values()].filter(({options})=>new Set(options.map(o=>o.replacement)).size>1);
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
