import type { ArcScene } from './arcParser';

export type BeatKind = 'need' | 'give' | 'take' | 'set' | 'event' | 'once';
export type Beat = { kind: BeatKind; name: string; amount: number };
type Field = 'conditions' | 'effects';
export type BeatRow = Beat & { field: Field | 'once_key' | 'trigger_event'; index: number };

function list(scene: ArcScene, field: Field): unknown[] | null {
  const raw = scene[field];
  if (raw == null) return [];
  if (Array.isArray(raw)) return field === 'effects' ? raw : null;
  if (field === 'conditions' && 'all' in raw)
    return Object.keys(raw).length === 1 && Array.isArray(raw.all) ? raw.all : null;
  return [raw];
}

function asRow(field: Field, raw: unknown, index: number): BeatRow | null {
  if (!raw || typeof raw !== 'object') return null;
  const record = raw as Record<string, unknown>;
  const key = field === 'effects' ? 'key' : 'var';
  const name = record[key];
  const amount = record.value;
  if (Object.keys(record).some(k => ![key, 'op', 'value'].includes(k)) ||
    typeof name !== 'string' || typeof amount !== 'number' || !Number.isInteger(amount)) return null;
  if (field === 'conditions') return record.op === '>=' ? { kind:'need', field, index, name, amount } : null;
  if (record.op === 'add') return { kind:amount < 0 ? 'take' : 'give', field, index, name, amount:Math.abs(amount) };
  if (record.op === 'set') return { kind:'set', field, index, name, amount };
  return null;
}

// 简明模式只处理可无损往返的规则。遇到嵌套、任一满足、文本值等保留整个字段。
export function readBeats(scene: ArcScene) {
  const rows: BeatRow[] = [];
  const complex: Field[] = [];
  if (scene.trigger_event) rows.push({ kind:'event', field:'trigger_event', name:scene.trigger_event, index:0, amount:1 });
  for (const field of ['conditions','effects'] as const) {
    const items = list(scene, field)?.map((raw, index) => asRow(field, raw, index));
    if (!items || !items.every((item): item is BeatRow => item !== null)) complex.push(field);
    else rows.push(...items);
  }
  if (scene.once_key) rows.push({ kind:'once', field:'once_key', name:scene.once_key, index:0, amount:1 });
  return { rows, complex };
}

export function fieldOf(kind: BeatKind): BeatRow['field'] {
  if (kind === 'once') return 'once_key';
  if (kind === 'event') return 'trigger_event';
  return kind === 'need' ? 'conditions' : 'effects';
}

export function changeBeat(scene: ArcScene, beat: Beat, index?: number, remove = false): Partial<ArcScene> {
  const field = fieldOf(beat.kind);
  const name = beat.name.trim();
  if (!remove && (!name || Array.from(name).length > 128 || /[\r\n]/.test(name))) throw new Error('invalid_name');
  if (field === 'trigger_event' || field === 'once_key') return { [field]: remove ? undefined : name };
  const old = list(scene, field);
  if (!old || readBeats(scene).complex.includes(field) || (index !== undefined && !old[index])) throw new Error('unsupported_rule');
  const next = old.slice();
  if (remove && index !== undefined) next.splice(index, 1);
  else {
    const { amount, kind } = beat;
    const value = kind === 'take' ? -amount : amount;
    if (!Number.isInteger(value) || value < -2147483648 || value > 2147483647 ||
        (kind !== 'set' && amount < 1) || (index === undefined && next.length >= 64)) throw new Error('invalid_amount');
    next[index ?? next.length] = kind === 'need' ? { var:name, op:'>=', value }
      : { key:name, op:kind === 'set' ? 'set' : 'add', value };
  }
  return { [field]: !next.length ? null : field === 'conditions' ? { all:next } : next };
}
