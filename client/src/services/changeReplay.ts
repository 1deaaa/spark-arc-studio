import { parseArc, type ArcDialogueNode, type ArcScene } from './arcParser';
import { advanceReplay, startReplay, maxReplaySteps, type ReplayLine, type ReplayStep } from './arcReplay';
import type { ChangeItem, Comparison } from './changes';

type Entry = NonNullable<ChangeItem['impact']>['dialogues'][number];
type Target = { entry: Entry; before: string; after: string; node: ArcDialogueNode; scene: ArcScene };
type Visit = { line: ReplayLine; parent?: Visit; step?: ReplayStep };

// 比较两版解析树，按实际变更顺序核对服务端的行号和分支，不能拿相同台词搜索定位。
function targets(original: ArcScene[], revised: ArcScene[], entries: Entry[], data: Comparison) {
  const found: Target[] = [];
  const oldLines = data.original.split('\n');
  const newLines = data.candidate.split('\n');
  function walk(left: ArcDialogueNode[], right: ArcDialogueNode[], scene: ArcScene, choices: string[]): boolean {
    if (left.length !== right.length) return false;
    return right.every((node, i) => {
      const prior = left[i];
      if (node.txt !== prior.txt) {
        const entry = entries[found.length];
        if (!entry || entry.scene !== scene.scene || oldLines[entry.line - 1]?.trim() !== prior.txt ||
            newLines[entry.line - 1]?.trim() !== node.txt || choices.length !== entry.choices.length ||
            choices.some((choice, j) => choice !== entry.choices[j])) return false;
        found.push({ entry, before: prior.txt, after: node.txt, node, scene });
      }
      const a = prior.opt ?? [];
      const b = node.opt ?? [];
      return prior.next === node.next && prior.chr === node.chr && a.length === b.length &&
        b.every((option, j) => option.optn === a[j].optn &&
          walk(a[j].dia, option.dia, scene, [...choices, option.optn]));
    });
  }
  if (original.length !== revised.length || !revised.every((scene, i) => scene.scene === original[i].scene &&
      walk(original[i].dia, scene.dia, scene, [])) || found.length !== entries.length) return null;
  return found;
}

function pathTo(visit: Visit) {
  const steps: ReplayStep[] = [];
  while (visit.parent) {
    steps.push(visit.step ?? null);
    visit = visit.parent;
  }
  return steps.reverse();
}

// 单稿回放只依赖当前节点。每个节点首次入队即为最短路径，父指针让汇合与自环不重复展开。
export function planChangeReplay(data: Comparison, entries: Entry[]) {
  const scenes = parseArc(data.candidate);
  const changes = targets(parseArc(data.original), scenes, entries, data);
  if (!changes?.length) return null;
  const start = startReplay(scenes);
  if (start.kind !== 'line') return null;
  const queue: Visit[] = [{ line: start }];
  const visits = new Map<ArcDialogueNode, Visit>([[start.node, queue[0]]]);
  const remaining = new Set(changes.map(change => change.node));
  remaining.delete(start.node);
  let limited = false;
  let broken = false;
  let budget = maxReplaySteps;
  for (let i = 0; i < queue.length && remaining.size && !limited; i++) {
    const parent = queue[i];
    const count = parent.line.node.opt?.length ?? 0;
    for (let j = 0; j < (count || 1); j++) {
      if (budget-- <= 0) {
        limited = true;
        break;
      }
      const step = count ? j : null;
      const line = advanceReplay(scenes, parent.line, step ?? undefined);
      if (line.kind === 'invalid') broken = true;
      if (line.kind !== 'line' || visits.has(line.node)) continue;
      const visit = { line, parent, step };
      visits.set(line.node, visit);
      queue.push(visit);
      remaining.delete(line.node);
    }
  }
  return {
    scenes, limited, broken,
    changes: changes.map(({ entry, before, after, node, scene }) => {
      const visit = visits.get(node);
      const { conditions, effects, trigger_event, once_key } = scene;
      return {
        entry, before, after, cursor: visit?.line.cursor, steps: visit ? () => pathTo(visit) : null,
        cues: Object.entries(node.show ?? node.presentation ?? {}),
        actions: Object.entries(node.act ?? {}),
        rules: Object.entries({ conditions, effects, trigger_event, once_key }).filter(([, value]) => value != null),
        next: node.next, options: node.opt?.map(option => option.optn) ?? [],
      };
    }),
  };
}
