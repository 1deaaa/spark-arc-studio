import source from './story.arc?raw';
import manifest from './manifest.json';
import { parseArc } from '@/services/arcParser';
import { startReplay, advanceReplay, type ReplayPosition } from '@/services/arcReplay';

export const scenes = parseArc(source, manifest.characters);
export const { exercise, revision } = manifest;
export const storageKey = 'sparkarc.demo.' + manifest.id;

export function isExercise(pos: ReplayPosition) {
  return pos.kind === 'line' && scenes[pos.cursor.scene].scene === exercise.scene &&
    pos.node.speaker === exercise.speaker && pos.node.txt === exercise.original;
}

export function follow(steps: (number | null)[]) {
  let position = startReplay(scenes);
  const choices: string[] = [];
  for (const step of steps) {
    if (position.kind !== 'line') return null;
    const choice = step === null ? undefined : position.node.opt?.[step];
    if (choice) choices.push(choice.optn);
    position = advanceReplay(scenes, position, step ?? undefined);
    if (position.kind === 'invalid') return null;
  }
  return { position, choices };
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

export function examine(choices: string[], line: string, reasons: Record<string, string> = manifest.evidence) {
  const facts: Record<string, { nanxing?: boolean }> = manifest.facts;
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

export function traceRoute(choices: string[]) {
  const steps: (number | null)[] = [];
  let current = startReplay(scenes);
  let index = 0;
  while (current.kind === 'line' && !isExercise(current) && steps.length < 256) {
    const choice = current.node.opt?.findIndex(option => option.optn === choices[index]);
    if (choice !== undefined) index++;
    steps.push(choice ?? null);
    current = advanceReplay(scenes, current, choice);
  }
  return isExercise(current) ? steps : null;
}
