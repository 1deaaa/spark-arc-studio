import source from './story.arc?raw';
import prose from './novel.md?raw';
import { characters } from './manifest.json';
import { exercise } from './workshop';
import { scenes } from './playback';
import { parseArc } from '@/services/arcParser';

// 仅供内置双版本教学样书使用。两份原作都必须恰好包含一个作者指定的插槽。
const novelParts = prose.split(exercise.original);
const scriptParts = source.split(exercise.original);
export function renderEditions(draft: string) {
  const line = draft.trim();
  if (novelParts.length !== 2 || scriptParts.length !== 2 || !line || line.length > 300 ||
    /[\r\n\u0085\u2028\u2029\uD800-\uDFFF<]/u.test(line) || Array.from(line).some(c => c.charCodeAt(0) < 32) ||
    /^(?:@|#|\[|__CHOICE_)/u.test(line)) return null;
  const script = scriptParts.join(line);
  const expected = scenes.map(scene => scene.scene !== exercise.scene ? scene : {
    ...scene,
    dia: scene.dia.map(node => node.speaker === exercise.speaker && node.txt === exercise.original
      ? { ...node, txt: line } : node),
  });
  // 对照整棵解析树，确保除目标对白外没有改动分支、跳转或游戏动作。
  if (JSON.stringify(parseArc(script, characters)) !== JSON.stringify(expected)) return null;
  return { script, novel: novelParts.join(line), before: novelParts[0], after: novelParts[1], line };
}
