import { getEffectiveToolError } from './toolDetails';
import { getReasoningSegmentText, type MessageSegment } from './render';

export interface ProcessStep {
  index: number;
  segment: MessageSegment;
  thought: string;
  status: string;
}

interface FlowLine {
  index: number;
  segment: MessageSegment;
  author: string;
  steps: ProcessStep[];
}

/** 只合并相邻的过程记录。正文、交付和上下文通知保留原始位置和分段索引。 */
export function buildReadingFlow(segments: MessageSegment[], live: boolean) {
  const lines: FlowLine[] = [];
  let previousAuthor = '';
  let bylineIndex = -1;
  for (const [index, segment] of segments.entries()) {
    const thought = segment.type === 'reasoning' ? getReasoningSegmentText(segment) : '';
    if (segment.type === 'reasoning' && !thought.trim()) continue;
    if (segment.type === 'text' && !segment.text?.trim()) continue;
    const process = !!thought || segment.type === 'tool_trace';
    const previous = lines.at(-1);
    const source = segment.source_agent || '';
    const line = process && previous?.steps.length ? previous : null;
    const stepAuthor = source && source !== previousAuthor ? source : '';
    const row: FlowLine = line ?? { index, segment, author: stepAuthor, steps: [] };
    if (!line) lines.push(row);
    if (process) {
      let status = segment.status || 'finished';
      if (
        segment.type === 'tool_trace' &&
        status !== 'cancelled' &&
        getEffectiveToolError(segment.tool_name ?? segment.toolName, segment) !== undefined
      )
        status = 'failed';
      // 没有终态的历史调用不能继续转圈，也不能凭后续其他工具完成推断其成功。
      if (!live && isRunning(status)) status = 'unconfirmed';
      row.steps.push({ index, segment, thought, status });
    }
    if (!line && stepAuthor) {
      previousAuthor = stepAuthor;
      bylineIndex = index;
    }
  }
  const tail = lines.at(-1);
  const active = live && tail ? (tail.steps.at(-1)?.index ?? tail.index) : -1;
  // 连续段落共用一个署名，正文接上思考后仍应点亮同一个头像。
  const activeAuthor = segments[active]?.source_agent || previousAuthor;
  const activeAuthorIndex = active >= 0 && activeAuthor === previousAuthor ? bylineIndex : -1;
  return { lines, active, activeAuthorIndex };
}

export function isRunning(status: string) {
  return status === 'running' || status === 'started';
}
