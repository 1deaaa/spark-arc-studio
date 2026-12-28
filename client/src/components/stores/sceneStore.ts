import { editableNovel } from '@/services/storyComparison';
import { rememberChapter } from '@/utils/novelResume';
import type { ArcIssue } from '@/services/aiContracts';
import { getUserId } from '@/services/apiClient';
import { defineStore } from 'pinia';
import { reactive } from 'vue';
import { i18n } from '@/i18n';
import { absorbStoryMemory, fetchStoryFile, fetchStoryRevision, mergeStoryDialogue, type DialogueDecisions, saveStory, getProjectWorkspaceMode } from '@/services/api';
import { useProjectStore } from './projectStore';
import bus from '@/eventBus';
import { parseArc, serializeToArc, type ActValue, type ArcDialogueNode, type ArcOptionNode, type ArcScene } from '@/services/arcParser';
import { buildCreativeCacheKey, isCreativeCacheEqual, loadCreativeCache, saveCreativeCache, storyPersistKey } from '@/utils/creativeLocalCache';
import { createAutoSaveScheduler, type AutoSaveScheduler } from '@/utils/autoSaveScheduler';
import { parseNovelDocument, serializeNovelDocument } from '@/utils/novelDocument';

export type SceneSelectionType = '' | 'scene' | 'dialogue' | 'option' | 'novel';

export type SceneWithClientId = ArcScene & {
  __sid: string;
};

type SceneSelectedNode = {
  id?: number;
  chr?: number | string;
  speaker?: string;
  txt?: string;
  next?: string;
  thought?: string;
  act?: Record<string, ActValue>;
  opt?: ArcOptionNode[];
  optn?: string;
  dia?: ArcDialogueNode[];
  __oid?: string;
  [key: string]: unknown;
};

type SceneParentNode = {
  dia?: ArcDialogueNode[];
  opt?: ArcOptionNode[];
  [key: string]: unknown;
};

type SavedText = { editor_content?: string; edit_issues?: ArcIssue[]; edit_issue?: ArcIssue | null; content: string; revision: string };
type StoryConflict = { preview?: boolean; key: string; filePath: string; base: string; draft: string; current: SavedText | null };

type SaveProgress = {
  newer?: boolean;
  key: string;
  phase: 'local' | 'unsaved' | 'saving' | 'saved' | 'failed' | 'unconfirmed';
  cached: boolean;
  memory?: 'pending' | 'queued';
};

type SceneStoreState = {
  saveProgress: SaveProgress | null;
  arcWarnings: { key: string; items: ArcIssue[] } | null;
  conflict: StoryConflict | null;
  scriptData: SceneWithClientId[] | string;
  currentFilePath: string | null;
  currentScene: SceneWithClientId | null;
  currentNode: SceneSelectedNode | null;
  nodeParent: SceneParentNode | null;
  selectionType: SceneSelectionType;
  fileFormat: 'arc' | 'novel';
  workspaceMode: 'script' | 'novel';
  novelConception: string;
  lastScriptwriterThought: string;
  canUndo: boolean;
  canRedo: boolean;
};

type StoryCacheSnapshot = {
  unitId?: string | null;
  currentFilePath: string;
  fileFormat: 'arc' | 'novel';
  scriptData: SceneWithClientId[] | string;
  novelConception?: string;
};

type PendingDraft = { base: SavedText; content: string };

function draftKey(key: string) {
  return buildCreativeCacheKey('pending-story', encodeURIComponent(key));
}

type StorySavePayload = {
  progress: SaveProgress;
  onConflict: (current: SavedText | null) => void;
  onWarnings: (issues: ArcIssue[]) => void;
  projectName: string;
  filePath: string;
  content: string;
};

type StoryHistoryState = {
  past: string[];
  future: string[];
  observed: string;
  groupOpen: boolean;
  groupTimer: ReturnType<typeof setTimeout> | null;
};

const STORY_HISTORY_LIMIT = 100;
const STORY_HISTORY_GROUP_TIME = 800;
const storyBases = new Map<string, SavedText>();
// 只记录当前版本是否由编辑器提交过记忆任务，不推断后台处理已完成。
function memoryKey(key: string) {
  return buildCreativeCacheKey('story-memory-request', encodeURIComponent(key));
}

function savedProgress(key: string, revision?: string): SaveProgress {
  const memory = loadCreativeCache<{ revision: string; state: 'pending' | 'queued' }>(memoryKey(key));
  return {
    key, phase: revision ? 'saved' : 'unconfirmed', cached: false,
    memory: revision && memory?.revision === revision ? memory.state : undefined,
  };
}
const lastPersistedStoryPayload = new Map<string, string>();
const storySaveSchedulers = new Map<string, AutoSaveScheduler<StorySavePayload>>();
const storyHistories = new Map<string, StoryHistoryState>();
let storyLoadRequestSeq = 0;

function getErrorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  return String(error || '未知错误');
}

function assignSceneClientIds(scenes: ArcScene[] = []): SceneWithClientId[] {
  return (scenes || []).map((scene, index) => ({
    ...scene,
    __sid: typeof scene?.__sid === 'string' && scene.__sid
      ? scene.__sid
      : `scene-${index}-${(scene?.scene || '').toString()}`
  }));
}

function buildStoryCacheKey(projectName: string | null | undefined, filePath: string): string {
  return buildCreativeCacheKey('story-file', projectName, filePath);
}

function normalizeStoryResponse(filePath: string, data: unknown): StoryCacheSnapshot {
  const isNovel = filePath.endsWith('.md');
  if (isNovel) {
    const rawContent = typeof data === 'string'
      ? data
      : data && typeof data === 'object' && 'content' in (data as Record<string, unknown>) && typeof (data as Record<string, unknown>).content === 'string'
        ? String((data as Record<string, unknown>).content || '')
        : '';
    const document = parseNovelDocument(rawContent);
    return {
      currentFilePath: filePath,
      fileFormat: 'novel',
      scriptData: document.body,
      novelConception: document.conception,
    };
  }

  const arcText = typeof data === 'string'
    ? data
    : data && typeof data === 'object' && 'content' in (data as Record<string, unknown>) && typeof (data as Record<string, unknown>).content === 'string'
      ? String((data as Record<string, unknown>).content || '')
      : '';

  return {
    currentFilePath: filePath,
    fileFormat: 'arc',
    scriptData: assignSceneClientIds(parseArc(arcText)),
  };
}

function getStorySaveScheduler(key: string): AutoSaveScheduler<StorySavePayload> {
  let scheduler = storySaveSchedulers.get(key);
  if (scheduler) return scheduler;
  scheduler = createAutoSaveScheduler(async payload => {
    const { progress } = payload;
    if (lastPersistedStoryPayload.get(key) === payload.content) {
      const pending = loadCreativeCache<PendingDraft>(draftKey(key));
      if (pending?.content === payload.content) saveCreativeCache(draftKey(key), null);
      Object.assign(progress, savedProgress(key, storyBases.get(key)?.revision));
      return;
    }
    if (key !== storyPersistKey(payload.projectName, payload.filePath)) throw new Error('用户已切换');
    const base = storyBases.get(key);
    progress.phase = 'saving';
    try {
      const args = [payload.projectName, payload.filePath, payload.content] as const;
      const result = base ? await saveStory(...args, base.revision) : await saveStory(...args);
      if (result?.revision && key === storyPersistKey(payload.projectName, payload.filePath)) {
        // 冲突对照使用实际落盘的排版，脏状态仍与编辑器序列化结果比较。
        const saved = { revision: result.revision, content: result.savedContent ?? payload.content };
        storyBases.set(key, saved);
        if (result.edit_issues) payload.onWarnings(result.edit_issues);
        saveCreativeCache(memoryKey(key), { revision: saved.revision, state: 'pending' });
        progress.phase = 'saved';
        progress.memory = 'pending';
        const pending = loadCreativeCache<PendingDraft>(draftKey(key));
        if (pending && pending.base.revision === base?.revision) {
          saveCreativeCache(draftKey(key), pending.content === payload.content ? null : { ...pending, base: saved });
        }
      } else {
        progress.phase = 'unconfirmed';
        storyBases.delete(key);
      }
    } catch (error) {
      progress.phase = 'failed';
      if (error && typeof error === 'object' && 'code' in error && error.code === 'revision_conflict') {
        payload.onConflict((error as { current?: SavedText }).current ?? null);
      }
      throw error;
    }
    lastPersistedStoryPayload.set(key, payload.content);
  }, {
    delay: 800,
    maxWait: 5000,
    onError: error => {
      bus.emit('toast', { type: 'error', message: `自动保存失败: ${getErrorMessage(error)}` });
      console.error('自动保存剧本失败:', error);
    },
  });
  storySaveSchedulers.set(key, scheduler);
  return scheduler;
}

function closeHistoryGroup(history: StoryHistoryState) {
  if (history.groupTimer) clearTimeout(history.groupTimer);
  history.groupTimer = null;
  history.groupOpen = false;
}

