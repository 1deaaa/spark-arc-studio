<template>
  <header class="app-header no-select" data-tauri-drag-region @mousedown="onHeaderMousedown">
    <div class="header-left">
      <ui-tooltip trigger="hover">
        <template #trigger>
          <a class="logo" :href="SPARKARC_GITHUB_URL" target="_blank" rel="noopener">
            <AppBrand :size="28" :alt="t('components.headerToolbar.projectHome')" />
          </a>
        </template>
        {{ t('components.headerToolbar.projectHome') }}
      </ui-tooltip>
      <ProjectSelector />
    </div>

    <div class="header-center">
      <UiButton quaternary @click="projectStore.createProject"
        ><FilePlus2 /><span>{{ t('components.projectSelector.newProject') }}</span></UiButton
      >
      <UiDropdown :options="fileOptions" @select="handleFileAction"
        ><UiButton quaternary
          ><FolderOpen /><span>{{ t('components.headerToolbar.file') }}</span></UiButton
        ></UiDropdown
      >
      <div v-if="editingStory" class="history-controls">
        <UiButton
          quaternary
          circle
          :disabled="!sceneStore.canUndo"
          :aria-label="t('components.headerToolbar.undo')"
          @click="sceneStore.undoStoryEdit()"
          ><Undo2
        /></UiButton>
        <UiButton
          quaternary
          circle
          :disabled="!sceneStore.canRedo"
          :aria-label="t('components.headerToolbar.redo')"
          @click="sceneStore.redoStoryEdit()"
          ><Redo2
        /></UiButton>
      </div>
      <input type="file" ref="importFileInput" @change="onFileChange" accept=".arc" style="display: none" />
      <input
        type="file"
        ref="importSparkInput"
        @change="onSparkFileChange"
        accept=".spark"
        style="display: none"
      />
    </div>

    <div class="header-right">
      <UiButton
        quaternary
        @click="quickPreview"
        :loading="previewing"
        :title="t('components.headerToolbar.quickPreviewTitle')"
        ><Play /><span>{{ t('components.headerToolbar.quickPreview') }}</span></UiButton
      >
      <UiButton type="primary" @click="$emit('open-version-manager')"
        ><Share2 /><span>{{ t('components.headerToolbar.publish') }}</span></UiButton
      >
      <UiDropdown :options="themeOptions" @select="handleThemeChange"
        ><UiButton quaternary class="theme-well" :aria-label="t('paper.theme')"
          ><i></i><component :is="currentThemeIcon" /></UiButton
      ></UiDropdown>
      <UiDropdown :options="localeOptions" @select="handleLocaleChange"
        ><UiButton quaternary circle :aria-label="t('settings.language.label')"><Languages /></UiButton
      ></UiDropdown>
      <UiButton
        quaternary
        circle
        :aria-label="t('components.headerToolbar.fullscreen')"
        @click="handleToggleFullscreen"
        ><component :is="isFullscreen ? Minimize2 : Maximize2"
      /></UiButton>
      <UiDropdown
        :options="[
          { key: 'guide', label: t('components.chatWelcome.quickStart') },
          { key: 'logout', label: t('components.headerToolbar.logout') },
        ]"
        @select="$event === 'guide' ? $emit('guide') : handleLogout()"
      >
        <UiButton class="account" secondary :title="username || t('components.headerToolbar.loading')">{{
          (username || '…').slice(0, 1)
        }}</UiButton>
      </UiDropdown>
      <WindowControls variant="header" />
    </div>
  </header>
