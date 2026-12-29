import { sizes } from '@/composables/useReadingOptions';
import { followReplay, type ReplayCursor, type ReplayStep } from './arcReplay';
import { restoreBranch, type ScriptProgressState, type StoryScene } from '@/utils/scriptProgress';

export interface PlaytestSnapshot {
  snapshot: string;
  owner: boolean;
  characters?: Record<string,string>;
  assets?: Record<string, import('./presentationService').PresentationAsset>;
}
export type PlaytestPoint = Pick<ScriptProgressState, 'sceneIndex' | 'dialogueIndex' | 'branch'>;
export type PlaytestJump = PlaytestPoint & Pick<ScriptProgressState,'choices'>;
export const issueKinds = ['typo', 'logic', 'staging', 'blocked', 'other'] as const;
export type IssueKind = typeof issueKinds[number];

function validIndex(n: unknown): n is number {
  return Number.isSafeInteger(n) && Number(n) >= 0;
}

// 单点卡只记录到达当前台词所需的活跃分支。
export function describePoint(stories: StoryScene[], point: PlaytestPoint) {
  const position = storyLocation(stories, point);
  if (!position) return null;
  const { scene, choices, node } = position;
  return { scene, choices, quote: Array.from(node.txt ?? '').slice(0, 180).join('') };
}

export function storyLocation(stories: StoryScene[], point: PlaytestPoint) {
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
    choices, node,
  };
}

const maxTrail = 1024;
export type ChoiceTrail = { start: PlaytestPoint; steps: ReplayStep[] };

function address(point: PlaytestPoint): PlaytestPoint {
  return {
    sceneIndex: point.sceneIndex, dialogueIndex: point.dialogueIndex,
    branch: point.branch?.map(({ via, index }) => ({ via, index })) ?? [],
  };
}

// 只在内存保留最近一段连续操作。跳目录、重新开局、按进度恢复都另起一段。
export function createTrail() {
  const entries: { point: PlaytestPoint; step: ReplayStep }[] = [];
  return {
    record(point: PlaytestPoint, step: ReplayStep) {
      if (entries.length === maxTrail) entries.shift();
      entries.push({ point: address(point), step });
    },
    reset() { entries.length = 0; },
    capture(): ChoiceTrail | undefined {
      if (entries.length) return { start: entries[0].point, steps: entries.map(row => row.step) };
    },
  };
}

function toPoint(cursor: ReplayCursor): PlaytestPoint {
  return {
    sceneIndex: cursor.scene, dialogueIndex: cursor.frames[0].index,
    branch: cursor.frames.slice(1).map(frame => ({ via: frame.via!, index: frame.index })),
  };
}

export function replayTrail(stories: StoryScene[], trail: ChoiceTrail, end: PlaytestPoint) {
  if (!Array.isArray(trail?.steps) || !trail.steps.length || trail.steps.length > maxTrail ||
      !storyLocation(stories, trail.start) || !storyLocation(stories, end)) return null;
  const visits = new Map<string, number>();
  const history: { point: PlaytestPoint; choice?: string; via?: number; visit: number }[] = [];
  const start = address(trail.start);
  const result = followReplay(stories.map(s => ({ scene: s.scene_name, dia: s.dlg ?? [] })), trail.steps,
    ({ cursor }, choice) => {
      const point = toPoint(cursor);
      const key = JSON.stringify(point);
      const visit = (visits.get(key) ?? 0) + 1;
      visits.set(key, visit);
      const via = trail.steps[history.length] ?? undefined;
      history.push({ point, choice, via, visit });
    }, { scene: start.sceneIndex, frames: [{ index: start.dialogueIndex }, ...start.branch!] });
  if (result?.position.kind !== 'line' || JSON.stringify(toPoint(result.position.cursor)) !== JSON.stringify(address(end))) {
    return null;
  }
  return history;
}

/** 只采用本次进入当前场景后、跳转位置之前的选择。回到同一场的入口也重新计数。 */
export function jumpFromHistory(history:NonNullable<ReturnType<typeof replayTrail>>, index:number):PlaytestJump {
  const point=address(history[index].point);
  const choices:number[]=[];
  for (let i=index; i>=0; i--) {
    const visit=history[i];
    if (visit.point.sceneIndex!==point.sceneIndex) break;
    if (i<index && visit.via!==undefined) choices.push(visit.via);
    if (visit.point.dialogueIndex===0 && !visit.point.branch?.length) {
      return {...point,choices:choices.reverse()};
    }
  }
  return point;
}

export type PlaytestLayout = { format:'wide'|'portrait'; scale:number };

export function readingLayout(scale:number): PlaytestLayout {
  return {format:window.innerWidth >= window.innerHeight ? 'wide':'portrait',scale};
}

// 只改变待对照的排版条件，两边仍用当前版本的同一帧。
export function layoutAlternatives(reader:PlaytestLayout, local:PlaytestLayout) {
  const formatChanged=reader.format!==local.format;
  const sizeChanged=reader.scale!==local.scale;
  if (!formatChanged && !sizeChanged) {
    const other:PlaytestLayout={format:reader.format==='wide'?'portrait':'wide',scale:reader.scale};
    return [{key:'opposite',layout:other}];
  }
  const options=[{key:'local',layout:local}];
  if (formatChanged && sizeChanged) {
    options.push({key:'formatOnly',layout:{format:local.format,scale:reader.scale}},
      {key:'scaleOnly',layout:{format:reader.format,scale:local.scale}});
  }
  return options;
}

// 双向白名单，设备信息和额外字段不进入本地复现。
export function checkedLayout(value:unknown): PlaytestLayout {
  if (!value || typeof value !== 'object' || !('format' in value) || !('scale' in value) ||
    (value.format !== 'wide' && value.format !== 'portrait') ||
    typeof value.scale !== 'number' || !sizes.includes(value.scale)) throw new Error('invalid_layout');
  return {format:value.format,scale:value.scale};
}

export function encodeCard(snapshot: string, point: PlaytestPoint, kind: IssueKind, note: string, quote: string,
  trail?: ChoiceTrail, layout?: PlaytestLayout) {
  return JSON.stringify({
    format: trail ? 'sparkarc.playtest.v2' : 'sparkarc.playtest.v1',
    snapshot, kind, note: note.trim(), quote, point: address(point),
    ...(layout ? {layout:checkedLayout(layout)} : {}),
    ...(trail ? { trail: { start: address(trail.start), steps: trail.steps } } : {}),
  });
}

export function readCard(raw: string, snapshot: string, stories: StoryScene[]) {
  try {
    if (raw.length > 16384) return null;
    const card = JSON.parse(raw);
    const routed = card?.format === 'sparkarc.playtest.v2';
    if ((!routed && card?.format !== 'sparkarc.playtest.v1') || typeof card.snapshot !== 'string' ||
        !issueKinds.includes(card.kind) || typeof card.note !== 'string' || card.note.length > 600) return null;
    if (snapshot !== card.snapshot) return 'mismatch' as const;
    const point: PlaytestPoint = card.point;
    const description = describePoint(stories, point);
    if (!description || card.quote !== description.quote) return null;
    const history = routed ? replayTrail(stories, card.trail, point) : null;
    if (routed && !history) return null;
    return {
      ...(card.layout !== undefined ? {layout:checkedLayout(card.layout)} : {}),
      ...description, kind: card.kind as IssueKind, note: card.note as string,
      point: address(point), ...(history ? {
        history, trail: { start: address(card.trail.start), steps: [...card.trail.steps] as ReplayStep[] },
      } : {}),
    };
  } catch {
    return null;
  }
}
