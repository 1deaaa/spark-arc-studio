import {exact,field,parseIdeaFile} from './ideaFile';
import type {IdeaContent} from './ideaDrafts';

export const returnFormat='sparkarc.return.v1';
export type PocketFields=Pick<IdeaContent,'seed'|'novel'>;

export function openPocketCopy(input:unknown) {
  if (exact(input,['format','base','file']) && input.format===returnFormat) {
    if (!exact(input.base,['seed','novel'])) throw new Error('return_fields');
    const base={seed:field(input.base.seed,8192),novel:field(input.base.novel,8192,true)};
    return {base,content:parseIdeaFile(input.file).content};
  }
  return {base:undefined,content:parseIdeaFile(input).content};
}

type Edit={start:number; end:number; rows:string[]};
type Block={base:string[];working:string[];incoming:string[]};
export type ReturnPart=Block & {key:string; field:keyof PocketFields; conflict:boolean; deletion:boolean};

function uniquePositions(rows:string[]) {
  const map=new Map<string,number>();
  rows.forEach((line,i)=>{ if(line.trim()) map.set(line,map.has(line)?-1:i); });
  return map;
}

// 只把顺序一致且唯一的整段当作对齐依据，重复句之间不猜测对应关系。
function edits(base:string[], next:string[]):Edit[] {
  const positions=uniquePositions(next);
  const original=uniquePositions(base);
  const result:Edit[]=[];
  let left=0, right=0;
  for (let i=0;i<=base.length;i++) {
    const j=i===base.length ? next.length : original.get(base[i])===i ? positions.get(base[i]) : undefined;
    if (j===undefined || j<right) continue;
    if (i>left || j>right) result.push({start:left,end:i,rows:next.slice(right,j)});
    left=i+1;
    right=j+1;
  }
  return result;
}

function blocks(base:string[], working:string[], incoming:string[]):Block[] {
  const changes=[
    ...edits(base,working).map(edit=>({...edit,side:'working' as const})),
    ...edits(base,incoming).map(edit=>({...edit,side:'incoming' as const})),
  ].sort((a,b)=>a.start-b.start || a.end-b.end);
  const result:Block[]=[];
  let offset=0;
  function unchanged(until:number) {
    if (until<=offset) return;
    const rows=base.slice(offset,until);
    result.push({base:rows,working:rows,incoming:rows});
  }
  for (let i=0;i<changes.length;) {
    const {start}=changes[i];
    unchanged(start);
    let end=changes[i].end;
    const group=[changes[i++]];
    while (i<changes.length && (changes[i].start<end || (changes[i].start===start && changes[i].end===end))) {
      end=Math.max(end,changes[i].end);
      group.push(changes[i++]);
    }
    function project(side:'working'|'incoming') {
      let pos=start;
      const lines:string[]=[];
      for (const edit of group) {
        if (edit.side!==side) continue;
        lines.push(...base.slice(pos,edit.start),...edit.rows);
        pos=edit.end;
      }
      return [...lines,...base.slice(pos,end)];
    }
    result.push({base:base.slice(start,end),working:project('working'),incoming:project('incoming')});
    offset=end;
  }
  unchanged(base.length);
  return result;
}

function same(a:string[],b:string[]) {
  return a.length===b.length && a.every((line,i)=>line===b[i]);
}

export function pocketPlan(working:PocketFields,incoming:PocketFields,base?:PocketFields) {
  const fields=['seed','novel'] as const;
  const parts=fields.flatMap(field=>{
    const split=(item:PocketFields)=>field==='seed' ? [item.seed] : item.novel.split('\n');
    const group=base ? blocks(split(base),split(working),split(incoming))
      : [{base:[],working:split(working),incoming:split(incoming)}];
    return group.map((block,i):ReturnPart=>({...block,field,key:field+i,
      conflict:!!base && !same(block.base,block.working) && !same(block.base,block.incoming),
      deletion:!!base && block.incoming.length<block.base.length}));
  });
  const offers=parts.filter(block=>!same(block.working,block.incoming) && (!base || !same(block.base,block.incoming)));
  function combine(keys:string[]) {
    const selected=new Set(keys);
    function text(field:keyof PocketFields) {
      return parts.filter(p=>p.field===field).flatMap(part=>selected.has(part.key)?part.incoming:part.working).join('\n');
    }
    return {seed:text('seed'),novel:text('novel')};
  }
  return {offers,combine};
}
