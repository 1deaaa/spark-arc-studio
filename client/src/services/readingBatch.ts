import { exact, field } from './ideaFile';
import { letterVersion, parseReply, readingPath, type ReaderCopy, type ReaderReply } from './readingLetter';

const format = 'sparkarc.reading.batch.v1';
export const maxBatchBytes = 4 * 1024 * 1024;

// 处理状态只属于作者存档。读者回信中的同名字段一律忽略。
export type ReviewedReply = ReaderReply & { resolved?:number[] };

export interface ReadingBatch {
  title: string;
  question: string;
  version: string;
  copy: ReaderCopy;
  replies: ReviewedReply[];
}

function checkedLines(value: unknown) {
  if (!Array.isArray(value) || !value.length || value.length > 8192) throw new Error('invalid');
  return value.map(line => field(line, 65536));
}

// 按投影时的字段顺序重建稿本。作者文件不得被读者页当作模板或脚本接收。
export function checkedCopy(raw: unknown): ReaderCopy {
  if (!exact(raw, ['speaker','lines','branches','pause'],['lead','imprint']) || !Array.isArray(raw.branches) ||
    raw.branches.length > 32 || typeof raw.pause !== 'number' || !Number.isInteger(raw.pause)) throw new Error('invalid');
  const lines = checkedLines(raw.lines);
  if (raw.pause < 1 || raw.pause > lines.length || (raw.branches.length && raw.pause !== lines.length)) throw new Error('invalid');
  const branches = raw.branches.map(branch => {
    if (!exact(branch, ['label','lines','changes'],['turns']) || !Array.isArray(branch.changes) || branch.changes.length > 64)
      throw new Error('invalid');
    const changes = branch.changes.map(change => {
      if (!exact(change, ['item','delta']) || typeof change.delta !== 'number' || !Number.isSafeInteger(change.delta))
        throw new Error('invalid');
      return { item:field(change.item,128), delta:change.delta };
    });
    const result={label:field(branch.label,2048),lines:checkedLines(branch.lines),changes};
    if (branch.turns===undefined) return result;
    if (!Array.isArray(branch.turns) || !branch.turns.length || branch.turns.length>5 || changes.length)
      throw new Error('invalid_turns');
    let previous=-1;
    const turns=branch.turns.map(turn=>{
      if (!exact(turn,['label','at']) || typeof turn.at!=='number' || !Number.isInteger(turn.at) ||
          (previous<0 ? turn.at!==0 : turn.at<=previous) || turn.at>=result.lines.length) throw new Error('invalid_turn');
      previous=turn.at;
      return {label:field(turn.label,256),at:turn.at};
    });
    return {...result,turns};
  });
  // 同一串已选项只能对应一份已见文字和一种继续方式。禁止同一路径既结束又分岔。
  if (branches.some(b=>'turns' in b)) {
    const seen=new Map<string,string>();
    const names=new Set<string>();
    for (const branch of branches) {
      if (!('turns' in branch) || !branch.turns || names.has(branch.label)) throw new Error('invalid_paths');
      const prefix:string[]=[];
      const turns=branch.turns;
      for (const [i,turn] of turns.entries()) {
        prefix.push(turn.label);
        const key=JSON.stringify(prefix);
        const segment=JSON.stringify([!!turns[i+1],branch.lines.slice(turn.at,turns[i+1]?.at)]);
        if (seen.has(key) && seen.get(key)!==segment) throw new Error('ambiguous_path');
        seen.set(key,segment);
      }
      if (prefix.join(' → ')!==branch.label) throw new Error('invalid_label');
      names.add(branch.label);
    }
  } else if (branches.length>2) throw new Error('invalid_paths');
  const copy: ReaderCopy = { speaker:field(raw.speaker,256,true), lines, branches, pause:raw.pause };
  if (raw.lead !== undefined) {
    copy.lead = checkedLines(raw.lead);
    if (copy.lead.length > 6) throw new Error('invalid');
  }
  if (raw.imprint !== undefined) copy.imprint = field(raw.imprint,64);
  return copy;
}

export async function parseBatch(text: string): Promise<ReadingBatch> {
  if (new TextEncoder().encode(text).length > maxBatchBytes) throw new Error('invalid');
  const raw = JSON.parse(text);
  if (!exact(raw, ['format','title','question','version','copy','replies']) || raw.format !== format ||
    !Array.isArray(raw.replies) || raw.replies.length > 1000) throw new Error('invalid');
  const copy = checkedCopy(raw.copy);
  const version = await letterVersion(copy);
  if (version !== raw.version) throw new Error('different');
  const ids = new Set<string>();
  const replies = raw.replies.map(value => {
    const reply:ReviewedReply = parseReply(JSON.stringify(value),version,copy);
    if (value.resolved !== undefined) {
      const indices:unknown = value.resolved;
      if (!Array.isArray(indices) || indices.length > (reply.margins?.length ?? 0) ||
          new Set(indices).size !== indices.length ||
          indices.some(i => !Number.isInteger(i) || i<0 || i>=(reply.margins?.length ?? 0))) throw new Error('invalid');
      reply.resolved = indices;
    }
    if (ids.has(reply.id)) throw new Error('duplicate');
    ids.add(reply.id);
    return reply;
  });
  return { title:field(raw.title,80,true), question:field(raw.question,240,true), version, copy, replies };
}

export function serializeBatch({ title,question,version,copy,replies }: ReadingBatch) {
  return JSON.stringify({ format,title,question,version,copy,replies });
}

// 相同位置的唯一原句才可以直接沿用位置。增删、挪动与同句复现均由作者决定是否对应。
export function compareLines(old: string[], current: string[]) {
  function positions(lines: string[]) {
    const map = new Map<string,number[]>();
    lines.forEach((line,index) => {
      if (!map.has(line)) map.set(line,[]);
      map.get(line)!.push(index);
    });
    return map;
  }
  const before = positions(old), after = positions(current);
  return Array.from({length:Math.max(old.length,current.length)}, (_,i) => {
    const matches = after.get(old[i]) ?? [];
    return {
      old: old[i], current: current[i], index:i,
      same: old[i] === current[i] && matches.length === 1 && before.get(old[i])?.length === 1,
      candidates: matches,
    };
  });
}

// 按读到这一句时已经做出的选择归组。分流前共读的句子可合看，分流后即便同文也分开。
export function commonMargins(copy:ReaderCopy, replies:ReviewedReply[]) {
  type Group = { key:string; at:number; prefix:string; quote:string; replies:Map<string,number[]> };
  const groups = new Map<string,Group>();
  const fork = (copy.lead?.length ?? 0) + copy.lines.length;
  for (const reply of replies) {
    if (!reply.margins?.length) continue;
    const path = readingPath(copy,reply.branch);
    reply.margins.forEach(({at},index)=>{
      const branch = at < fork ? null : reply.branch;
      const route = branch===null ? undefined : copy.branches[branch];
      const steps = route?.turns?.filter(turn=>turn.at<=at-fork).map(turn=>turn.label);
      const key = JSON.stringify([steps ?? branch,at]);
      const prefix = steps?.join(' → ') ?? route?.label ?? '';
      if (!groups.has(key)) groups.set(key,{key,at,prefix,quote:path[at],replies:new Map()});
      const notes = groups.get(key)!.replies;
      notes.set(reply.id,[...(notes.get(reply.id) ?? []),index]);
    });
  }
  return [...groups.values()].filter(g=>g.replies.size>1)
    .sort((a,b)=>b.replies.size-a.replies.size || a.at-b.at);
}
