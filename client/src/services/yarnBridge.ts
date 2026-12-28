/** Yarn 的单文件、单层选择子集。原文与行号只在本地保留，未识别的逻辑不降格成对白。 */
type Reason = 'syntax'|'flow'|'command'|'target'|'title'|'size'|'pause'|'limit';
export type YarnNote = { line:number; reason:Reason; text:string };
type Slot = { line:number; prefix:string; suffix:string; option:boolean };
export interface YarnBridge {
  original:string;
  source:string;
  slots:Map<number,Slot>;
  notes:YarnNote[];
  routes:{id:string; choices:string[]; ending:string; actions:never[]; marks:string[]}[];
  endings:number[];
  blocked:boolean;
}
type Edge = {last?:number; label?:string; jump?:string; line:number};
type Node = {title:string; line:number; edges:Edge[]; last:number};

function safe(text:string) {
  return !!text && !/[\u0000-\u001f\u007f\u0085\u2028\u2029#{}<>\[\]\\]|\/\/|^(?:@|->|=>|---|===)|__CHOICE_/.test(text);
}

export function importYarn(original:string):YarnBridge {
  const slots = new Map<number,Slot>();
  const notes:YarnNote[] = [];
  const endings:number[]=[];
  const routes:YarnBridge['routes'] = [];
  const nodes = new Map<string,Node>();
  const arc:string[] = [];
  const rows = original.split('\n');
  let blocked = false;
  function note(line:number,reason:Reason) {
    notes.push({line,reason,text:rows[line-1]?.replace(/\r$/,'') ?? ''});
    if (reason!=='pause' && reason!=='limit') blocked=true;
  }
  if (original.length>65536 || rows.length>8192) {
    note(1,'size');
    return {original,source:'',slots,notes,routes,endings,blocked};
  }
  let node:Node|undefined;
  let body = false;
  let option:Edge|undefined;
  let optionLine = false;
  let indent = '';
  function closeOption() {
    if (!option) return;
    if (!optionLine) note(option.line,'flow');
    arc.push('  </opt>');
    option=undefined;
    optionLine=false;
    indent='';
  }
  for (let i=0;i<rows.length;i++) {
    const raw = rows[i];
    const line = i+1;
    const text = raw.trim();
    if (!text || text.startsWith('//')) continue;
    if (!node) {
      const match = /^title:\s*([A-Za-z_][A-Za-z0-9_]*)$/.exec(text);
      if (!match || nodes.has(match[1])) {note(line,'title');continue;}
      node={title:match[1],line,edges:[],last:0};
      nodes.set(node.title,node);
      arc.push('# '+node.title);
      continue;
    }
    if (!body) {
      if (text==='---') body=true;
      else if (!/^(?:position|color|group|tags):/.test(text)) note(line,'syntax');
      continue;
    }
    if (text==='===') {
      if (option) {closeOption();arc.push('</choice>');}
      if (!node.last) note(node.line,'flow');
      node=undefined;
      body=false;
      continue;
    }
    const leading = raw.match(/^[ \t]*/)?.[0] ?? '';
    const tail = text.replace(/\s+#line:[A-Za-z0-9_-]+$/,'').trimEnd();
    const choice = /^->\s+(.+)$/.exec(tail);
    if (choice) {
      const label = choice[1];
      if (leading || !node.last || node.edges.some(edge=>!edge.label || edge.label===label) ||
        !safe(label) || label.includes('"') || label.length>128) {note(line,'flow');continue;}
      if (option) closeOption();
      else arc.push('<choice>');
      option={label,line};
      node.edges.push(option);
      const pos = raw.indexOf(label,raw.indexOf('->')+2);
      slots.set(arc.length,{line,prefix:raw.slice(0,pos),suffix:raw.slice(pos+label.length),option:true});
      arc.push('  <opt text="'+label+'">');
      continue;
    }
    if (option && !indent) indent=leading;
    if ((option ? !leading || leading!==indent || option.jump : !!leading || node.edges.length>0)) {
      note(line,'flow'); continue;
    }
    const pad = option ? '    ' : '';
    const jump = /^<<jump\s+([A-Za-z_][A-Za-z0-9_]*)>>$/.exec(text);
    if (jump) {
      if (!node.last) {note(line,'flow');continue;}
      if (option) {
        if (!optionLine) {
          // ARC 的跳转必须挂在对白上，加入可见停顿并明确报告。
          arc.push(pad+'[旁白]',pad+'…');
          optionLine=true;
          note(line,'pause');
        }
        option.jump=jump[1];
        option.line=line;
      } else node.edges.push({jump:jump[1],line});
      arc.push(pad+'@next '+jump[1]);
      continue;
    }
    if (!safe(tail)) {note(line,tail.includes('<<')?'command':'syntax');continue;}
    const named = /^([^:]{1,80}):\s+(.+)$/.exec(tail);
    const speaker = named?.[1].trim() ?? '旁白';
    const sentence = named?.[2] ?? tail;
    if (!safe(sentence) || !speaker || /^\d+$/.test(speaker) || (!named && tail.includes(':'))) {
      note(line,'syntax');continue;
    }
    const pos = raw.indexOf(tail)+tail.length-sentence.length;
    arc.push(pad+'['+speaker+']');
    slots.set(arc.length,{line,prefix:raw.slice(0,pos),suffix:raw.slice(pos+sentence.length),option:false});
    arc.push(pad+sentence);
    if (option) {
      optionLine=true;
      option.last=arc.length;
    } else node.last=arc.length;
  }
  if (node || !nodes.size) note(node?.line ?? 1,'flow');
  for (const item of nodes.values()) {
    for (const edge of item.edges) if (edge.jump && !nodes.has(edge.jump)) note(edge.line,'target');
  }
  const source=arc.join('\n');
  if (source.length>65536) note(1,'size');
  if (!blocked) {
    const start=nodes.values().next().value!;
    const pending:{node?:Node; last?:number; choices:string[]; steps:number}[]=[{node:start,choices:[],steps:0}];
    let budget=2048;
    let limited=false;
    while (pending.length && routes.length<32 && budget-->0) {
      const current=pending.pop()!;
      if (!current.node?.edges.length) {
        const end=current.node?.last ?? current.last!;
        endings.push(end);
        routes.push({id:'yarn-'+(routes.length+1),choices:current.choices,ending:arc[end-1].trim(),actions:[],marks:[]});
        continue;
      }
      if (current.steps>=64 || pending.length+current.node.edges.length>2048) {limited=true;continue;}
      for (const edge of [...current.node.edges].reverse()) {
        pending.push({last:edge.last,node:edge.jump ? nodes.get(edge.jump) : undefined,
          choices:edge.label ? [...current.choices,edge.label] : current.choices,steps:current.steps+1});
      }
    }
    if (limited || pending.length) note(start.line,'limit');
  }
  return {original,source,slots,notes,routes,endings,blocked};
}

/** 回写前再读一遍，只有转换结果与已试演 ARC 完全一致才交付。 */
export function restoreYarn(bridge:YarnBridge, edited:string):string|null {
  if (bridge.blocked) return null;
  const lines=bridge.original.split('\n');
  const before=bridge.source.split('\n');
  const after=edited.split('\n');
  if (before.length!==after.length) return null;
  for (let i=0;i<before.length;i++) {
    if (before[i]===after[i]) continue;
    const slot=bridge.slots.get(i);
    if (!slot) return null;
    const value=slot.option ? /^<opt text="([^"]+)">$/.exec(after[i].trim())?.[1] : after[i].trim();
    if (!value || !safe(value)) return null;
    lines[slot.line-1]=slot.prefix+value+slot.suffix;
  }
  const result=lines.join('\n');
  const verified=importYarn(result);
  return !verified.blocked && verified.source===edited ? result : null;
}
