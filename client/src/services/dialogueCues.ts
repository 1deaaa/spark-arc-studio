import { showKey, type ActValue, type ArcDialogueNode, type PresentationCue } from './arcParser.ts';

export type EditablePresentationKey = 'bg' | 'sprite' | 'img' | 'pending' | 'illustration' | 'characters';
export type EditablePresentationValue = ActValue | null;
export type CueChanges = Partial<Record<EditablePresentationKey, EditablePresentationValue>>;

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
