import type { ArcDialogueNode, ArcOptionNode, ArcScene } from './arcParser';
import { storyLocation, type readCard, type PlaytestPoint } from './playtestCard';
import type { StoryScene } from '@/utils/scriptProgress';

const format = 'sparkarc.playtest-locator.v1';
export const locatorLimit = 32768;
type Card = Exclude<ReturnType<typeof readCard>, null | 'mismatch'>;

export function encodeLocator(stories: StoryScene[], card: Card, turn = -1) {
  const step = card.history?.[turn];
  if (turn !== -1 && step?.via === undefined) return '';
  const point = step?.point ?? card.point;
  return encodeLineLocator(stories, point, card.note, step?.via);
}

export function encodeLineLocator(stories: StoryScene[], point: PlaytestPoint, note = '', via?: number) {
  const location = storyLocation(stories, point);
  const scene = stories[point.sceneIndex]?.scene_name;
  if (!location || !scene) return '';
  const { node, choices } = location;
  const raw = JSON.stringify({
    format, scene, choices, via, text: node.txt ?? '', note,
    speaker: node.speaker || String(node.chr ?? ''),
    options: (node.opt ?? []).map(opt => opt.optn ?? ''),
  });
  return raw.length <= locatorLimit ? raw : '';
}

function labels(value: unknown): value is string[] {
  return Array.isArray(value) && value.every(item => typeof item === 'string');
}

export function parseLocator(raw: string) {
  if (!raw || raw.length > locatorLimit) return null;
  try {
    const data = JSON.parse(raw);
    if (data?.format !== format || typeof data.scene !== 'string' || !data.scene ||
        typeof data.text !== 'string' || typeof data.speaker !== 'string' ||
        typeof data.note !== 'string' || data.note.length > 600 ||
        !labels(data.choices) || data.choices.length > 64 || !labels(data.options)) return null;
    const via: unknown = data.via;
    if (via !== undefined && (typeof via !== 'number' || !Number.isSafeInteger(via) ||
        via < 0 || via >= data.options.length)) return null;
    return { via, scene: data.scene as string, text: data.text as string, note: data.note as string,
      speaker: data.speaker as string, choices: data.choices as string[], options: data.options as string[] };
  } catch {
    return null;
  }
}

// 发布版与在写稿的序号可能已错开。只按语义路径找候选，重复句交给作者确认。
type Locator = NonNullable<ReturnType<typeof parseLocator>>;

export function locateInDraft<T extends ArcScene>(scenes: T[], locator: Locator) {
  return findLines(scenes, locator, 'exact');
}

/** 仅在作者选择对照时放宽台词文本。不能退回快照坐标，也不能猜测改名后的选项。 */
export function compareInDraft<T extends ArcScene>(scenes:T[], locator:Locator) {
  if (!locator.speaker) return [];
  return findLines(scenes, locator, 'revised');
}

/** 跨场查找只放宽位置。重复台词全部保留，由作者根据新路线和上下文决定。 */
export function relocatedLines<T extends ArcScene>(scenes:T[], locator:Locator) {
  if (!locator.speaker || !locator.text.trim()) return [];
  return findLines(scenes,locator,'moved');
}

function findLines<T extends ArcScene>(scenes: T[], locator: Locator, mode:'exact'|'revised'|'moved') {
  const hits: { scene: T; node: ArcDialogueNode; parent: ArcOptionNode | null;
    option?: ArcOptionNode; choices:string[]; path: number[]; before?: string; after?: string }[] = [];
  for (const [index, scene] of scenes.entries()) {
    const sameScene = scene.scene === locator.scene;
    if (!sameScene && mode!=='moved') continue;
    function visit(lines: ArcDialogueNode[], parent: ArcOptionNode | null, path: number[], choices:string[]) {
      const depth=choices.length;
      const sameRoute=sameScene && depth===locator.choices.length && choices.every((label,i)=>label===locator.choices[i]);
      for (const [i, node] of lines.entries()) {
        const options = node.opt ?? [];
        if (mode==='moved' || depth < locator.choices.length) {
          options.forEach((option, j) => {
            const label=option.optn || '#' + (j + 1);
            if (mode==='moved' || label===locator.choices[depth])
              visit(option.dia, option, [...path, i + 1, j + 1], [...choices,label]);
          });
        }
        if (mode==='moved' ? sameRoute : !sameRoute) continue;
        const sameText=node.txt===locator.text;
        if ((mode==='revised' ? sameText : !sameText) || (locator.speaker && node.speaker !== locator.speaker &&
            String(node.chr) !== locator.speaker) || options.length !== locator.options.length ||
            options.some((option, j) => option.optn !== locator.options[j])) continue;
        hits.push({ scene, node, parent, choices, option: locator.via === undefined ? undefined : options[locator.via], path: [...path, i + 1],
          before: lines[i - 1]?.txt.slice(-56), after: lines[i + 1]?.txt.slice(0, 56) });
      }
    }
    visit(scene.dia, null, [index + 1], []);
  }
  return hits;
}
