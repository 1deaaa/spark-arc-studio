import type { ArcDialogueNode, ArcScene } from './arcParser';

type Jump = { node: ArcDialogueNode; trail: string[] };

export function previewSceneRename(scenes: ArcScene[], target: ArcScene) {
  const jumps: Jump[] = [];
  const visit = (nodes: ArcDialogueNode[], trail: string[]) => {
    nodes.forEach((node, index) => {
      const here = [...trail, String(index + 1)];
      if (node.next === target.scene) jumps.push({ node, trail: here });
      node.opt?.forEach((option, i) => visit(option.dia, [...here, `${i + 1}. ${option.optn}`]));
    });
  };
  scenes.forEach((scene, index) => visit(scene.dia, [`${index + 1}. ${scene.scene}`]));
  return {
    target, original: target.scene, index: scenes.indexOf(target), jumps,
    ambiguous: scenes.some(scene => scene !== target && scene.scene === target.scene),
    snapshot: JSON.stringify(scenes),
  };
}

export type RenamePlan = ReturnType<typeof previewSceneRename>;

export function renameProblem(scenes: ArcScene[], plan: RenamePlan, name: string) {
  if (!name || /[\s<>]/.test(name) || name === plan.original) return 'invalid';
  if (scenes.some(scene => scene.scene === name)) return 'duplicate';
  return null;
}

export function applySceneRename(scenes: ArcScene[], plan: RenamePlan, name: string, move: boolean[]) {
  const problem = renameProblem(scenes, plan, name);
  if (problem) return problem;
  if (plan.index < 0 || scenes[plan.index] !== plan.target || JSON.stringify(scenes) !== plan.snapshot) return 'stale';
  // 即使内容相同，刷新后原跳转对象也可能已经脱离编辑树。
  const current = previewSceneRename(scenes, plan.target);
  if (plan.ambiguous && (move.length !== current.jumps.length ||
      current.jumps.some((_, index) => typeof move[index] !== 'boolean'))) return 'unassigned';
  plan.target.scene = name;
  current.jumps.forEach(({ node }, index) => {
    if (!plan.ambiguous || move[index]) node.next = name;
  });
  return null;
}