</template>
<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, computed, h } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiButton, UiIcon, UiText, UiDropdown, UiTooltip } from '@/components/controls';
import {
  Archive,
  BrainCircuit,
  CloudDownload,
  CloudUpload,
  FilePlus2,
  FolderOpen,
  Laptop,
  LogOut,
  Maximize2,
  Minimize2,
  Moon,
  PaintBucket,
  Play,
  Redo2,
  Share2,
  Sun,
  Languages,
  Undo2,
} from '@lucide/vue';
import { useLocaleStore } from '@/components/stores/localeStore';
import type { AppLocale } from '@/i18n/types';
import bus from '@/eventBus';
import ProjectSelector from '../../user/ProjectSelector.vue';
import { useSceneStore } from '@/components/stores/sceneStore';
import { useProjectStore } from '@/components/stores/projectStore';
import { useFileStore } from '@/components/stores/fileStore';
import { useThemeStore } from '@/components/stores/themeStore';
import { uploadStory, logout as apiLogout, fetchWithAuth } from '@/services/api';
import {
  exportProjectToSQLite,
  exportProjectAsSpark,
  importProjectFromSpark,
} from '@/services/projectService';
import { useFullscreen } from '@/composables/useFullscreen';
import { useWindowControls } from '@/composables/useWindowControls';

import AppBrand from '@/components/share/AppBrand.vue';
import { SPARKARC_GITHUB_URL } from '@/config';
import {
  closeDeferredBrowserTab,
  navigateDeferredBrowserTab,
  openDeferredBrowserTab,
} from '@/utils/deferredBrowserTab';
import WindowControls from './WindowControls.vue';

const editingStory = computed(() => sceneStore.canUndo || sceneStore.canRedo || sceneStore.currentFilePath);
const { startDragging, isTauriDesktop: showWinControls } = useWindowControls();

/** 仅在空白区域触发窗口拖拽，按钮/输入等交互元素不触发 */
function onHeaderMousedown(e: MouseEvent) {
  if (!showWinControls.value || e.button !== 0) return;
  const target = e.target as HTMLElement;
  const tag = target.tagName.toLowerCase();
  const interactiveTags = ['button', 'input', 'select', 'textarea', 'a', 'svg', 'path'];
  if (
    interactiveTags.includes(tag) ||
    target.closest(
      'button, a, input, select, textarea, ' +
        '.ui-button, .ui-switch, .ui-dropdown, .ui-popover, .ui-tooltip, ' +
        '.win-controls, .dock-bar, .user-info, .logo',
    )
  ) {
    return;
  }
  void startDragging();
}

/** ── macOS Dock 放大推开效果（composable） ── */

const props = defineProps({
  username: { type: String, default: '' },
});

const { t } = useI18n();

const emit = defineEmits(['guide', 'open-settings', 'logout', 'open-version-manager']);
const previewing = ref(false);

const importFileInput = ref(null);
function triggerFileImport() {
  importFileInput.value?.click();
}
function onFileChange(e) {
  const file = e.target.files?.[0];
  if (!file) return;
  handleFileSelected(file);
  e.target.value = '';
}

const importSparkInput = ref(null);
function triggerSparkImport() {
  importSparkInput.value?.click();
}
function onSparkFileChange(e) {
  const file = e.target.files?.[0];
  if (!file) return;
  handleSparkImport(file);
  e.target.value = '';
}

// stores
const sceneStore = useSceneStore();
const projectStore = useProjectStore();
const fileStore = useFileStore();
const themeStore = useThemeStore();
const { isFullscreen, preferred, requestFullscreen, toggleFullscreen } = useFullscreen();

const fileOptions = computed(() => [
  {
    label: t('components.headerToolbar.importArc'),
    key: 'import',
    icon: () => h(UiIcon, null, { default: () => h(CloudDownload) }),
  },
  {
    label: t('components.headerToolbar.exportArc'),
    key: 'export_arc',
    icon: () => h(UiIcon, null, { default: () => h(CloudUpload) }),
  },
  {
    label: t('components.headerToolbar.absorbStoryMemory'),
    key: 'absorb_story_memory',
    disabled: !currentFilePath.value,
    icon: () => h(UiIcon, null, { default: () => h(BrainCircuit) }),
  },
  { type: 'divider', key: 'project-actions-divider' },
  {
    label: t('components.headerToolbar.exportProject'),
    key: 'export_project',
    icon: () => h(UiIcon, null, { default: () => h(Archive) }),
  },
  {
    label: t('components.headerToolbar.importProject'),
    key: 'import_project',
    icon: () => h(UiIcon, null, { default: () => h(PaintBucket) }),
  },
]);

