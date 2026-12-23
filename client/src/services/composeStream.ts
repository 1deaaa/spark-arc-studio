import { fetchWithAuth } from './apiClient';
import type { ArcDialogueNode } from './arcParser';
import { consumeSSEReader, parseSSEEventPayload, toAbortError } from '@/utils/streamingRuntime';

export type ComposeBinding = { projectName: string; requestId: string; expectedRevision: string };

export type ComposeStreamPayload = Record<string, unknown> & {
  receipt?: { requestId: string; base: string; status: string; revision: string; archiveFailed?: boolean };
  recovered?: boolean;
  memory?: string;
  text?: string;
  thought?: string;
  error?: string;
  message?: string;
  dialogues?: ArcDialogueNode[];
  onProgress?: { message?: string };
  onStart?: { message?: string };
  onDone?: { message?: string };
  onCancelled?: { message?: string };
  onError?: { message?: string };
  onStats?: Record<string, unknown>;
};

function confirmed(data: ComposeStreamPayload, binding: ComposeBinding) {
  const row = data.receipt;
  return row?.status === 'saved' && row.requestId === binding.requestId &&
    row.base === binding.expectedRevision && /^[a-f0-9]{64}$/.test(row.revision);
}

async function recover(binding: ComposeBinding) {
  const query = new URLSearchParams({ projectName: binding.projectName });
  const response = await fetchWithAuth('/api/scriptwriter/compose/receipt/' + binding.requestId + '?' + query);
  if (!response.ok) return null;
  const data: ComposeStreamPayload = await response.json();
  return confirmed(data, binding) ? { receipt: data.receipt, recovered: true } : null;
}

// 断流后仅查询已有回执。禁止从预览文本、读取结束或加载遮罩状态推断落盘。
export async function readComposeStream(
  reader: ReadableStreamDefaultReader<Uint8Array>, signal: AbortSignal | undefined,
  binding: ComposeBinding | undefined, onUpdate: (event: string, data: ComposeStreamPayload) => void,
  messages: { interrupted: string; failed: string; conflict: string },
): Promise<ComposeStreamPayload> {
  let done: ComposeStreamPayload | undefined;
  let failure: Error | undefined;
  try {
    await consumeSSEReader(reader, {
      signal,
      onEvent: evt => {
        if (done || failure) return;
        const data = parseSSEEventPayload(evt.data || '') as ComposeStreamPayload;
        if (evt.event === 'error') {
          failure = new Error(data.code === 'revision_conflict' ? messages.conflict :
            data.error || data.message || data.onError?.message || messages.failed);
          throw failure;
        }
        if (evt.event === 'cancelled') throw toAbortError();
        if (evt.event === 'done') {
          if (binding && !confirmed(data, binding)) throw new Error(messages.interrupted);
          done = data;
        } else if (evt.event === 'progress' || evt.event === 'chunk') {
          onUpdate(evt.event, data);
        }
      },
    });
    if (!done) throw new Error(messages.interrupted);
    return done;
  } catch (error) {
    if (done) return done;
    if (failure) throw failure;
    if (binding) {
      const saved = await recover(binding).catch(() => null);
      if (saved) return saved;
    }
    throw error;
  }
}
