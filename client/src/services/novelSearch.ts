import { fetchWithAuth } from './apiClient';

export type NovelHit = {
  sentence_key?: string;
  previous_chapter?: string;
  comparison?: 'relocated'|'added'|'shifted'|'repeated'|'same';
  unit_id?: string | null;
  body_digest?: string | null;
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

export type PassageReference = { unit_id: string; body_digest: string; offset: number; length: number };

export function passageReference(hit: NovelHit): PassageReference | null {
  if (!hit.unit_id || !hit.body_digest) return null;
  return { unit_id: hit.unit_id, body_digest: hit.body_digest, offset: hit.offset, length: Array.from(hit.matched).length };
}

export async function resolveNovelHit(project: string, hit: NovelHit): Promise<NovelHit | null> {
  const reference = passageReference(hit);
  // 旧记录只能使用保存时的路径和版本，不能按同名或相似句子推断身份。
  if (!reference) return hit;
  const response = await fetchWithAuth('/api/manuscript/' + encodeURIComponent(project) + '/passage', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(reference),
  });
  if (!response.ok) throw new Error(String(response.status));
  const location = await response.json();
  if (location.status !== 'verified' || location.unit_id !== hit.unit_id) return null;
  const { path, display_path, revision, line, column } = location;
  return { ...hit, path, display_path, revision, line, column };
}

export type NovelPage = { items: NovelHit[]; skipped: string[]; scanned: number; next_cursor: string | null };

export async function searchNovel(project: string, query: string, cursor: string, signal: AbortSignal,
                                  before?: string): Promise<NovelPage> {
  return searchManuscripts(project, query, cursor, signal, { scope: 'novel', before });
}

export type ArcLocation = {
  kind: 'intro' | 'dialogue' | 'option';
  scene_index: number; scene: string; choices: string[];
  ordinal: number | null; speaker: string | null;
  start: number; length: number;
};
export type ManuscriptHit = NovelHit & { format: 'novel' | 'arc'; arc?: ArcLocation | null };
export type ManuscriptPage = Omit<NovelPage, 'items'> & { items: ManuscriptHit[] };

export async function searchManuscripts(project: string, query: string, cursor: string, signal: AbortSignal,
  options: { scope: 'novel'; before?: string } | { scope: 'all' | 'arc' }): Promise<ManuscriptPage> {
  const res = await fetchWithAuth('/api/story-search/' + encodeURIComponent(project), {
    method: 'POST', signal, headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, cursor, windows: 3, ...options }),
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
  const normalize = flatText;
  if (normalize(editor.textContent ?? '') !== normalize(body)) return null;
  const start = lines.slice(0, hit.line - 1).join('').length + prefix.length;
  const end = start + normalize(hit.matched).length;
  const range = textRange(editor, start, end);
  return range && normalize(range.toString()) === normalize(hit.matched) ? range : null;
}

function flatText(value: string) {
  return value.replace(/\n/g, '').replace(/\u00a0/g, ' ');
}

export type NovelSelection = { start: number; end: number; affinity: 'before' | 'after' };

export function novelSelection(editor: HTMLElement, body: string): NovelSelection | null {
  const selection = window.getSelection();
  if (!selection?.rangeCount) return null;
  return novelRangeOffsets(editor, body, selection.getRangeAt(0));
}

export function novelRangeOffsets(editor: HTMLElement, body: string, range: Range): NovelSelection | null {
  if (!editor.contains(range.commonAncestorContainer) || flatText(editor.textContent ?? '') !== flatText(body)) return null;
  const prefix = document.createRange();
  prefix.selectNodeContents(editor);
  prefix.setEnd(range.startContainer, range.startOffset);
  const start = flatText(prefix.toString()).length;
  return { start, end: start + flatText(range.toString()).length,
    affinity: range.startOffset === 0 ? 'before' : 'after' };
}

/** 编辑器选区按不含换行的 UTF-16 单位计数，稿件引用按含换行的 Unicode 码点计数。 */
export function novelBodyOffset(body: string, left: number, matched = '') {
  let count = 0;
  let offset = 0;
  let index = 0;
  for (const char of body) {
    if (count === left && char !== '\n') break;
    if (char !== '\n') count += char.length;
    index += char.length;
    offset++;
  }
  return count === left && body.startsWith(matched, index) ? offset : -1;
}

export function restoreNovelSelection(editor: HTMLElement, body: string, selection: NovelSelection) {
  if (flatText(editor.textContent ?? '') !== flatText(body)) return null;
  return textRange(editor, selection.start, selection.end, selection.affinity);
}

function textRange(editor: HTMLElement, start: number, end: number, affinity = 'before'): Range | null {
  const walker = document.createTreeWalker(editor, NodeFilter.SHOW_TEXT);
  const range = document.createRange();
  let offset = 0;
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const text = node.textContent ?? '';
    for (let i = 0; i < text.length; i++) {
      if (text[i] === '\n') continue;
      if (offset === start) {
        range.setStart(node, i);
        if (start === end) {
          range.collapse(true);
          return range;
        }
      }
      if (++offset === end) {
        if (start === end) {
          if (affinity === 'before') continue;
          range.setStart(node, i + 1);
          range.collapse(true);
        } else range.setEnd(node, i + 1);
        return range;
      }
    }
  }
  if (offset === end && start === end) {
    range.selectNodeContents(editor);
    range.collapse(false);
    return range;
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
export const storyAspects = ['event', 'alias', 'pov', 'place', 'object', 'promise', 'payoff', 'goal', 'mistake', 'lie', 'reveal'] as const;
export type StoryClock = { day: number; clock: string };
export type StoryJourney = {
  place: string;
  at: StoryClock | null;
  until: StoryClock | null;
  from_note: string | null;
  minutes: number;
  reported: boolean;
};
export type StoryMoment = {
  payoff_for?: {id:string; version:number} | null;
  journey?: StoryJourney | null;
  order: number | null;
  strand: string;
  subject: string;
  aspect: typeof storyAspects[number];
};
export type NovelNote = {
  id: string;
  version: number;
  hit: NovelHit;
  text: string;
  kind: NoteKind;
  moment?: StoryMoment | null;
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
    body: JSON.stringify({ version, text, resolved, kind, moment: note.moment, anchor: bind ? { path, offset, revision, matched } : null }),
  });
  if (!res.ok) throw new Error(String(res.status));
  return res.json();
}

export type NoteLocation = {id:string; status:'verified'|'intact'|'review'; current:NovelHit|null};
export async function locateNotes(project:string, notes:NovelNote[], signal:AbortSignal):Promise<NoteLocation[]> {
  const response = await fetchWithAuth(notesUrl(project)+'/locate',{
    method:'POST',signal,headers:{'Content-Type':'application/json'},
    body:JSON.stringify({notes:notes.map(({id,version})=>({id,version}))}),
  });
  if (!response.ok) throw new Error(String(response.status));
  return response.json();
}