function serializeStoryDataForSave(filePath: string, scriptData: SceneWithClientId[] | string, novelConception = ''): string {
  if (filePath.endsWith('.md')) {
    return serializeNovelDocument(scriptData, novelConception);
  }
  return serializeToArc(Array.isArray(scriptData) ? scriptData : []);
}

function renameSpeakerInDialogues(nodes: ArcDialogueNode[] | undefined, oldName: string, newName: string): number {
  if (!Array.isArray(nodes)) return 0;
  let changed = 0;
  for (const node of nodes) {
    const speaker = String(node.speaker || '').trim();
    if (speaker === oldName) {
      node.speaker = newName;
      changed += 1;
    }
    if (typeof node.chr === 'string' && node.chr.trim() === oldName) {
      node.chr = newName;
      if (!node.speaker || node.speaker === oldName) {
        node.speaker = newName;
      }
      changed += 1;
    }
    if (Array.isArray(node.opt)) {
      for (const option of node.opt) {
        changed += renameSpeakerInDialogues(option.dia, oldName, newName);
      }
    }
  }
  return changed;
}

function findDialogueSelection(
  nodes: ArcDialogueNode[] | undefined,
  id: number | undefined,
): { dialogue: ArcDialogueNode; parent: ArcOptionNode | null } | null {
  if (!Array.isArray(nodes) || id === undefined) return null;
  for (const dialogue of nodes) {
    if (dialogue.id === id) return { dialogue, parent: null };
    for (const option of dialogue.opt || []) {
      const nested = findDialogueSelection(option.dia, id);
      if (nested) return { dialogue: nested.dialogue, parent: nested.parent || option };
    }
  }
  return null;
}

function buildStorySnapshot(filePath: string, store: SceneStoreState): StoryCacheSnapshot {
  return {
    currentFilePath: filePath,
    fileFormat: filePath.endsWith('.md') ? 'novel' : 'arc',
    scriptData: filePath.endsWith('.md')
      ? String(store.scriptData ?? '')
      : assignSceneClientIds(Array.isArray(store.scriptData) ? store.scriptData : []),
    novelConception: filePath.endsWith('.md') ? store.novelConception : '',
  };
}