function handleFileAction(key) {
  if (key === 'import') triggerFileImport();
  else if (key === 'export_arc') exportArc();
  else if (key === 'absorb_story_memory') absorbCurrentStoryMemory();
  else if (key === 'export_project') exportProjectSpark();
  else if (key === 'import_project') triggerSparkImport();
}

const exportingSpark = ref(false);

async function exportProjectSpark() {
  if (!projectStore.currentProject) {
    bus.emit('toast', { type: 'error', message: t('components.headerToolbar.selectProjectFirst') });
    return;
  }
  exportingSpark.value = true;
  try {
    await exportProjectAsSpark(projectStore.currentProject);
    bus.emit('toast', { type: 'success', message: t('components.headerToolbar.exportProjectSuccess') });
  } catch (e: unknown) {
    const errorMessage = e instanceof Error ? e.message : String(e || 'Unknown error');
    bus.emit('toast', {
      type: 'error',
      message: `${t('components.headerToolbar.exportProjectFailed')}: ${errorMessage}`,
    });
  } finally {
    exportingSpark.value = false;
  }
}

async function handleSparkImport(file: File) {
  try {
    const result = await importProjectFromSpark(file);
    const newProjectName = result.projectName || '';
    if (newProjectName) {
      await projectStore.loadProjects();
      projectStore.setCurrentProject(newProjectName);
    }
    bus.emit('toast', {
      type: 'success',
      message: t('components.headerToolbar.importProjectSuccess', { name: newProjectName }),
    });
    const importedStyle = result.importedStyle as { styleName?: string } | undefined;
    if (importedStyle?.styleName) {
      bus.emit('toast', {
        type: 'success',
        message: t('components.headerToolbar.importProjectStyleRestored', { name: importedStyle.styleName }),
      });
    }
    const warnings = Array.isArray(result.warnings) ? result.warnings : [];
    for (const warning of warnings) {
      bus.emit('toast', {
        type: 'warning',
        message: t('components.headerToolbar.importProjectWarning', { reason: String(warning) }),
      });
    }
  } catch (e: unknown) {
    const errorMessage = e instanceof Error ? e.message : String(e || 'Unknown error');
    bus.emit('toast', {
      type: 'error',
      message: `${t('components.headerToolbar.importProjectFailed')}: ${errorMessage}`,
    });
  }
}

const themeOptions = computed(() => [
  {
    label: t('components.headerToolbar.themeLight'),
    key: 'light',
    icon: () => h(UiIcon, null, { default: () => h(Sun) }),
  },
  {
    label: t('components.headerToolbar.themeDark'),
    key: 'dark',
    icon: () => h(UiIcon, null, { default: () => h(Moon) }),
  },
  {
    label: t('components.headerToolbar.themeSystem'),
    key: 'system',
    icon: () => h(UiIcon, null, { default: () => h(Laptop) }),
  },
]);

const handleThemeChange = (key) => {
  themeStore.setThemeMode(key);
};

const localeStore = useLocaleStore();

const localeOptions = computed(() => [
  { label: t('locale.zh-CN'), key: 'zh-CN' },
  { label: t('locale.en-US'), key: 'en-US' },
  { label: t('locale.ja-JP'), key: 'ja-JP' },
  { label: t('locale.ko-KR'), key: 'ko-KR' },
]);

const handleLocaleChange = (key: AppLocale) => {
  localeStore.setLocale(key);
};

const currentThemeIcon = computed(() => {
  switch (themeStore.themeMode) {
    case 'light':
      return Sun;
    case 'dark':
      return Moon;
    default:
      return Laptop;
  }
});

const currentFilePath = computed(() =>
  fileStore.selectedFile?.type === 'story' ? fileStore.selectedFile.path : null,
);

