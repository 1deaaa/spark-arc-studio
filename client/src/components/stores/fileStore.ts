import type { ManuscriptTarget } from '@/services/storyService';
import { lastChapter, type ChapterVisit } from '@/utils/novelResume';
import { defineStore } from 'pinia';
import { fetchStoryFile, fetchFileTree, createFileOrFolder, deleteFileOrFolder, renameFileOrFolder } from '@/services/api';
import { useProjectStore } from './projectStore';
import { useSceneStore } from './sceneStore';
import { i18n } from '@/i18n';
import { newRequestId } from '@/utils/requestId';
import { getUserId } from '@/services/apiClient';
import { RenamePending, type RenameReceipt } from '@/services/renameRecovery';
import bus from '@/eventBus';
import type { StoryFileTreeNode } from '@/services/aiContracts';

type FileTreeNode = StoryFileTreeNode;

let fileTreeRequestSeq = 0;

function treeKey(owner: string | null, project: string, format: 'arc' | 'novel') {
  return 'filetree-cache:' + JSON.stringify([owner, project, format]);
}

type FileStoreState = {
  // 已有顺序可以来自缓存或正在刷新中的目录，不能代替 confirmedTree 的版本确认。
  orderedTreeKey: string | null;
  confirmedTree: { owner: string | null; project: string; format: 'arc' | 'novel' } | null;
  recovery: { owner: string | null; project: string; receipt: RenameReceipt | null } | null;
  fileTree: FileTreeNode[];
  selectedFile: FileTreeNode | null;
  activeFormatFilter: 'arc' | 'novel';
  selectedFiles: FileTreeNode[];
  lastSelectedFile: FileTreeNode | null;
};

function getErrorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  return String(error);
}

