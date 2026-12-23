import { parseArc, serializeToArc, type ArcDialogueNode } from './arcParser';
import { updateCues } from './dialogueCues';
import type { PassageReference } from './novelSearch';

export const shotTracks = { bg: 'background', sprite: 'character_sprite', illustration: 'scene_illustration' } as const;
export type ShotKey = keyof typeof shotTracks;
export type ExcerptShot = { line: number | null; caption: string } & Partial<Record<ShotKey, string | null>>;

export function describeShot(item: ExcerptShot, resolve: ReturnType<typeof import('@/utils/playerPresentation').indexPresentationAssets>) {
  return (Object.keys(shotTracks) as ShotKey[]).flatMap(key => {
    const id = item[key];
    return id ? [resolve(id, shotTracks[key])?.title || id] : [];
  }).join(' · ');
}

export function excerptRows(text: string) {
  return text.split(/\r?\n/).flatMap((line, id) => line.trim() ? [{ id, text: line }] : []);
}

export interface ExcerptBranch {
  label: string;
  outcome: string;
}

// 首页用双引擎样例已有的灯光绑定演示分支动作。动作不进入作者的选段草稿协议。
export type StageBranch = ExcerptBranch & { lightMain?: boolean };

// 选段与结局均按段落落成台词。预览与下载共用同一次 ARC 往返结果。
export function compileExcerpt(title: string, speaker: string, text: string, branches: StageBranch[],
  passage?: PassageReference, shots: ExcerptShot[] = []) {
  const name = speaker.trim() || '旁白';
  const labels = branches.map(b => b.label.trim());
  if (!text.trim() || labels.includes('') || branches.some(b => !b.outcome.trim())) return null;
  if (new Set(labels).size !== labels.length || labels.some(label => /["<>\r\n]/.test(label))) return null;
  if (/[\[\]\r\n]/.test(name)) return null;

  let id = 0;
  const lines = (value: string, who: string, cues?: Map<number, ExcerptShot>): ArcDialogueNode[] =>
    excerptRows(value).map(row => {
      const node = { id: id++, txt: row.text.trim(), chr: who, speaker: who };
      const shot = cues?.get(row.id);
      if (!shot) return node;
      const { bg, sprite, illustration } = shot;
      return { ...node, ...updateCues(node, { bg, sprite, illustration }) };
    });
  const bound = new Map(shots.flatMap(shot => shot.line == null ? [] : [[shot.line, shot] as const]));
  const dia = lines(text, name, bound);
  if (branches.length) {
    dia[dia.length - 1].opt = branches.map((branch, index) => {
      const outcome = lines(branch.outcome, '旁白');
      if (branch.lightMain) outcome[0].act = { light: 'main' };
      return { __oid: `excerpt-${index}`, optn: labels[index], dia: outcome };
    });
  }
  const arc = serializeToArc([{ scene: title, guide: '', intro: '', thought: '', dia, passage }]);
  const scenes = parseArc(arc);
  // 拒绝被解释成指令、场景或分支标签的正文，避免下载与原文不一致。
  const matches = (expected: ArcDialogueNode[], actual: ArcDialogueNode[]): boolean =>
    expected.length === actual.length && expected.every((line, index) => {
      const node = actual[index];
      const options = node.opt ?? [];
      return JSON.stringify(node.act) === JSON.stringify(line.act) &&
        JSON.stringify(node.presentation) === JSON.stringify(line.presentation) &&
        node.txt === line.txt && node.speaker === line.speaker &&
        options.length === (line.opt?.length ?? 0) &&
        options.every((option, i) => {
          const source = line.opt?.[i];
          return source?.optn === option.optn && matches(source.dia, option.dia);
        });
    });
  return scenes.length === 1 && matches(dia, scenes[0].dia) ? { arc, scenes } : null;
}
