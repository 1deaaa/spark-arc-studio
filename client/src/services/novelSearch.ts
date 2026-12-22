import { fetchWithAuth } from './apiClient';

export type NovelHit = {
  path: string;
  offset: number;
  display_path: string;
  revision: string;
  line: number;
  column: number;
  before: string;
  matched: string;
  after: string;
};

export type NovelPage = { items: NovelHit[]; skipped: string[]; scanned: number; next_cursor: string | null };

export async function searchNovel(project: string, query: string, cursor: string, signal: AbortSignal): Promise<NovelPage> {
  const res = await fetchWithAuth('/api/story-search/' + encodeURIComponent(project), {
    method: 'POST', signal, headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, scope: 'novel', cursor }),
  });
  if (!res.ok) throw new Error(String(res.status));
  return res.json();
}

// 服务端按码点计列，DOM Range 按 UTF-16 计数。编辑器会把换行渲染为 br 或分段元素。
export function locateNovelHit(editor: HTMLElement, body: string, hit: NovelHit): Range | null {
  const lines = body.split('\n');
  const line = lines[hit.line - 1];
  if (!line || hit.column < 1) return null;
  const prefix = Array.from(line).slice(0, hit.column - 1).join('');
  const lineStart = lines.slice(0, hit.line - 1).join('\n').length + (hit.line > 1 ? 1 : 0);
  if (!body.startsWith(hit.matched, lineStart + prefix.length)) return null;
  const normalize = (value: string) => value.replace(/\n/g, '').replace(/\u00a0/g, ' ');
  if (normalize(editor.textContent ?? '') !== normalize(body)) return null;
  const start = lines.slice(0, hit.line - 1).join('').length + prefix.length;
  const end = start + normalize(hit.matched).length;
  const walker = document.createTreeWalker(editor, NodeFilter.SHOW_TEXT);
  const range = document.createRange();
  let offset = 0;
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const text = node.textContent ?? '';
    for (let i = 0; i < text.length; i++) {
      if (text[i] === '\n') continue;
      if (offset === start) range.setStart(node, i);
      if (++offset === end) {
        range.setEnd(node, i + 1);
        return normalize(range.toString()) === normalize(hit.matched) ? range : null;
      }
    }
  }
  return null;
}

export function focusNovelRange(editor: HTMLElement, frame: HTMLElement, range: Range, scrollTop?: number) {
  editor.focus({ preventScroll: true });
  const selection = window.getSelection();
  selection?.removeAllRanges();
  selection?.addRange(range);
  frame.scrollTop = scrollTop ?? (frame.scrollTop + range.getBoundingClientRect().top -
    frame.getBoundingClientRect().top - frame.clientHeight / 3);
}

export type NoteKind = 'character' | 'clue' | 'comment';
export type NovelNote = {
  id: string;
  version: number;
  hit: NovelHit;
  text: string;
  kind: NoteKind;
  resolved: boolean;
};

function notesUrl(project: string) {
  return '/api/manuscript/' + encodeURIComponent(project) + '/notes';
}

export async function readNotes(project: string, signal: AbortSignal): Promise<NovelNote[]> {
  const res = await fetchWithAuth(notesUrl(project), { signal });
  if (!res.ok) throw new Error(String(res.status));
  return (await res.json()).items;
}

export async function writeNote(project: string, note: NovelNote, bind: boolean, signal: AbortSignal): Promise<NovelNote> {
  const { id, version, text, resolved, kind, hit: { path, offset, revision, matched } } = note;
  const res = await fetchWithAuth(notesUrl(project) + '/' + id, {
    method: 'PUT', signal, headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ version, text, resolved, kind, anchor: bind ? { path, offset, revision, matched } : null }),
  });
  if (!res.ok) throw new Error(String(res.status));
  return res.json();
}
