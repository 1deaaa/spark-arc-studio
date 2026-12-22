import source from './story.arc?raw';
import { characters, backgrounds } from './manifest.json';
import { parseArc } from '@/services/arcParser';
import { startReplay, advanceReplay, type ReplayPosition } from '@/services/arcReplay';

export const scenes = parseArc(source, characters);
const images = import.meta.glob<string>('./*.svg', { eager: true, query: '?url', import: 'default' });
export const background = images['./' + backgrounds.fog];

type Visit = (position: Extract<ReplayPosition, { kind: 'line' }>, choice?: string) => void;

export function follow(steps: (number | null)[], onVisit?: Visit) {
  let position = startReplay(scenes);
  const choices: string[] = [];
  for (const step of steps) {
    if (position.kind !== 'line') return null;
    const choice = step === null ? undefined : position.node.opt?.[step];
    onVisit?.(position, choice?.optn);
    if (choice) choices.push(choice.optn);
    position = advanceReplay(scenes, position, step ?? undefined);
    if (position.kind === 'invalid') return null;
  }
  if (position.kind === 'line') onVisit?.(position);
  return { position, choices };
}
