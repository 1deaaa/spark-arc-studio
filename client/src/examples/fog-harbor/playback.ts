import source from './story.arc?raw';
import { characters, backgrounds } from './manifest.json';
import { parseArc } from '@/services/arcParser';
import { followReplay, type ReplayLine } from '@/services/arcReplay';

export const scenes = parseArc(source, characters);
const images = import.meta.glob<string>('./*.svg', { eager: true, query: '?url', import: 'default' });
export const background = images['./' + backgrounds.fog];

type Visit = (position: ReplayLine, choice?: string) => void;

export function follow(steps: (number | null)[], onVisit?: Visit) {
  return followReplay(scenes, steps, onVisit);
}
