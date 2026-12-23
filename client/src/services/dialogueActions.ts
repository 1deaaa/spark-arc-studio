import type { ArcDialogueNode, ActValue } from './arcParser';

export type ActionRow = { key: string; value: string; refId?: string };
export type ActionUpdate = Pick<ArcDialogueNode, 'act' | 'action_refs'>;
type ActionResult = { update: ActionUpdate } | { error: 'invalid' | 'duplicate' | 'incomplete' | 'jsonError' | 'tracked' };

export function actionRows(node: ActionUpdate): ActionRow[] {
  return Object.entries(node.act ?? {}).map(([key, value]) => ({
    key, value: Array.isArray(value) ? value.join(', ') : value,
    refId: node.action_refs && Object.hasOwn(node.action_refs, key) ? node.action_refs[key] : undefined,
  }));
}

export function collectActions(rows: ActionRow[]): ActionResult {
  const actions = new Map<string, ActValue>();
  const refs = new Map<string, string>();
  for (const row of rows) {
    const key = row.key.trim();
    const value = row.value.trim();
    if (!key || !value) return { error: 'incomplete' };
    // 整数属性名会被 JS 提前枚举，无法保证游戏内的派发顺序。
    if (!/^\w+$/.test(key) || /^\d+$/.test(key) || /^(bg|sprite)$/i.test(key) ||
        key === '__proto__' || /[<\r\n]/.test(value)) return { error: 'invalid' };
    if (actions.has(key)) return { error: 'duplicate' };
    actions.set(key, value.includes(',') ? value.split(',').map(s => s.trim()) : value);
    if (row.refId) refs.set(key, row.refId);
  }
  return { update: {
    act: actions.size ? Object.fromEntries(actions) : undefined,
    action_refs: refs.size ? Object.fromEntries(refs) : undefined,
  } };
}

export function parseActionJson(text: string, node: ActionUpdate): ActionResult {
  const raw = text.trim() || '{}';
  let data: unknown;
  try {
    data = JSON.parse(raw);
  } catch {
    return { error: 'jsonError' };
  }
  if (!data || typeof data !== 'object' || Array.isArray(data)) return { error: 'jsonError' };
  const rows: ActionRow[] = [];
  for (const [key, value] of Object.entries(data)) {
    if (typeof value !== 'string' && !(Array.isArray(value) && value.every(v => typeof v === 'string'))) {
      return { error: 'jsonError' };
    }
    rows.push({ key, value: typeof value === 'string' ? value : value.join(',') });
  }
  // 此时只剩单层对象，键的数量应与 JSON.parse 后一致，防止重复键被静默覆盖。
  const keys = Array.from(raw.matchAll(/"(?:[^"\\]|\\.)*"\s*:?/g)).filter(match => match[0].endsWith(':'));
  if (keys.length !== rows.length) return { error: 'duplicate' };
  const result = collectActions(rows);
  if ('error' in result) return result;
  // JSON 没有独立行身份。只允许保留已标记的键，改名、删除交给可视化模式。
  for (const row of actionRows(node)) {
    if (!row.refId) continue;
    if (!result.update.act || !Object.hasOwn(result.update.act, row.key)) return { error: 'tracked' };
    (result.update.action_refs ??= {})[row.key] = row.refId;
  }
  return result;
}