export const useSceneStore = defineStore('scene', {
  state: (): SceneStoreState => ({
    saveProgress: null,
    arcWarnings: null,
    conflict: null,
    scriptData: [],
    currentFilePath: null,
    currentScene: null,
    currentNode: null,
    nodeParent: null,
    selectionType: '', // 'scene' | 'dialogue' | 'option' | 'novel'
    fileFormat: 'arc', // 支持 arc / novel
    workspaceMode: 'script', // script | novel
    novelConception: '', // 小说构思，仅编辑器可见，正文展示和投稿均不包含
    lastScriptwriterThought: '', // scriptwriter 的 thought（最近一次多段续写返回）
    canUndo: false,
    canRedo: false,
  }),
  actions: {
    _applyStorySnapshot(snapshot: StoryCacheSnapshot) {
      const previousSceneName = this.currentScene?.scene;
      const previousSelectionType = this.selectionType;
      const previousDialogueId = this.currentNode && 'id' in this.currentNode
        ? Number(this.currentNode.id)
        : undefined;
      const previousOptionText = this.selectionType === 'option'
        ? String(this.currentNode?.optn || '')
        : '';
      const previousParentDialogueId = this.selectionType === 'option' && this.nodeParent && 'id' in this.nodeParent
        ? Number(this.nodeParent.id)
        : undefined;
      this.currentFilePath = snapshot.currentFilePath;
      this.fileFormat = snapshot.fileFormat;

      if (snapshot.fileFormat === 'novel') {
        this.scriptData = String(snapshot.scriptData ?? '');
        this.novelConception = String(snapshot.novelConception ?? '');
        this.currentScene = null;
        this.currentNode = null;
        this.nodeParent = null;
        this.selectionType = 'novel';
        return;
      }

      const normalizedScenes = assignSceneClientIds(Array.isArray(snapshot.scriptData) ? snapshot.scriptData : []);
      this.scriptData = normalizedScenes;
      if (normalizedScenes.length > 0) {
        const found = previousSceneName
          ? normalizedScenes.find((scene) => scene.scene === previousSceneName)
          : null;
        this.currentScene = found || normalizedScenes[0];
        this.selectionType = 'scene';
      } else {
        this.currentScene = null;
        this.selectionType = '';
      }
      this.currentNode = null;
      this.nodeParent = null;
      if (previousSelectionType === 'dialogue' && this.currentScene) {
        const selected = findDialogueSelection(this.currentScene.dia, previousDialogueId);
        if (selected) {
          this.currentNode = selected.dialogue;
          this.nodeParent = selected.parent;
          this.selectionType = 'dialogue';
        }
      } else if (previousSelectionType === 'option' && this.currentScene) {
        const selectedParent = findDialogueSelection(this.currentScene.dia, previousParentDialogueId);
        const option = selectedParent?.dialogue.opt?.find(item => String(item.optn || '') === previousOptionText);
        if (selectedParent && option) {
          this.currentNode = option;
          this.nodeParent = selectedParent.dialogue;
          this.selectionType = 'option';
        }
      }
    },
    _syncCurrentStoryCache() {
      const projectStore = useProjectStore();
      if (!projectStore.currentProject || !this.currentFilePath) return;
      const cacheKey = buildStoryCacheKey(projectStore.currentProject, this.currentFilePath);
      saveCreativeCache(cacheKey, buildStorySnapshot(this.currentFilePath, this));
    },
    _currentStoryIdentity() {
      const projectStore = useProjectStore();
      const projectName = String(projectStore.currentProject || '');
      const filePath = String(this.currentFilePath || '');
      if (!projectName || !filePath) return null;
      return { projectName, filePath, key: storyPersistKey(projectName, filePath) };
    },
    replayRevision(): string {
      return this.fileFormat === 'arc' ? this.savedStoryRevision() : '';
    },
    savedStoryRevision(): string {
      const identity = this._currentStoryIdentity();
      if (!identity || this.conflict?.key === identity.key) return '';
      const content = serializeStoryDataForSave(identity.filePath, this.scriptData, this.novelConception);
      return content === lastPersistedStoryPayload.get(identity.key) ? storyBases.get(identity.key)?.revision ?? '' : '';
    },
    async queueCurrentStoryMemory(filePath: string) {
      const identity = this._currentStoryIdentity();
      if (!identity || identity.filePath !== filePath || !await this.flushStorySave() ||
          this._currentStoryIdentity()?.key !== identity.key) {
        throw new Error(i18n.global.t('composeDelivery.conflict'));
      }
      const revision = this.savedStoryRevision();
      if (!revision) throw new Error(i18n.global.t('composeDelivery.conflict'));
      const result = await absorbStoryMemory(identity.projectName, filePath, revision);
      if (result.revision !== revision || !result.queued) throw new Error(i18n.global.t('storySave.unconfirmed'));
      if (this._currentStoryIdentity()?.key !== identity.key || this.savedStoryRevision() !== revision) return;
      saveCreativeCache(memoryKey(identity.key), { revision, state: 'queued' });
      if (this.saveProgress?.key === identity.key) this.saveProgress.memory = 'queued';
    },
    _resetStoryHistory() {
      const identity = this._currentStoryIdentity();
      this.canUndo = false;
      this.canRedo = false;
      if (!identity) return;
      const previous = storyHistories.get(identity.key);
      if (previous) closeHistoryGroup(previous);
      storyHistories.set(identity.key, {
        past: [],
        future: [],
        observed: serializeStoryDataForSave(identity.filePath, this.scriptData, this.novelConception),
        groupOpen: false,
        groupTimer: null,
      });
    },
    _trackStoryChange(boundary = false) {
      const identity = this._currentStoryIdentity();
      if (!identity) return;
      const current = serializeStoryDataForSave(identity.filePath, this.scriptData, this.novelConception);
      let history = storyHistories.get(identity.key);
      if (!history) {
        history = { past: [], future: [], observed: current, groupOpen: false, groupTimer: null };
        storyHistories.set(identity.key, history);
        return;
      }
      if (history.observed === current) return;

      if (boundary || !history.groupOpen) {
        if (history.past.at(-1) !== history.observed) history.past.push(history.observed);
        if (history.past.length > STORY_HISTORY_LIMIT) history.past.shift();
      }
      history.observed = current;
      history.future = [];
      closeHistoryGroup(history);
      if (!boundary) {
        history.groupOpen = true;
        history.groupTimer = setTimeout(() => closeHistoryGroup(history!), STORY_HISTORY_GROUP_TIME);
      }
      this.canUndo = history.past.length > 0;
      this.canRedo = false;
    },
    _scheduleCurrentStoryPayload() {
      const identity = this._currentStoryIdentity();
      if (!identity) return null;
      const content = serializeStoryDataForSave(identity.filePath, this.scriptData, this.novelConception);
      saveCreativeCache(
        buildStoryCacheKey(identity.projectName, identity.filePath),
        buildStorySnapshot(identity.filePath, this),
      );
      const base = storyBases.get(identity.key);
      const changed = content !== lastPersistedStoryPayload.get(identity.key);
      const cached = !!base && (changed || !!loadCreativeCache(draftKey(identity.key))) &&
        saveCreativeCache(draftKey(identity.key), { base, content });
      // 每次调度独立持有进度，旧请求完成时不能把后续输入标为已保存。
      const progress = reactive<SaveProgress>({ key: identity.key, cached, phase: cached ? 'local' : 'unsaved' });
      this.saveProgress = progress;
      const scheduler = getStorySaveScheduler(identity.key);
      scheduler.schedule({ projectName: identity.projectName, filePath: identity.filePath, content, progress,
        onWarnings: items => {
          if (this._currentStoryIdentity()?.key === identity.key) this.arcWarnings = { key: identity.key, items };
        },
        onConflict: current => {
          if (this._currentStoryIdentity()?.key !== identity.key) return;
          const draft = serializeStoryDataForSave(identity.filePath, this.scriptData, this.novelConception);
          this.conflict = { key: identity.key, filePath: identity.filePath,
            base: storyBases.get(identity.key)?.content ?? '', draft, current };
        },
      });
      return scheduler;
    },
    scheduleStorySave(options: { boundary?: boolean } = {}) {
      this._trackStoryChange(!!options.boundary);
      this._scheduleCurrentStoryPayload();
    },
    async flushStorySave(): Promise<boolean> {
      if (this.conflict && this.conflict.key === this._currentStoryIdentity()?.key) return false;
      this._trackStoryChange(true);
      const scheduler = this._scheduleCurrentStoryPayload();
      return scheduler ? scheduler.flush() : true;
    },
    async undoStoryEdit(): Promise<boolean> {
      const identity = this._currentStoryIdentity();
      if (!identity) return false;
      const history = storyHistories.get(identity.key);
      if (!history?.past.length) return false;
      closeHistoryGroup(history);
      const current = serializeStoryDataForSave(identity.filePath, this.scriptData, this.novelConception);
      const target = history.past.pop()!;
      history.future.push(current);
      history.observed = target;
      this._applyStorySnapshot(normalizeStoryResponse(identity.filePath, target));
      this.canUndo = history.past.length > 0;
      this.canRedo = true;
      this._syncCurrentStoryCache();
      this._scheduleCurrentStoryPayload();
      return true;
    },
    async redoStoryEdit(): Promise<boolean> {
      const identity = this._currentStoryIdentity();
      if (!identity) return false;
      const history = storyHistories.get(identity.key);
      if (!history?.future.length) return false;
      closeHistoryGroup(history);
      const current = serializeStoryDataForSave(identity.filePath, this.scriptData, this.novelConception);
      const target = history.future.pop()!;
      history.past.push(current);
      history.observed = target;
      this._applyStorySnapshot(normalizeStoryResponse(identity.filePath, target));
      this.canUndo = true;
      this.canRedo = history.future.length > 0;
      this._syncCurrentStoryCache();
      this._scheduleCurrentStoryPayload();
      return true;
    },
    setWorkspaceMode(mode: string) {
      this.workspaceMode = mode === 'novel' ? 'novel' : 'script';
    },
    async loadWorkspaceMode(projectName: string) {
      if (!projectName) return;
      try {
        const owner = getUserId();
        const mode = await getProjectWorkspaceMode(projectName);
        if (owner !== getUserId() || useProjectStore().currentProject !== projectName) return;
        if (this.workspaceMode !== mode) {
          this.resetForWorkspaceMode(mode);
        } else {
          this.workspaceMode = mode;
          this.fileFormat = mode === 'novel' ? 'novel' : 'arc';
        }
      } catch (error) {
        console.warn('[sceneStore] 加载项目创作模式失败:', error);
      }
    },
    resetForWorkspaceMode(mode: string) {
      this.saveProgress = null;
      const normalized = mode === 'novel' ? 'novel' : 'script';
      this.arcWarnings = null;
      this.workspaceMode = normalized;
      this.currentFilePath = null;
      this.currentScene = null;
      this.currentNode = null;
      this.nodeParent = null;
      this.lastScriptwriterThought = '';
      this.novelConception = '';
      this.canUndo = false;
      this.canRedo = false;
      if (normalized === 'novel') {
        this.scriptData = '';
        this.fileFormat = 'novel';
        this.selectionType = 'novel';
      } else {
        this.scriptData = [];
        this.fileFormat = 'arc';
        this.selectionType = '';
      }
    },
    async checkStoryVersion(preview = false) {
      const identity = this._currentStoryIdentity();
      const progress = this.saveProgress;
      if (!identity || progress?.key !== identity.key || progress.phase !== 'saved' || this.conflict) return;
      const { key, projectName, filePath } = identity;
      const base = storyBases.get(key);
      if (!base) return;
      const data = preview ? await fetchStoryFile(projectName, filePath) : null;
      const revision = data ? data.revision : await fetchStoryRevision(projectName, filePath);
      // 在检查途中切稿、开始编辑或完成一次保存，旧响应都不能接管当前工作台。
      if (this._currentStoryIdentity()?.key !== key || this.saveProgress !== progress ||
          storyBases.get(key) !== base || this.conflict || !revision) return;
      progress.newer = revision !== base.revision;
      if (!data || !progress.newer || this.savedStoryRevision() !== base.revision ||
          storySaveSchedulers.get(key)?.hasPending()) return;
      this.conflict = { preview: true, key, filePath, base: base.content,
        draft: lastPersistedStoryPayload.get(key)!, current: { ...data, revision } };
    },
    async mergeConflictDialogue(decisions?: DialogueDecisions) {
      const identity = this._currentStoryIdentity();
      const entry = this.conflict;
      const revision = entry?.current?.revision;
      if (!entry || entry.preview || !identity || entry.key !== identity.key || !revision ||
          entry.filePath.endsWith('.md')) throw new Error('stale');
      const unchanged = () => this.conflict === entry && entry.current?.revision === revision &&
        this._currentStoryIdentity()?.key === identity.key &&
        entry.draft === serializeStoryDataForSave(entry.filePath, this.scriptData, this.novelConception);
      if (!unchanged()) throw new Error('stale');
      const response = await mergeStoryDialogue(identity.projectName, entry.filePath, revision,
        entry.base, entry.draft, decisions);
      if (!unchanged()) throw new Error('stale');
      if ('rows' in response) {
        if (decisions || !response.rows.length) throw new Error('structure');
        return response.rows;
      }
      if (!decisions || !response.revision || typeof response.content !== 'string') throw new Error('failed');
      // 只在服务端确认提交后接纳实际落盘稿，保留扩展指令的投影与原文两份视图。
      entry.current = response;
      saveCreativeCache(memoryKey(identity.key), { revision: response.revision, state: 'pending' });
      await this.resolveConflict('discard');
    },
    async resolveConflict(action: 'discard' | 'compare' | 'apply' | 'later', merged?: string) {
      const conflict = this.conflict;
      const identity = this._currentStoryIdentity();
      if (!conflict || !identity || conflict.key !== identity.key) return;
      const { key, filePath, current, draft } = conflict;
      if (conflict.preview) {
        if (action === 'later') {
          this.conflict = null;
          return;
        }
        if (action !== 'discard' || !current) return;
        if (draft !== serializeStoryDataForSave(filePath, this.scriptData, this.novelConception)
            || storySaveSchedulers.get(key)?.hasPending()) {
          this.conflict = null;
          return;
        }
      } else if (action === 'later') return;
      if (action === 'compare') {
        const latest = await fetchStoryFile(identity.projectName, filePath);
        if (this.conflict === conflict && latest.revision) {
          conflict.current = { ...latest, revision: latest.revision };
        }
        return;
      }
      storySaveSchedulers.get(key)?.cancel();
      if (action === 'discard') {
        saveCreativeCache(draftKey(key), null);
        if (current) {
          this.rememberWarnings(key, current);
          this._applyStorySnapshot(normalizeStoryResponse(filePath, current.editor_content ?? current.content));
          storyBases.set(key, current);
          this.saveProgress = savedProgress(key, current.revision);
          lastPersistedStoryPayload.set(key, serializeStoryDataForSave(filePath, this.scriptData, this.novelConception));
          this._syncCurrentStoryCache();
          this._resetStoryHistory();
        } else {
          this.resetForWorkspaceMode(this.workspaceMode);
        }
        this.conflict = null;
        return;
      }
      if (!current || draft !== serializeStoryDataForSave(filePath, this.scriptData, this.novelConception)) return;
      if (merged !== undefined) {
        if (!filePath.endsWith('.md') || !merged.trim() || !editableNovel(merged)) return;
        this._applyStorySnapshot(normalizeStoryResponse(filePath, merged));
        this._trackStoryChange(true);
      }
      storyBases.set(key, current);
      lastPersistedStoryPayload.delete(key);
      this.conflict = null;
      await this.flushStorySave();
    },
    rememberWarnings(key: string, data: Pick<SavedText, 'edit_issue' | 'edit_issues'>) {
      const items = data.edit_issues ?? (data.edit_issue ? [data.edit_issue] : []);
      this.arcWarnings = items.length ? { key, items } : null;
    },
    async refreshReviewedStory(base: string) {
      const current = this._currentStoryIdentity();
      // 版本包含真实路径，兼容提案使用展示名。loadStory 在请求前后检查本地草稿。
      if (current && !this.conflict && storyBases.get(current.key)?.revision === base) {
        await this.loadStory(current.filePath);
      }
    },
    async loadStory(filePath: string | null | undefined, expectedUnitId?: string,
      target?: { revision: string; active: () => boolean }) {
      if (!target && this.currentFilePath && this.currentFilePath !== filePath && !await this.flushStorySave()) return;
      if (target && !target.active()) return false;
      const requestId = ++storyLoadRequestSeq;
      if (!target) this.arcWarnings = null;
        if (!filePath) {
          this.scriptData = [];
          this.currentFilePath = null;
          this.currentScene = null;
        this.currentNode = null;
        this.nodeParent = null;
        this.selectionType = '';
        this.fileFormat = 'arc';
        this.lastScriptwriterThought = '';
        this.novelConception = '';
        this.canUndo = false;
        this.canRedo = false;
        return;
      }
      try {
        const projectStore = useProjectStore();
        const requestedProject = String(projectStore.currentProject || '');
        const cacheKey = buildStoryCacheKey(requestedProject, filePath);
        const cached = loadCreativeCache<StoryCacheSnapshot>(cacheKey);
        const key = storyPersistKey(requestedProject, filePath);
        const pending = loadCreativeCache<PendingDraft>(draftKey(key));
        const recovering = this.currentFilePath !== filePath && pending?.base?.revision;
        // 回执导航先核实身份和版本，避免将同路径缓存或待恢复草稿提前切进编辑器。
        if (target && pending) return false;
        if (recovering && pending) {
          storyBases.set(key, pending.base);
          this._applyStorySnapshot(normalizeStoryResponse(filePath, pending.content));
        } else if (!target && filePath.endsWith('.md') && cached?.currentFilePath === filePath && this.currentFilePath !== filePath
            && (!expectedUnitId || expectedUnitId === cached.unitId) && storyBases.has(key)) {
          this._applyStorySnapshot(cached);
        }

        const before = serializeStoryDataForSave(filePath, this.scriptData, this.novelConception);
        const baseline = lastPersistedStoryPayload.get(key);
        const data = await fetchStoryFile(requestedProject, filePath);
        if (requestId !== storyLoadRequestSeq || String(projectStore.currentProject || '') !== requestedProject) {
          return;
        }
        if (key !== storyPersistKey(requestedProject, filePath)) return;
        if (target && (!target.active() || target.revision !== data.revision || loadCreativeCache(draftKey(key)))) return false;
        if (expectedUnitId && data.unit_id !== expectedUnitId) {
          bus.emit('toast', { type: 'error', message: i18n.global.t('storyRename.changedUnit') });
          return false;
        }
        this.rememberWarnings(key, data);
        const remoteSnapshot = normalizeStoryResponse(filePath, data.editor_content ?? data);
        const remote = serializeStoryDataForSave(filePath, remoteSnapshot.scriptData, remoteSnapshot.novelConception);
        const now = serializeStoryDataForSave(filePath, this.scriptData, this.novelConception);
        if (recovering && pending && data.revision && now !== remote) {
          this._resetStoryHistory();
          storySaveSchedulers.get(key)?.cancel();
          this.conflict = { key, filePath, base: pending.base.content, draft: now,
            current: { ...data, revision: data.revision } };
          return;
        }
        if (recovering && now === remote) saveCreativeCache(draftKey(key), null);
        if (this.currentFilePath === filePath && (
          before !== now || baseline !== lastPersistedStoryPayload.get(key)
          || (baseline !== undefined && now !== baseline) || storySaveSchedulers.get(key)?.hasPending()
        )) return;
        if (data.revision) storyBases.set(key, { content: data.content, revision: data.revision });
        else storyBases.delete(key);
        lastPersistedStoryPayload.set(key, remote);
        this.saveProgress = savedProgress(key, data.revision);
        const localSnapshot = buildStorySnapshot(filePath, this);
        // 同文改名、空白章切换也必须切换保存目标。快照比较中的路径已是请求路径。
        if (this.currentFilePath !== filePath || !isCreativeCacheEqual(localSnapshot, remoteSnapshot)) {
          this._applyStorySnapshot(remoteSnapshot);
        }
        if (remoteSnapshot.fileFormat === 'novel') rememberChapter(requestedProject, filePath, data.unit_id);
        saveCreativeCache(cacheKey, { ...remoteSnapshot, unitId: data.unit_id });
        this._resetStoryHistory();
        if (target) return true;
      } catch (error: unknown) {
        console.error('加载剧本失败:', error);
        bus.emit('toast', { type: 'error', message: `加载剧本失败: ${getErrorMessage(error)}` });
      }
    },
    async _saveStory(): Promise<boolean> {
      return this.flushStorySave();
    },
    selectScene(scene: SceneWithClientId) {
      this.currentScene = scene;
      this.currentNode = null;
      this.nodeParent = null;
      this.selectionType = 'scene';
    },
    selectDialogue(dialogue: ArcDialogueNode, parent: SceneParentNode | null = null) {
      this.currentNode = dialogue;
      this.nodeParent = parent;
      this.selectionType = 'dialogue';
    },
    selectOption(option: ArcOptionNode, parentDialogue: SceneParentNode) {
      this.currentNode = option;
      this.nodeParent = parentDialogue;
      this.selectionType = 'option';
    },
    updateCurrentScene(fields: Partial<SceneWithClientId>) {
      if (!this.currentScene) return;
      Object.assign(this.currentScene, fields);
      this.scheduleStorySave();
    },
    updateCurrentDialogue(fields: Partial<ArcDialogueNode>) {
      if (!this.currentNode || this.selectionType !== 'dialogue') return;
      Object.assign(this.currentNode, fields);
      this.scheduleStorySave();
    },
    updateCurrentOption(fields: Partial<ArcOptionNode>) {
      if (!this.currentNode || this.selectionType !== 'option') return;
      Object.assign(this.currentNode, fields);
      this.scheduleStorySave();
    },
    renameSpeaker(oldName: string, newName: string): number {
      const from = String(oldName || '').trim();
      const to = String(newName || '').trim();
      if (!from || !to || from === to || this.fileFormat !== 'arc' || !Array.isArray(this.scriptData)) return 0;

      let changed = 0;
      for (const scene of this.scriptData) {
        changed += renameSpeakerInDialogues(scene.dia, from, to);
      }
      if (changed > 0) {
        this.scheduleStorySave({ boundary: true });
      }
      return changed;
    },
    async createNewScene(opts: { title?: string; message?: string } = {}) {
      const defaultTitle = this.workspaceMode === 'novel' ? '新建章节' : '新建场景';
      const defaultMsg = this.workspaceMode === 'novel' ? '请输入新章节的名称:' : '请输入新场景的名称:';
      const sceneName = await new Promise<unknown>((resolve) => {
        bus.emit('prompt', {
          title: opts.title || defaultTitle,
          message: opts.message || defaultMsg,
          resolve
        });
      });
      if (typeof sceneName === 'string' && sceneName.trim()) {
        const newScene: SceneWithClientId = {
          scene: sceneName,
          guide: '',
          intro: '',
          thought: '',
          button_text: '',
          conditions: null,
          effects: null,
          trigger_event: '',
          priority: 0,
          once_key: '',
          hiden: false,
          dia: [],
          __sid: `scene-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
        };
        if (!Array.isArray(this.scriptData)) {
          this.scriptData = [];
        }
        this.scriptData.push(newScene);
        this.selectScene(newScene);
        this.scheduleStorySave({ boundary: true });
        return newScene; // Return the newly created scene object
      }
      return null;
    },
    async deleteCurrentScene() {
      // n-popconfirm 已经提供确认功能，无需额外确认
      if (!this.currentScene || !Array.isArray(this.scriptData)) return;
      const idx = this.scriptData.indexOf(this.currentScene);
      if (idx >= 0) {
        this.scriptData.splice(idx, 1);
        this.currentScene = this.scriptData[0] || null;
        this.currentNode = null;
        this.nodeParent = null;
        this.selectionType = this.currentScene ? 'scene' : '';
        this.scheduleStorySave({ boundary: true });
        bus.emit('toast', { type: 'success', message: '场景已删除' });
      }
    },

    setLastScriptwriterThought(thought: unknown) {
      this.lastScriptwriterThought = (thought ?? '').toString();
    },

    async updateNovelContent(content: unknown) {
      this.scriptData = String(content ?? '');
      this.currentScene = null;
      this.currentNode = null;
      this.nodeParent = null;
      this.selectionType = 'novel';
      this.scheduleStorySave();
    },

    updateNovelConception(conception: unknown) {
      this.novelConception = String(conception ?? '');
      this.currentScene = null;
      this.currentNode = null;
      this.nodeParent = null;
      this.selectionType = 'novel';
      this.scheduleStorySave();
    }
  },
});