export const useFileStore = defineStore('file', {
  state: (): FileStoreState => ({
    confirmedTree: null,
    orderedTreeKey: null,
    recovery: null,
    fileTree: [],
    selectedFile: null,
    activeFormatFilter: 'arc',
    // 多选支持
    selectedFiles: [],      // 多选的文件列表
    lastSelectedFile: null, // 用于 Shift 连续选择的锚点
  }),
  getters: {
    pathsByUnit(state): ReadonlyMap<string, string | null> {
      const paths = new Map<string, string | null>();
      const seen = new Set<string>();
      const duplicate = new Set<string>();
      for (const item of flattenFileTree(state.fileTree)) {
        if (item.type !== 'story' || !item.path) continue;
        if (seen.has(item.path)) duplicate.add(item.path);
        seen.add(item.path);
        if (item.unit_id) paths.set(item.unit_id, paths.has(item.unit_id) ? null : item.path);
      }
      for (const [id, path] of paths) if (path && duplicate.has(path)) paths.set(id, null);
      return paths;
    },
    // 判断某个文件是否在多选列表中
    isFileSelected: (state: FileStoreState) => (item: FileTreeNode) => {
      if (!item.path) return false;
      return state.selectedFiles.some(f => f.path === item.path);
    },
    // 多选数量
    selectedCount: (state: FileStoreState) => state.selectedFiles.length,
  },
  actions: {
    // 清空多选
    clearSelection() {
      this.selectedFiles = [];
      this.lastSelectedFile = null;
    },
    // 单选（普通点击）
    selectSingle(item: FileTreeNode) {
      this.selectedFile = item;
      this.selectedFiles = [item];
      this.lastSelectedFile = item;
    },
    // Ctrl 点击切换选中
    toggleSelect(item: FileTreeNode) {
      if (!item.path) return;
      const idx = this.selectedFiles.findIndex(f => f.path === item.path);
      if (idx >= 0) {
        this.selectedFiles.splice(idx, 1);
        // 如果取消的是当前 selectedFile，更新它
        if (this.selectedFile?.path === item.path) {
          this.selectedFile = this.selectedFiles[0] || null;
        }
      } else {
        this.selectedFiles.push(item);
        this.selectedFile = item;
      }
      this.lastSelectedFile = item;
    },
    // Shift 点击范围选择
    selectRange(item: FileTreeNode, flatList: FileTreeNode[]) {
      if (!item.path) return;
      if (!this.lastSelectedFile) {
        this.selectSingle(item);
        return;
      }
      const anchor = this.lastSelectedFile;
      const lastIdx = flatList.findIndex(f => f.path === anchor.path);
      const curIdx = flatList.findIndex(f => f.path === item.path);
      if (lastIdx < 0 || curIdx < 0) {
        this.selectSingle(item);
        return;
      }
      const start = Math.min(lastIdx, curIdx);
      const end = Math.max(lastIdx, curIdx);
      const rangeItems = flatList.slice(start, end + 1);
      // 合并到现有选择（去重）
      for (const it of rangeItems) {
        if (!this.selectedFiles.some(f => f.path === it.path)) {
          this.selectedFiles.push(it);
        }
      }
      this.selectedFile = item;
    },
    resetProjectTree() {
      this.orderedTreeKey = null;
      ++fileTreeRequestSeq;
      this.confirmedTree = null;
      this.recovery = null;
      this.fileTree = [];
      this.selectedFile = null;
      this.clearSelection();
    },
    resumeChapter(project: string, visit: ChapterVisit = 'opened') {
      const tree = this.confirmedTree;
      if (!tree || tree.project !== project || tree.owner !== getUserId() || tree.format !== 'novel'
          || this.recovery || useProjectStore().currentProject !== project) return null;
      const last = lastChapter(project, visit);
      if (!last) return null;
      const stories = flattenFileTree(this.fileTree).filter(item => item.type === 'story');
      const matches = stories.filter(item => 'unitId' in last ? item.unit_id === last.unitId : item.path === last.path);
      if (matches.length !== 1 || stories.some(item => item !== matches[0] && item.path === matches[0].path)) return null;
      return matches[0];
    },
    async loadFileTree(projectName: string, format: string | null = null) {
      const requestId = ++fileTreeRequestSeq;
      this.confirmedTree = null;
      const owner = getUserId();
      try {
        const normalizedFormat: 'arc' | 'novel' = format === 'novel'
          ? 'novel'
          : format === 'arc' || format === 'script'
            ? 'arc'
            : this.activeFormatFilter;
        const cacheKey = treeKey(owner, projectName, normalizedFormat);
        if (this.orderedTreeKey && this.orderedTreeKey !== cacheKey) {
          this.orderedTreeKey = null;
          this.fileTree = [];
          this.selectedFile = null;
          this.clearSelection();
        }
        const selectedPath = this.selectedFile?.path || null;
        this.activeFormatFilter = normalizedFormat;

        // 1. 同步加载本地 localStorage 缓存，实现瞬间“秒开”
        let cached: string | null = null;
        try {
          if (owner && !this.recovery) cached = localStorage.getItem(cacheKey);
          // 同一目录刚刚拖动过时，不能先用旧缓存覆盖作者排好的顺序。
          if (cached && this.orderedTreeKey !== cacheKey) {
            const cachedFiles = JSON.parse(cached);
            if (Array.isArray(cachedFiles)) {
              this.orderedTreeKey = cacheKey;
              this.fileTree = cachedFiles;
              if (selectedPath) {
                this.selectedFile = findByPath(cachedFiles, selectedPath);
              }
            }
          }
        } catch (cacheError) {
          console.warn('[fileStore] 加载或解析本地文件树缓存失败:', cacheError);
        }

        // 2. 异步静默拉取后端最新数据
        const files = await fetchFileTree(projectName, normalizedFormat);
        if (requestId !== fileTreeRequestSeq || owner !== getUserId()) {
          return;
        }

        if (!Array.isArray(files)) throw new Error('目录响应格式错误');
        this.recovery = null;

        // 3. 对比差异 (SWR 策略)：仅在确实有变动时更新 State 并重新写入缓存，避免 DOM 震荡
        const newFilesStr = JSON.stringify(files);
        const oldFilesStr = JSON.stringify(this.fileTree);
        if (newFilesStr !== oldFilesStr) {
          this.fileTree = files;
          if (selectedPath) {
            this.selectedFile = findByPath(files, selectedPath);
          }
        }
        this.orderedTreeKey = cacheKey;
        this.confirmedTree = { owner, project: projectName, format: normalizedFormat };
        if (owner && cached !== newFilesStr) {
          try {
            localStorage.setItem(cacheKey, newFilesStr);
          } catch (storageError) {
            console.warn('[fileStore] 保存本地文件树缓存失败:', storageError);
          }
        }
      } catch (error: unknown) {
        if (requestId !== fileTreeRequestSeq || owner !== getUserId()) return;
        if (error instanceof RenamePending) {
          this.orderedTreeKey = null;
          this.recovery = { owner, project: projectName, receipt: error.receipt };
          this.fileTree = [];
          this.selectedFile = null;
          this.clearSelection();
          return;
        }
        bus.emit('toast', { type: 'error', message: i18n.global.t('storyRename.treeUnavailable') });
        console.error('加载文件树失败:', error);
      }
    },
    async openVerifiedManuscript(project: string, target: ManuscriptTarget, signal: AbortSignal) {
      const scene = useSceneStore();
      const owner = getUserId();
      const file = scene.currentFilePath;
      const selected = this.selectedFile;
      const format = target.path.endsWith('.md') ? 'novel' : 'arc';
      const active = () => !signal.aborted && !this.recovery && getUserId() === owner &&
        useProjectStore().currentProject === project && scene.currentFilePath === file &&
        this.selectedFile === selected && this.activeFormatFilter === format && !scene.conflict;
      if (!active() || !target.unitId || !target.revision || !target.path) return false;
      if (file && !await scene.flushStorySave()) return false;
      const revision = scene.savedStoryRevision();
      const valid = () => active() && (!file || (!!revision && scene.savedStoryRevision() === revision));
      if (!valid()) return false;
      // 树和正文都核对后才切换选中行，失败时不影响作者手上的旧稿。
      const request = fileTreeRequestSeq;
      const tree = await fetchFileTree(project, format);
      const current = () => request === fileTreeRequestSeq && valid();
      if (!current()) return false;
      const matches = flattenFileTree(tree).filter(row => row.type === 'story' &&
        (row.path === target.path || row.unit_id === target.unitId));
      const match = matches[0];
      if (matches.length !== 1 || match.path !== target.path || match.unit_id !== target.unitId) return false;
      if (!await scene.loadStory(target.path, target.unitId, { revision: target.revision, active: current })) return false;
      this.orderedTreeKey = treeKey(owner, project, format);
      this.fileTree = tree;
      this.confirmedTree = { owner, project, format };
      this.selectedFile = match;
      return true;
    },
    async setCurrentFile(projectName: string, filePath: string, exact = false) {
      // 确保文件树存在（首次进入时可能还未加载或未完成）
      if (!Array.isArray(this.fileTree) || this.fileTree.length === 0) {
        await this.loadFileTree(projectName, String(filePath).endsWith('.md') ? 'novel' : 'arc');
      }
      // 在树中查找该文件并选中，同时加载剧本
      if (exact && useProjectStore().currentProject !== projectName) return;
      const target = findByPath(this.fileTree, filePath);
      const selected = exact ? target : target || findByNameInTree(this.fileTree, filePath);
      if (!selected) {
        throw new Error(`文件未找到: ${filePath}`);
      }

      this.selectedFile = selected;
      if (selected.type === 'story' && selected.path) {
        const sceneStore = useSceneStore();
        if (exact && selected.unit_id) {
          if (await sceneStore.loadStory(selected.path, selected.unit_id) === false) {
            if (this.selectedFile === selected) this.selectedFile = null;
            return;
          }
        } else await sceneStore.loadStory(selected.path);

        // 用户主动切换文件时，编辑焦点应回到场景；内部重载仍由 loadStory 自行恢复节点。
        if (sceneStore.currentFilePath === selected.path && sceneStore.currentScene) {
          sceneStore.selectScene(sceneStore.currentScene);
        }
      }
    },
    async createFile(type: 'folder' | 'story', parentDir = '', opts: Record<string, unknown> = {}): Promise<string | null> {
      const projectStore = useProjectStore();
      const sceneStore = useSceneStore();
      const project = projectStore.currentProject;
      const owner = getUserId();
      const format = this.activeFormatFilter;
      const mode = sceneStore.workspaceMode;
      // 输入名称期间可能切换项目，不能把旧窗口的操作落到新目录。
      const sameTarget = () => project && projectStore.currentProject === project && getUserId() === owner
        && this.activeFormatFilter === format && sceneStore.workspaceMode === mode && !this.recovery;
      if (!sameTarget()) return null;
      // prompt 弹窗始终居中显示，不使用鼠标坐标定位（坐标仅 confirm 类弹窗使用）
      const { x: _x, y: _y, ...promptOpts } = opts as { x?: unknown; y?: unknown; [k: string]: unknown };
      // 兜底文案：当调用方未传入 i18n 文案时使用（应尽量由调用方传入 i18n 文案）
      const isNovel = sceneStore.workspaceMode === 'novel';
      const defaultTitle = type === 'folder'
        ? (isNovel ? '新建分卷' : '新建章节')
        : (isNovel ? '新建章节' : '新建场景');
      const defaultMessage = type === 'folder'
        ? (isNovel ? '请输入新的分卷名称：' : '请输入新的章节名称：')
        : (isNovel ? '请输入新的章节名称：' : '请输入新的场景名称：');
      const name = await new Promise<string | null>((resolve) => {
        bus.emit('prompt', {
          title: defaultTitle,
          message: defaultMessage,
          resolve: (value: unknown) => resolve(typeof value === 'string' ? value : null),
          ...promptOpts
        });
      });
      if (name && sameTarget()) {
        try {
          let normalizedName = String(name || '').trim();
          if (type === 'story' && !/\.(arc|md)$/i.test(normalizedName)) {
            normalizedName += this.activeFormatFilter === 'novel' ? '.md' : '.arc';
          }
          const target = parentDir ? `${parentDir.replace(/\/+$/,'').replace(/^\/+/, '')}/${normalizedName}` : normalizedName;
          await createFileOrFolder(project, type, target);
          if (!sameTarget()) return null;
          await this.loadFileTree(project, format);
          if (!sameTarget()) return null;
          return type === 'story' && this.activeFormatFilter === 'arc'
            ? target.replace(/\.arc$/i, '')
            : target;
        } catch (error: unknown) {
          bus.emit('toast', { type: 'error', message: `创建失败: ${getErrorMessage(error)}` });
        }
      }
      return null;
    },
    async deleteSelectedFile(opts: Record<string, unknown> = {}) {
      if (!this.selectedFile) {
        bus.emit('toast', { type: 'error', message: '请先选择一个作品或章节' });
        return;
      }
      const ok = await new Promise<boolean>((resolve) => bus.emit('confirm', {
        title: '删除',
        message: `确定要删除 "${this.selectedFile?.name}" 吗？`,
        resolve: (value: unknown) => resolve(Boolean(value)),
        ...opts
      }));
      if (ok) {
        try {
          if (!this.selectedFile.path) {
            throw new Error('无效文件路径');
          }
          const projectStore = useProjectStore();
          await deleteFileOrFolder(projectStore.currentProject, this.selectedFile.path);
          this.selectedFile = null;
          this.selectedFiles = this.selectedFiles.filter(f => f.path !== this.selectedFile?.path);
          await this.loadFileTree(projectStore.currentProject);
        } catch (error: unknown) {
          bus.emit('toast', { type: 'error', message: `删除失败: ${getErrorMessage(error)}` });
        }
      }
    },
    // 批量删除多选文件
    async deleteSelectedFiles(opts: Record<string, unknown> = {}) {
      if (this.selectedFiles.length === 0) {
        bus.emit('toast', { type: 'error', message: '请先选择要删除的作品或章节' });
        return;
      }
      const count = this.selectedFiles.length;
      const names = this.selectedFiles.map(f => f.name).join(', ');
      const ok = await new Promise<boolean>((resolve) => bus.emit('confirm', {
        title: '批量删除',
        message: `确定要删除选中的 ${count} 个项目吗？\n${names}`,
        resolve: (value: unknown) => resolve(Boolean(value)),
        ...opts 
      }));
      if (ok) {
        const projectStore = useProjectStore();
        let successCount = 0;
        let failCount = 0;
        // 逐个删除
        for (const file of [...this.selectedFiles]) {
          try {
            if (!file.path) {
              failCount++;
              continue;
            }
            await deleteFileOrFolder(projectStore.currentProject, file.path);
            successCount++;
          } catch (error: unknown) {
            failCount++;
            console.error(`删除 ${file.name} 失败:`, error);
          }
        }
        // 清空选择
        this.selectedFiles = [];
        this.selectedFile = null;
        this.lastSelectedFile = null;
        await this.loadFileTree(projectStore.currentProject);
        if (failCount > 0) {
          bus.emit('toast', { type: 'warning', message: `删除完成：成功 ${successCount} 个，失败 ${failCount} 个` });
        } else {
          bus.emit('toast', { type: 'success', message: `成功删除 ${successCount} 个项目` });
        }
      }
    },
    async renameSelectedFile(opts: Record<string, unknown> = {}) {
      const selected = this.selectedFile;
      const projects = useProjectStore();
      const project = projects.currentProject;
      if (!selected || !project || this.recovery) return;
      const owner = getUserId();
      const scene = useSceneStore();
      const oldPath = selected.path;
      const active = scene.currentFilePath;
      const editing = !!active && (selected.type === 'folder' ? active.startsWith(oldPath + '/') : active === oldPath);
      const sameProject = () => projects.currentProject === project && owner === getUserId();
      const valid = () => sameProject() && this.selectedFile === selected && active === scene.currentFilePath;
      const t = i18n.global.t;
      try {
        if (editing && (!await scene.flushStorySave() || !valid())) return;
        const baseline = editing ? scene.savedStoryRevision() : '';
        const expectedRevision = selected.type === 'folder' ? selected.revision :
          editing ? baseline : (await fetchStoryFile(project, oldPath)).revision;
        if (!valid()) return;
        if (!expectedRevision || (editing && !baseline)) throw new Error('缺少版本');
        const name = await new Promise<string | null>(resolve => bus.emit('prompt', {
          ...opts, title: t('storyRename.title'), message: t('storyRename.name', { name: selected.name }),
          resolve: (value: unknown) => resolve(typeof value === 'string' ? value.trim() : null),
        }));
        if (!name || name === selected.name || !valid()) return;
        if (editing && scene.savedStoryRevision() !== baseline) throw new Error('草稿已变化');
        const newPath = oldPath.slice(0, oldPath.lastIndexOf('/') + 1) + name;
        const result = await renameFileOrFolder(project, oldPath, newPath, {
          type: selected.type, expectedRevision, requestId: newRequestId(),
        });
        if (!sameProject()) return;
        if (!result.success || typeof result.filename !== 'string') throw new Error('缺少回执');
        const follow = valid();
        await this.loadFileTree(project);
        if (!sameProject() || !follow || scene.currentFilePath !== active || this.recovery) return;
        if (this.selectedFile && this.selectedFile.path !== oldPath) return;
        if (editing && active) {
          if (scene.savedStoryRevision() !== baseline) throw new Error('保留未同步的草稿');
          await this.setCurrentFile(project, result.filename + active.slice(oldPath.length), true);
        } else {
          this.selectedFile = findByPath(this.fileTree, result.filename);
        }
      } catch {
        if (!sameProject()) return;
        bus.emit('toast', { type: 'error', message: t('storyRename.check') });
        await this.loadFileTree(project);
      }
    },
  },
});

function findByPath(tree: FileTreeNode[], path: string): FileTreeNode | null {
  for (const item of tree) {
    if (item.path && item.path === path) return item;
    if (Array.isArray(item.children)) {
      const r = findByPath(item.children, path);
      if (r) return r;
    }
  }
  return null;
}

function findByNameInTree(tree: FileTreeNode[], name: string): FileTreeNode | null {
  const nn = String(name).replace(/^.*\//, '');
  for (const item of tree) {
    if (item.name === nn) return item;
    if (Array.isArray(item.children)) {
      const r = findByNameInTree(item.children, nn);
      if (r) return r;
    }
  }
  return null;
}

// 将文件树展平为一维数组（用于 Shift 范围选择）
export function flattenFileTree(tree: FileTreeNode[]): FileTreeNode[] {
  const result: FileTreeNode[] = [];
  function walk(items: FileTreeNode[]) {
    for (const item of items) {
      result.push(item);
      if (Array.isArray(item.children) && item.children.length > 0) {
        walk(item.children);
      }
    }
  }
  walk(tree);
  return result;
}