async function handleFileSelected(file) {
  try {
    const res = await uploadStory(projectStore.currentProject, file);
    // 刷新文件树并尝试加载上传的文件
    await fileStore.loadFileTree(projectStore.currentProject);
    const uploaded = res.filename;
    const path = typeof uploaded === 'string' ? uploaded : uploaded?.[0] || null;
    if (path) {
      const match = findFileByPath(fileStore.fileTree, path);
      if (match) {
        fileStore.selectedFile = match;
        await sceneStore.loadStory(match.path);
      }
    }
    bus.emit('toast', { type: 'success', message: t('components.headerToolbar.uploadSuccess') });
  } catch (e: unknown) {
    const errorMessage = e instanceof Error ? e.message : String(e || 'Unknown error');
    bus.emit('toast', {
      type: 'error',
      message: `${t('components.headerToolbar.uploadFailed')}: ${errorMessage}`,
    });
  }
}

function findFileByPath(tree, path) {
  for (const item of tree) {
    if (item.type === 'story' && item.path === path) return item;
    if (item.children) {
      const r = findFileByPath(item.children, path);
      if (r) return r;
    }
  }
  return null;
}

function exportArc() {
  // Import the serializer
  import('@/services/arcParser').then(({ serializeToArc }) => {
    const data = sceneStore.scriptData;
    const arcText = Array.isArray(data) ? serializeToArc(data) : String(data || '');
    const blob = new Blob([arcText], { type: 'text/plain; charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    // 优先使用选中文件的 name，退回到 path 的最后一段，再退回默认名
    let base =
      fileStore.selectedFile?.name ||
      (currentFilePath.value ? String(currentFilePath.value).split(/[\\/]/).pop() : '') ||
      'dialogue_script';
    // 清洗 Windows 非法字符
    base = base
      .replace(/[\\/:*?"<>|]/g, '_')
      .replace(/^\s+|\s+$/g, '')
      .replace(/^\.+|\.+$/g, '');
    // 移除原有扩展名并添加 .arc
    base = base.replace(/\.arc$/i, '');
    base += '.arc';
    a.download = base;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  });
}

function handleToggleFullscreen() {
  toggleFullscreen();
}

async function absorbCurrentStoryMemory() {
  if (!projectStore.currentProject || !currentFilePath.value) {
    bus.emit('toast', { type: 'info', message: t('components.headerToolbar.selectStoryFileFirst') });
    return;
  }
  try {
    await sceneStore.queueCurrentStoryMemory(currentFilePath.value);
    bus.emit('toast', { type: 'success', message: t('components.headerToolbar.absorbStoryMemoryQueued') });
  } catch (e: unknown) {
    const errorMessage = e instanceof Error ? e.message : String(e || 'Unknown error');
    bus.emit('toast', {
      type: 'error',
      message: `${t('components.headerToolbar.absorbStoryMemoryFailed')}: ${errorMessage}`,
    });
  }
}

async function quickPreview() {
  if (!projectStore.currentProject || previewing.value) {
    if (!projectStore.currentProject) {
      bus.emit('toast', { type: 'error', message: t('components.headerToolbar.selectProjectFirst') });
    }
    return;
  }

  const previewTab = openDeferredBrowserTab();
  const saved = await sceneStore.flushStorySave();
  if (!saved) {
    closeDeferredBrowserTab(previewTab);
    return;
  }

  previewing.value = true;
  try {
    const contentFormat =
      sceneStore.fileFormat === 'novel' || sceneStore.workspaceMode === 'novel' ? 'novel' : 'script';
    const res = await fetchWithAuth(`/api/versions/${projectStore.currentProject}/preview`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ contentFormat }),
    });

    if (!res.ok) {
      const body = await res.json().catch(() => ({}) as Record<string, unknown>);
      const errorMessage =
        typeof body.error === 'string'
          ? body.error
          : typeof body.message === 'string'
            ? body.message
            : t('components.headerToolbar.quickPreviewFailed');
      throw new Error(errorMessage);
    }

    const data = (await res.json()) as { version_id?: string };
    if (!data.version_id) {
      throw new Error(t('components.headerToolbar.quickPreviewFailed'));
    }

    navigateDeferredBrowserTab(previewTab, `#/play/v/${data.version_id}`);
    bus.emit('toast', { type: 'success', message: t('components.headerToolbar.quickPreviewStarted') });
  } catch (e: unknown) {
    closeDeferredBrowserTab(previewTab);
    const errorMessage =
      e instanceof Error ? e.message : String(e || t('components.headerToolbar.quickPreviewFailed'));
    bus.emit('toast', {
      type: 'error',
      message: `${t('components.headerToolbar.quickPreviewFailed')}: ${errorMessage}`,
    });
  } finally {
    previewing.value = false;
  }
}

async function handleLogout() {
  // 先重置 Pinia 状态，防止旧项目名残留导致新用户登录后被 watch immediate 捕获
  projectStore.resetForLogout();
  try {
    await apiLogout();
  } catch {}
  // 切换到应用内登录视图（SPA），由父组件处理
  emit('logout');
}

onMounted(() => {
  if (preferred.value && !document.fullscreenElement) {
    requestFullscreen();
  }
});

function openBlueprint() {
  bus.emit('open-blueprint');
}

const exporting = ref(false);

async function exportToSQLite() {
  if (!projectStore.currentProject) {
    bus.emit('toast', { type: 'error', message: t('components.headerToolbar.selectProjectFirst') });
    return;
  }

  exporting.value = true;
  try {
    const result = await exportProjectToSQLite(projectStore.currentProject, true);
    bus.emit('toast', {
      type: 'success',
      message: `${t('components.headerToolbar.exportSuccess')}: ${result.chapters}/${result.scenes}`,
      duration: 5000,
    });
    console.log('SQLite 数据库路径:', result.db_path);
  } catch (e: unknown) {
    const errorMessage = e instanceof Error ? e.message : String(e || 'Unknown error');
    bus.emit('toast', {
      type: 'error',
      message: `${t('components.headerToolbar.exportFailed')}: ${errorMessage}`,
    });
  } finally {
    exporting.value = false;
  }
}
</script>
<style scoped>
.app-header,
.header-left,
.header-center,
.header-right,
.history-controls {
  display: flex;
  align-items: center;
  gap: 4px;
  min-width: 0;
}
.app-header {
  min-height: 62px;
  flex: none;
  padding: 0 18px;
  gap: 14px;
  border-bottom: 1px solid var(--spark-border);
  background: var(--paper);
  z-index: 12;
}
.header-left {
  gap: 20px;
}
.header-right {
  margin-left: auto;
}
.logo {
  white-space: nowrap;
  font-size: 20px;
  display: flex;
}
.history-controls {
  border-left: 1px solid var(--spark-border);
  padding-left: 10px;
}
.header-center .ui-button,
.header-right .ui-button {
  padding-inline: 10px;
}
.account {
  border-radius: 50%;
  width: 32px;
  height: 32px;
}
@media (max-width: 1170px) {
  .app-header {
    gap: 6px;
    padding: 0 10px;
  }
  .header-left {
    gap: 8px;
  }
  .app-header .ui-button {
    padding-inline: 6px;
  }
  .header-center .ui-button span,
  .header-right .ui-button span {
    display: none;
  }
}
@media (max-width: 930px) {
  .app-header {
    overflow-x: auto;
  }
  .header-center,
  .header-right,
  .header-left {
    flex: none;
  }
}
.theme-well {
  display: flex;
  gap: 15px;
  margin-inline: 5px;
}
.theme-well i {
  display: block;
  width: 15px;
  height: 15px;
  border-radius: 50%;
  background: var(--wash);
  box-shadow:
    -10px 0 var(--spark-primary),
    10px 0 var(--ink);
  transition: rotate 0.42s var(--ease-paper);
}
.theme-well:hover i {
  rotate: -22deg;
}
@media (min-width: 1200px) {
  .logo {
    width: calc(clamp(181px, 14.6vw, 235px) - 38px);
    padding-left: 10px;
  }
  .header-right {
    gap: 9px;
  }
  .header-center {
    gap: 6px;
  }
}
</style>
