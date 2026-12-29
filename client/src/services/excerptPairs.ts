import type { Anchor, SavedExcerpt } from './excerptDrafts';
import { excerptRows } from './excerptScene';

type Rows = ReturnType<typeof excerptRows>;

function positions(rows: Rows) {
  const map = new Map<string, number>();
  rows.forEach(({ text }, i) => map.set(text, map.has(text) ? -1 : i));
  return map;
}

// 只建议前后原句仍能定位的单句替换。用非空行比邻句，提交时仍使用各自的物理行号。
export function excerptPairs(item: SavedExcerpt, anchor: Anchor) {
  if (!anchor.unit_id || anchor.unit_id !== item.hit.unit_id) return [];
  const old = excerptRows(item.hit.matched);
  const fresh = excerptRows(anchor.matched);
  const stage = excerptRows(item.text);
  const prior = positions(old);
  const next = positions(fresh);
  const targets = positions(stage);
  const locked = new Set([...(item.locked_lines ?? []), ...(item.locked_frames ?? [])]);
  function neighbor(i:number, at:number, edge:number) {
    if (!old[i]) return edge;
    const text = old[i].text;
    const index = next.get(text);
    if (at < 0 || targets.get(text) !== at || prior.get(text) !== i || index == null || index < 0) return;
    return index;
  }
  return old.flatMap(({ text }, i) => {
    const at = targets.get(text);
    if (at == null || at < 0 || prior.get(text) !== i || next.has(text)) return [];
    const target = stage[at].id;
    if (locked.has(target) || item.line_sources?.[target]) return [];
    if (old.length < 2) return [];
    const lo = neighbor(i - 1, at - 1, -1);
    const hi = neighbor(i + 1, at + 1, fresh.length);
    if (lo == null || hi == null || hi - lo !== 2) return [];
    const replacement = fresh[lo + 1];
    if (!replacement || next.get(replacement.text) !== lo + 1 ||
        prior.has(replacement.text) || targets.has(replacement.text)) return [];
    return [{ target, source: replacement.id, at, from: text, to: replacement.text }];
  });
}

// 服务端用 Unicode 码点定位。保留空行及原换行宽度，避免同文或表情导致误判。
export function syncedExcerptLines(item: SavedExcerpt, anchor: Anchor) {
  const targets = new Map<number,number>();
  const sources = new Map<number,number[]>();
  if (!anchor.unit_id || !item.line_sources) return {targets,sources};
  const offsets = new Map<number,number>();
  let offset = anchor.offset;
  anchor.matched.split('\n').forEach((line,id)=>{
    if (line.trim()) offsets.set(offset,id);
    offset += Array.from(line).length + 1;
  });
  const lines = anchor.matched.split(/\r?\n/);
  for (const row of excerptRows(item.text)) {
    const link=item.line_sources[row.id];
    if (!link || link.unit_id!==anchor.unit_id || link.revision!==anchor.revision) continue;
    const id=offsets.get(link.offset);
    if (id==null || link.matched!==lines[id] || row.text!==link.matched) continue;
    targets.set(row.id,id);
    const linked=sources.get(id) ?? [];
    linked.push(row.id);
    sources.set(id,linked);
  }
  return {targets,sources};
}
