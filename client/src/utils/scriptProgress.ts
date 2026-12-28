import { advanceReplay, followReplay, maxReplaySteps, type ReplayCursor } from '@/services/arcReplay';
import { normalizeVisitedIndexes } from './playerProgress';

type Branch = Required<ReplayCursor['frames'][number]>;

export type StoryChoice = {
  optn?: string;
  dia?: StoryDialogue[];
};

export type StoryDialogue = {
  chr?: number | string;
  speaker?: string;
  txt?: string;
  thought?: string;
  opt?: StoryChoice[];
  act?: Record<string, unknown>;
  presentation?: Record<string, unknown>;
  show?: Record<string, unknown>;
  next?: string;
};

export type StoryScene = {
  chapter?: number | string;
  guide?: string;
  scene_name?: string;
  intro?: string;
  dlg?: StoryDialogue[];
};

export type DialogueStackItem = Branch & {
  list: StoryDialogue[];
};

export type ScriptProgressState = {
  sceneIndex: number;
  dialogueIndex: number;
  updatedAt: number;
  visitedSceneIndexes: number[];
  revision?: string;
  branch?: Branch[];
  choices?: number[];
};

function isIndex(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
}

export function readScriptProgress(raw: string | null, revision: string, scenes: StoryScene[]): ScriptProgressState | null {
  if (!raw) return null;
  try {
    const saved = JSON.parse(raw) as Partial<ScriptProgressState>;
    if (!isIndex(saved?.sceneIndex) || !scenes[saved.sceneIndex]) return null;
    if (saved.revision !== undefined && saved.revision !== revision) return null;
    const sceneIndex = saved.sceneIndex;
    const dialogueIndex = isIndex(saved.dialogueIndex) ? saved.dialogueIndex : 0;
    // 老版本只记录了根对白。无法确认分支版本时回到该对白，请读者再次选择。
    const confirmed = revision && saved.revision === revision && Array.isArray(saved.branch)
      && saved.branch.every(frame => isIndex(frame?.via) && isIndex(frame?.index));
    const branch = confirmed ? saved.branch!.map(({ via, index }) => ({ via, index })) : [];
    const choices = confirmed && Array.isArray(saved.choices) && saved.choices.length <= maxReplaySteps
      && saved.choices.every(isIndex) ? saved.choices : undefined;
    return {
      sceneIndex, dialogueIndex, branch, choices, revision,
      updatedAt: Number.isFinite(saved.updatedAt) ? Number(saved.updatedAt) : Date.now(),
      visitedSceneIndexes: normalizeVisitedIndexes(saved.visitedSceneIndexes ?? [], sceneIndex, scenes.length, 'branching'),
    };
  } catch {
    return null;
  }
}

/** 仅在同场选择能走到指定的完整位置时返回之前的演出。绝不回放动作或采用缓存中的素材地址。 */
export function restoreSceneCues(scene:StoryScene, progress:ScriptProgressState) {
  const { choices, branch = [], dialogueIndex } = progress;
  if (!choices || !progress.revision || !scene.dlg) return null;
  const scenes = [{dia:scene.dlg}];
  let position = followReplay<StoryDialogue>(scenes, [])?.position;
  const cues:Record<string,unknown>[] = [];
  let used = 0;
  while (position?.kind === 'line') {
    const {frames} = position.cursor;
    if (frames[0].index > dialogueIndex) return null;
    if (frames[0].index === dialogueIndex && frames.length === branch.length + 1 &&
        branch.every((point,i)=>point.via===frames[i+1].via && point.index===frames[i+1].index)) {
      return used === choices.length ? cues : null;
    }
    const {node} = position;
    const cue = node.show ?? node.presentation;
    if (cue) cues.push(cue);
    if (!node.opt?.length && node.next) return null;
    position = advanceReplay<StoryDialogue>(scenes, position, node.opt?.length ? choices[used++] : undefined);
  }
  return null;
}

export function restoreBranch(scene: StoryScene | undefined, progress: ScriptProgressState): DialogueStackItem[] {
  const stack: DialogueStackItem[] = [];
  let node = scene?.dlg?.[progress.dialogueIndex];
  for (const { via, index } of progress.branch ?? []) {
    const list = node?.opt?.[via]?.dia;
    if (!Array.isArray(list) || !list[index]) return [];
    stack.push({ list, via, index });
    node = list[index];
  }
  return stack;
}
