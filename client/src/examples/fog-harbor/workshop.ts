import { follow, scenes } from './playback';
import manifest from './manifest.json';
import { startReplay, advanceReplay, type ReplayPosition } from '@/services/arcReplay';

export const { exercise, revision } = manifest;
export const storageKey = 'sparkarc.demo.' + manifest.id;

export function isExercise(pos: ReplayPosition) {
  return pos.kind === 'line' && scenes[pos.cursor.scene].scene === exercise.scene &&
    pos.node.speaker === exercise.speaker && pos.node.txt === exercise.original;
}

export function readCopy(raw: string | null) {
  const empty = { steps: [] as (number | null)[], line: exercise.original, stale: Boolean(raw) };
  if (!raw) return empty;
  try {
    const saved = JSON.parse(raw);
    if (saved.revision !== revision || typeof saved.line !== 'string' || !saved.line.trim() ||
        saved.line.length > 300 || !Array.isArray(saved.steps) || saved.steps.length > 4096 ||
        saved.steps.some((s: unknown) => s !== null && !Number.isSafeInteger(s)) || !follow(saved.steps)) return empty;
    return { steps: saved.steps as (number | null)[], line: saved.line as string, stale: false };
  } catch {
    return empty;
  }
}

type Facts = Partial<Record<'nanxing' | 'player' | 'key', boolean>>;
const facts: Record<string, Facts> = manifest.facts;

export function inspectTrace(steps: (number | null)[], line: string) {
  const visits = new Map<string, number>();
  let state: Facts = {};
  const history: {
    scene: string; visit: number; text: string; choice?: string; target?: string;
    before: Facts; after: Facts; actions: string[]; background?: string;
  }[] = [];
  const run = follow(steps, (position, choice) => {
    const { cursor, node } = position;
    const identity = JSON.stringify(cursor);
    const visit = (visits.get(identity) ?? 0) + 1;
    visits.set(identity, visit);
    const before = state;
    if (choice && facts[choice]) state = { ...state, ...facts[choice] };
    const background = (node.presentation ?? node.show)?.bg;
    history.push({
      scene: scenes[cursor.scene].scene, visit, text: isExercise(position) ? line : node.txt,
      choice, target: node.next, before, after: state,
      actions: Object.entries(node.act ?? {}).map(([name, args]) => `${name}(${args})`),
      background: background ? String(background) : undefined,
    });
  });
  return run ? history : [];
}

export function examine(choices: string[], line: string, reasons: Record<string, string> = manifest.evidence) {
  let known: boolean | undefined;
  let evidence = '';
  for (const choice of choices) {
    if (typeof facts[choice]?.nanxing === 'boolean') {
      known = facts[choice].nanxing;
      evidence = choice;
    }
  }
  // 仅对作者标注的句子下结论。自由编辑的台词留给作者确认。
  const basis = reasons[evidence]?.trim() ?? '';
  const result = line === exercise.original ? 'valid' :
    line !== exercise.replacement || known === undefined || (!known && !basis) ? 'unknown' : known ? 'valid' : 'conflict';
  return { result, evidence, basis };
}

export function traceRoute(choices: string[], visit = 1) {
  const steps: (number | null)[] = [];
  let current = startReplay(scenes);
  let index = 0;
  let seen = 0;
  while (current.kind === 'line' && steps.length < 4096) {
    if (isExercise(current) && ++seen === visit) return steps;
    let choice: number | undefined;
    if (current.node.opt?.length) {
      const label = choices[index++];
      const matches = current.node.opt.flatMap((option, i) => option.optn === label ? [i] : []);
      if (matches.length !== 1) return null;
      choice = matches[0];
    }
    steps.push(choice ?? null);
    current = advanceReplay(scenes, current, choice);
  }
  return null;
}
