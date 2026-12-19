import type { ArcDialogueNode, ArcScene } from './arcParser';

export interface ReplayCursor {
  scene: number;
  // 各层均使用对话序号，子层额外记录进入它的选项序号。
  frames: { index: number; via?: number }[];
}

export type ReplayPosition =
  | { kind: 'end' }
  | { kind: 'invalid'; reason: 'missing' | 'ambiguous' | 'choice' | 'cursor' }
  | { kind: 'line'; cursor: ReplayCursor; node: ArcDialogueNode };

export function startReplay(scenes: ArcScene[], scene = 0): ReplayPosition {
  return locate(scenes, { scene, frames: [{ index: 0 }] });
}

// 仅遍历叙事顺序。调用方决定如何呈现动作，回放本身永远不执行外部副作用。
function locate(scenes: ArcScene[], cursor: ReplayCursor): ReplayPosition {
  let scene = cursor.scene;
  const frames = cursor.frames.map(frame => ({ ...frame }));
  while (scene < scenes.length) {
    if (!scenes[scene] || !frames.length) return { kind: 'invalid', reason: 'cursor' };
    let list: ArcDialogueNode[] = scenes[scene].dia;
    for (let depth = 1; depth < frames.length; depth++) {
      const option = list[frames[depth - 1].index]?.opt?.[frames[depth].via ?? -1];
      if (!option) return { kind: 'invalid', reason: 'cursor' };
      list = option.dia;
    }
    const frame = frames[frames.length - 1];
    if (list[frame.index]) return { kind: 'line', cursor: { scene, frames }, node: list[frame.index] };
    if (frame.index !== list.length) return { kind: 'invalid', reason: 'cursor' };
    frames.pop();
    if (frames.length) frames[frames.length - 1].index++;
    else {
      scene++;
      frames.push({ index: 0 });
    }
  }
  return scene === scenes.length ? { kind: 'end' } : { kind: 'invalid', reason: 'cursor' };
}

export function advanceReplay(
  scenes: ArcScene[], position: Extract<ReplayPosition, { kind: 'line' }>, choice?: number,
): ReplayPosition {
  const { cursor, node } = position;
  const frames = cursor.frames.map(frame => ({ ...frame }));
  if (node.opt?.length) {
    if (choice === undefined || !node.opt[choice]) return { kind: 'invalid', reason: 'choice' };
    frames.push({ index: 0, via: choice });
  } else if (choice !== undefined) {
    return { kind: 'invalid', reason: 'choice' };
  } else if (node.next) {
    const target = scenes.findIndex(scene => scene.scene === node.next);
    if (target < 0) return { kind: 'invalid', reason: 'missing' };
    if (scenes.some((scene, index) => index !== target && scene.scene === node.next)) {
      return { kind: 'invalid', reason: 'ambiguous' };
    }
    return startReplay(scenes, target);
  } else {
    frames[frames.length - 1].index++;
  }
  return locate(scenes, { scene: cursor.scene, frames });
}
