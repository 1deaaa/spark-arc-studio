import { restoreBranch, type ScriptProgressState, type StoryScene } from '@/utils/scriptProgress';

export interface PlaytestSnapshot { snapshot: string; owner: boolean }
export type PlaytestPoint = Pick<ScriptProgressState, 'sceneIndex' | 'dialogueIndex' | 'branch'>;
export const issueKinds = ['typo', 'logic', 'staging', 'blocked', 'other'] as const;
export type IssueKind = typeof issueKinds[number];

function validIndex(n: unknown): n is number {
  return Number.isSafeInteger(n) && Number(n) >= 0;
}

// 只收录到达当前台词所需的活跃分支。回到主线后，不追踪玩家之前的其他选择。
export function describePoint(stories: StoryScene[], point: PlaytestPoint) {
  if (!validIndex(point?.sceneIndex) || !validIndex(point.dialogueIndex)) return null;
  const scene = stories[point.sceneIndex];
  let node = scene?.dlg?.[point.dialogueIndex];
  if (!node || !Array.isArray(point.branch) || point.branch.length > 64 ||
      !point.branch.every(b => validIndex(b?.via) && validIndex(b?.index))) return null;
  const stack = restoreBranch(scene, { ...point, updatedAt: 0, visitedSceneIndexes: [] });
  if (stack.length !== point.branch.length) return null;
  const choices: string[] = [];
  for (const frame of stack) {
    choices.push(node.opt?.[frame.via]?.optn || '#' + (frame.via + 1));
    node = frame.list[frame.index];
  }
  return {
    scene: scene.scene_name || '#' + (point.sceneIndex + 1),
    choices,
    quote: Array.from(node.txt ?? '').slice(0, 180).join(''),
  };
}

export function encodeCard(snapshot: string, point: PlaytestPoint, kind: IssueKind, note: string, quote: string) {
  return JSON.stringify({
    format: 'sparkarc.playtest.v1', snapshot, kind, note: note.trim(), quote,
    point: { sceneIndex: point.sceneIndex, dialogueIndex: point.dialogueIndex,
      branch: point.branch?.map(({ via, index }) => ({ via, index })) ?? [] },
  });
}

export function readCard(raw: string, snapshot: string, stories: StoryScene[]) {
  try {
    if (raw.length > 16384) return null;
    const card = JSON.parse(raw);
    if (card?.format !== 'sparkarc.playtest.v1' || typeof card.snapshot !== 'string' ||
        !issueKinds.includes(card.kind) || typeof card.note !== 'string' || card.note.length > 600) return null;
    if (snapshot !== card.snapshot) return 'mismatch' as const;
    const point: PlaytestPoint = card.point;
    const description = describePoint(stories, point);
    if (!description || card.quote !== description.quote) return null;
    return {
      ...description, kind: card.kind as IssueKind, note: card.note as string,
      point: { sceneIndex: point.sceneIndex, dialogueIndex: point.dialogueIndex,
        branch: point.branch!.map(({ via, index }) => ({ via, index })) },
    };
  } catch {
    return null;
  }
}
