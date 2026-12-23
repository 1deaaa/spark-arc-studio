import { parseArc, serializeToArc, type ArcDialogueNode } from './arcParser';
import type { PassageReference } from './novelSearch';

export interface ExcerptBranch {
  label: string;
  outcome: string;
}

// 选段与结局均按段落落成台词。预览与下载共用同一次 ARC 往返结果。
export function compileExcerpt(title: string, speaker: string, text: string, branches: ExcerptBranch[],
  passage?: PassageReference) {
  const name = speaker.trim() || '旁白';
  const labels = branches.map(b => b.label.trim());
  if (!text.trim() || labels.includes('') || branches.some(b => !b.outcome.trim())) return null;
  if (new Set(labels).size !== labels.length || labels.some(label => /["<>\r\n]/.test(label))) return null;
  if (/[\[\]\r\n]/.test(name)) return null;

  let id = 0;
  const lines = (value: string, who: string): ArcDialogueNode[] =>
    value.split(/\r?\n/).map(s => s.trim()).filter(Boolean)
      .map(txt => ({ id: id++, txt, chr: who, speaker: who }));
  const dia = lines(text, name);
  if (branches.length) {
    dia[dia.length - 1].opt = branches.map((branch, index) => ({
      __oid: `excerpt-${index}`, optn: labels[index], dia: lines(branch.outcome, '旁白'),
    }));
  }
  const arc = serializeToArc([{ scene: title, guide: '', intro: '', thought: '', dia, passage }]);
  const scenes = parseArc(arc);
  // 拒绝被解释成指令、场景或分支标签的正文，避免下载与原文不一致。
  const matches = (expected: ArcDialogueNode[], actual: ArcDialogueNode[]): boolean =>
    expected.length === actual.length && expected.every((line, index) => {
      const node = actual[index];
      const options = node.opt ?? [];
      return node.txt === line.txt && node.speaker === line.speaker &&
        options.length === (line.opt?.length ?? 0) &&
        options.every((option, i) => {
          const source = line.opt?.[i];
          return source?.optn === option.optn && matches(source.dia, option.dia);
        });
    });
  return scenes.length === 1 && matches(dia, scenes[0].dia) ? { arc, scenes } : null;
}
