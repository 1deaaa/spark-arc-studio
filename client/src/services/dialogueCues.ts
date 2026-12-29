import { showKey, type ActValue, type ArcDialogueNode, type PresentationCue } from './arcParser.ts';

export type EditablePresentationKey = 'bg' | 'sprite' | 'img' | 'pending' | 'illustration' | 'characters';
export type EditablePresentationValue = ActValue | null;
export type CueChanges = Partial<Record<EditablePresentationKey, EditablePresentationValue>>;

export function cueText(raw:unknown):string {
  const value=Array.isArray(raw) ? raw[0] : raw;
  return typeof value==='string' ? value.trim() : '';
}

export function isHiddenImage(id:string) {
  return ['clear','none','hide','off'].includes(id.toLowerCase());
}

// 未指定时沿用上一幅图。空字符串表示主动退场，背景变化也会结束插图。
export function illustrationChange(cue?:{bg?:unknown;illustration?:unknown}):string|undefined {
  if (cue?.illustration === undefined) return cueText(cue?.bg) ? '' : undefined;
  const id=cueText(cue.illustration);
  return isHiddenImage(id) ? '' : id;
}

type Incoming = { kind:'known'; id:string } | { kind:'varies' };

export function incomingIllustration(lines:ArcDialogueNode[], target:ArcDialogueNode) {
  return artworkAt(lines, target, 'illustration');
}

export function backgroundAt(lines:ArcDialogueNode[], target:ArcDialogueNode) {
  return artworkAt(lines, target, 'background');
}

/** 只沿能回到本场的选项合并。背景在当前句生效，前镜指当前插图替换之前的画面。 */
function artworkAt(lines:ArcDialogueNode[], target:ArcDialogueNode, layer:'illustration'|'background'):Incoming|null {
  let result:Incoming|null=null;
  function visit(nodes:ArcDialogueNode[], initial:Incoming):Incoming|null {
    let state=initial;
    for (const node of nodes) {
      const cue=node.show ?? node.presentation;
      const bg=cueText(cue?.bg);
      if (bg) state={kind:'known',id:layer==='background' && !isHiddenImage(bg) ? bg : ''};
      if (node===target) {
        result=state;
        return null;
      }
      const change=layer==='illustration' ? illustrationChange(cue) : undefined;
      if (change!==undefined) state={kind:'known',id:change};
      if (!node.opt?.length) {
        if (node.next) return null;
        continue;
      }
      let merged:Incoming|null=null;
      for (const branch of node.opt) {
        const end=visit(branch.dia,state);
        if (result) return null;
        if (!end) continue;
        if (!merged) merged=end;
        else if (merged.kind==='varies' || end.kind==='varies' || merged.id!==end.id) merged={kind:'varies'};
      }
      if (!merged) return null;
      state=merged;
    }
    return state;
  }
  visit(lines,{kind:'known',id:''});
  return result;
}

export function illustrationPromptChange(prompt: string): CueChanges {
  return prompt ? { img: prompt, pending: null } : { img: null };
}

export function updateCues(node: ArcDialogueNode, changes: CueChanges) {
  const current = node.show ?? node.presentation ?? {};
  const next: PresentationCue = { ...current };
  const refs = { ...node.show_refs };
  for (const [key, value] of Object.entries(changes)) {
    const remove = !value?.length;
    // 旧键和短键代表同一种提示。仅在同一提示改值时继承标识。
    for (const prior of Object.keys(current)) {
      if (showKey(prior) !== key || prior === key) continue;
      if (!remove && refs[prior] && !refs[key]) refs[key] = refs[prior];
      delete refs[prior];
      delete next[prior];
    }
    if (remove) {
      delete next[key];
      delete refs[key];
    } else next[key] = value;
  }
  // 编辑器统一持有 presentation。避免遗留 show 在下一次保存时覆盖新值。
  return { presentation: Object.keys(next).length ? next : undefined, show: undefined,
    show_refs: Object.keys(refs).length ? refs : undefined };
}
