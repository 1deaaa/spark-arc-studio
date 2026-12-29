import type { ArcDialogueNode, ArcScene } from './arcParser';

export interface ReplayCursor {
  scene: number;
  // 各层均使用对话序号，子层额外记录进入它的选项序号。
  frames: { index: number; via?: number }[];
}

// 编辑器与公开播放器只共享叙事顺序，不需要把玩家的文本补成带私有构思的编辑节点。
type PathNode<N> = { next?: string; opt?: { optn?: string; dia?: N[] }[] };
type PathScene<N> = { scene?: string; dia: N[] };
type PathPosition<N extends PathNode<N>> =
  | { kind: 'end' }
  | { kind: 'invalid'; reason: 'missing' | 'ambiguous' | 'choice' | 'cursor' }
  | { kind: 'line'; cursor: ReplayCursor; node: N; parent?: NonNullable<N['opt']>[number] };

export type ReplayPosition = PathPosition<ArcDialogueNode>;

export function startReplay(scenes: ArcScene[], scene = 0): ReplayPosition {
  return locate(scenes, { scene, frames: [{ index: 0 }] });
}

// 仅遍历叙事顺序。调用方决定如何呈现动作，回放本身永远不执行外部副作用。
function locate<N extends PathNode<N>>(scenes: PathScene<N>[], cursor: ReplayCursor): PathPosition<N> {
  let scene = cursor.scene;
  const frames = cursor.frames.map(frame => ({ ...frame }));
  while (scene < scenes.length) {
    if (!scenes[scene] || !frames.length) return { kind: 'invalid', reason: 'cursor' };
    let parent: NonNullable<N['opt']>[number] | undefined;
    let list: N[] = scenes[scene].dia;
    for (let depth = 1; depth < frames.length; depth++) {
      const option = list[frames[depth - 1].index]?.opt?.[frames[depth].via ?? -1];
      if (!option) return { kind: 'invalid', reason: 'cursor' };
      parent = option;
      list = option.dia ?? [];
    }
    const frame = frames[frames.length - 1];
    if (list[frame.index]) return { kind: 'line', cursor: { scene, frames }, node: list[frame.index], parent };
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

// 公开播放器使用 scene_name，编辑器使用 scene。两端都要求跳转目标唯一。
export function resolveSceneTarget<T>(scenes: T[], name: string, label: (scene: T) => string | undefined) {
  let target = -1;
  for (const [index, scene] of scenes.entries()) {
    if (label(scene) !== name) continue;
    if (target !== -1) return 'ambiguous' as const;
    target = index;
  }
  return target === -1 ? 'missing' as const : target;
}

export function advanceReplay<N extends PathNode<N>>(
  scenes: PathScene<N>[], position: Extract<PathPosition<N>, { kind: 'line' }>, choice?: number,
): PathPosition<N> {
  const { cursor, node } = position;
  const frames = cursor.frames.map(frame => ({ ...frame }));
  if (node.opt?.length) {
    if (choice === undefined || !node.opt[choice]) return { kind: 'invalid', reason: 'choice' };
    frames.push({ index: 0, via: choice });
  } else if (choice !== undefined) {
    return { kind: 'invalid', reason: 'choice' };
  } else if (node.next) {
    const target = resolveSceneTarget(scenes, node.next, scene => scene.scene);
    if (typeof target !== 'number') return { kind: 'invalid', reason: target };
    return locate(scenes, { scene: target, frames: [{ index: 0 }] });
  } else {
    frames[frames.length - 1].index++;
  }
  return locate(scenes, { scene: cursor.scene, frames });
}

export type ReplayLine = Extract<ReplayPosition, { kind: 'line' }>;
export type ReplayStep = number | null;

// 只在既有历史中移动，不能跨过演出、动作、场景或选择，也不能把未走过的内容当作已读。
export function recordedDialogueEnd(history:readonly {position:ReplayLine}[],index:number) {
  let at=index;
  while (at+1<history.length) {
    const {node,cursor}=history[at].position;
    if (node.next || node.opt?.length || node.act || node.presentation || node.show ||
        history[at+1].position.cursor.scene!==cursor.scene) break;
    at++;
  }
  return at;
}
export const maxReplaySteps = 4096;

export function followReplay<N extends PathNode<N>>(
  scenes: PathScene<N>[], steps: ReplayStep[],
  onVisit?: (position: Extract<PathPosition<N>, { kind: 'line' }>, choice?: string) => void,
  start: ReplayCursor = { scene: 0, frames: [{ index: 0 }] },
) {
  if (!Array.isArray(steps) || steps.length > maxReplaySteps) return null;
  let position = locate(scenes, start);
  const choices: string[] = [];
  for (const step of steps) {
    if (position.kind !== 'line' || (step !== null && !Number.isSafeInteger(step))) return null;
    const choice = step === null ? undefined : position.node.opt?.[step];
    onVisit?.(position, choice?.optn);
    if (choice) choices.push(choice.optn ?? "");
    position = advanceReplay(scenes, position, step ?? undefined);
    if (position.kind === 'invalid') return null;
  }
  if (position.kind === 'line') onVisit?.(position);
  return { position, choices };
}

export type ReplayRecord = { format: 'sparkarc.route.v1'; revision: string; steps: ReplayStep[] };

export function restoreReplay(scenes: ArcScene[], revision: string, saved: unknown): ReplayStep[] | null {
  const record = saved as Partial<ReplayRecord> | null;
  if (!revision || record?.format !== 'sparkarc.route.v1' || record.revision !== revision ||
      !Array.isArray(record.steps) || !followReplay(scenes, record.steps)) return null;
  return [...record.steps];
}

export function inspectReplay(scenes: ArcScene[], steps: ReplayStep[]) {
  const visits = new Map<string, number>();
  const history: { position: ReplayLine; visit: number; choice?: string }[] = [];
  const run = followReplay(scenes, steps, (position, choice) => {
    const key = JSON.stringify(position.cursor);
    const visit = (visits.get(key) ?? 0) + 1;
    visits.set(key, visit);
    history.push({ position, visit, choice });
  });
  return run ? { ...run, history } : null;
}

// 只在本机保留路线结构。剪贴板和服务端仍接收原有 ReplayRecord。
export type LocalReplay = ReplayRecord & { index: number; trace: string; retestedFrom?: string; endingDigest?: string };

// 只有确实抵达末尾的走法才有结句。跳过单独承载动作、没有正文的尾行。
export function endingLine(run:ReturnType<typeof inspectReplay>) {
  if (run?.position.kind !== 'end') return null;
  for (let at=run.history.length-1;at>=0;at--) {
    const text=run.history[at].position.node.txt;
    if (text?.trim()) return {at,text};
  }
  return null;
}

export type StoredWalk = LocalReplay & { previous?: LocalReplay };

export function selectReplayVersion(stored: StoredWalk | null, revision: string) {
  const rollback = stored?.previous?.revision === revision && stored.revision !== revision;
  const saved = rollback ? stored.previous : stored;
  const other = stored && stored.revision !== revision ? stored : stored?.previous;
  const backup = other?.trace && Array.isArray(other.steps)
    ? {format:other.format,revision:other.revision,trace:other.trace,steps:other.steps,index:other.index,
       retestedFrom:other.retestedFrom,endingDigest:other.endingDigest} : undefined;
  return {saved, backup};
}

function routeStructure(scenes: ArcScene[], {cursor, node}: ReplayLine) {
  return [
    cursor, scenes[cursor.scene].scene, scenes[cursor.scene].dia.length,
    node.speaker || node.chr, node.next ?? '', node.opt?.map(option => [option.optn, option.dia.length]) ?? [],
  ] as const;
}

export function replayTrace(scenes: ArcScene[], run: NonNullable<ReturnType<typeof inspectReplay>>): string {
  const seen = new Map<string, number>();
  const order = run.history.map(({position}) => {
    const signature = JSON.stringify(routeStructure(scenes,position));
    if (!seen.has(signature)) seen.set(signature, seen.size);
    return seen.get(signature);
  });
  return JSON.stringify([run.position.kind, [...seen.keys()], order]);
}

// 只沿上次实际走过的路径比较。发生差异的那一步留给作者，不按旧序号猜新选项。
export function replayDifference(scenes: ArcScene[], saved: LocalReplay) {
  if (saved.format !== 'sparkarc.route.v1' || !Array.isArray(saved.steps) ||
      saved.steps.length > maxReplaySteps || typeof saved.trace !== 'string') return null;
  try {
    const [end, signatures, order] = JSON.parse(saved.trace);
    if (!Array.isArray(order) || !Array.isArray(signatures) || !['line','end'].includes(end) ||
        order.length !== saved.steps.length + (end === 'line' ? 1 : 0)) return null;
    let position = startReplay(scenes);
    for (let at=0; at<order.length; at++) {
      const key = order[at];
      if (position.kind !== 'line' || !Number.isSafeInteger(key) || typeof signatures[key] !== 'string') return null;
      const actual = routeStructure(scenes, position);
      const step = saved.steps[at];
      if (JSON.stringify(actual) !== signatures[key]) {
        const old = JSON.parse(signatures[key]);
        if (!Array.isArray(old) || old.length !== 6 || !Array.isArray(old[5])) return null;
        const choice = step == null ? '' : old[5][step]?.[0];
        const reason = old[1] !== actual[1] ? 'scene'
          : old[2] !== actual[2] ? 'length'
          : old[3] !== actual[3] ? 'speaker'
          : old[4] !== actual[4] ? 'jump'
          : 'options';
        return {at, reason, scene:scenes[position.cursor.scene].scene,
          choice:typeof choice === 'string' ? choice : '', path:saved.steps.slice(0,at)};
      }
      if (at === saved.steps.length) break;
      if (step !== null && !Number.isSafeInteger(step)) return null;
      const next = advanceReplay(scenes, position, step ?? undefined);
      if (next.kind !== 'line') {
        if (next.kind === 'end' && at === order.length-1 && end === 'end') return null;
        return {at, reason:'stop', scene:scenes[position.cursor.scene].scene,
          choice:step == null ? '' : position.node.opt?.[step]?.optn ?? '', path:saved.steps.slice(0,at)};
      }
      if (at === order.length-1 && end === 'end') {
        return {at:at+1, reason:'continues', scene:scenes[next.cursor.scene].scene,
          choice:'', path:[...saved.steps]};
      }
      position = next;
    }
  } catch {
    // 旧版或损坏的本机记录仍走原来的失效提示。
  }
  return null;
}

export function replayRecordedPath(scenes: ArcScene[], saved: Partial<LocalReplay>) {
  if (typeof saved.revision !== 'string' || !saved.revision || saved.format !== 'sparkarc.route.v1' ||
      !Array.isArray(saved.steps) || !saved.trace) return null;
  const run = inspectReplay(scenes, saved.steps);
  if (!run || replayTrace(scenes, run) !== saved.trace) return null;
  return { steps: [...saved.steps], index: replayIndex(saved, saved.steps.length), history: run.history };
}

export function retestReplay(scenes: ArcScene[], revision: string, saved: Partial<LocalReplay>) {
  if (!revision || saved.revision === revision) return null;
  const result = replayRecordedPath(scenes, saved);
  return result && { steps: result.steps, index: result.index };
}

export function replayIndex(saved: Partial<LocalReplay>, length: number) {
  const index = saved.index;
  return typeof index === 'number' && Number.isSafeInteger(index) && index >= 0 && index <= length ? index : length;
}
