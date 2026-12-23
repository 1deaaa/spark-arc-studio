/** 可视化表格使用 JSON 标量。普通文本可省略引号，带引号可保留数字、布尔值和空值的字面文本。 */
export function parseStateValue(text: string): unknown {
  if (!text.trim()) return text;
  try {
    const parsed = JSON.parse(text);
    if (parsed === null || typeof parsed === 'boolean' || typeof parsed === 'string' ||
      (typeof parsed === 'number' && Number.isFinite(parsed))) return parsed;
  } catch {
    // 未完成的数字或引号在输入过程中仍按文本保留。
  }
  return text;
}

export function displayStateValue(value: unknown): string {
  if (typeof value === 'string' && parseStateValue(value) === value) return value;
  return JSON.stringify(value) ?? '';
}

/** 嵌套逻辑和扩展字段只能通过源码编辑，防止在编辑相邻行时丢失。 */
export function isStateRow(value: unknown, key: 'var' | 'key', operations: string[]): value is Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const row = value as Record<string, unknown>;
  const op = row.op === undefined ? operations[0] : row.op;
  if (typeof row[key] !== 'string' || typeof op !== 'string' || !operations.includes(op) ||
    !Object.keys(row).every(k => [key, 'op', 'value'].includes(k))) return false;
  if (key === 'key' && op !== 'set' && op !== 'add') return !('value' in row);
  return row.value === null || ['string', 'number', 'boolean'].includes(typeof row.value);
}
