<template>
  <div class="production-mobile">
    <GlobalLoading scope="production" />

    <ui-spin :show="loading" class="production-editor-state">
      <header class="workbench-context-bar">
        <div class="file-selector-row">
          <ui-select
            v-model:value="selectedFilePath"
            :options="groupedStoryOptions"
            :placeholder="t('views.production.mobile.selectStoryFile')"
            size="small"
            clearable
            @update:value="handleFileChange"
          />
          <div class="file-actions">
            <ui-button
              v-if="!isNovelMode"
              quaternary
              circle
              :disabled="!currentScene"
              :aria-label="t('views.production.mobile.sceneInfo')"
              @click="showSceneMetaDrawer = true"
            >
              <template #icon><ui-icon :component="SquarePen" /></template>
            </ui-button>
            <ui-dropdown
              trigger="click"
              :options="fileActions"
              :disabled="!projectId || creatingFile"
              @select="handleFileAction"
            >
              <ui-button
                quaternary
                circle
                :loading="creatingFile"
                :disabled="!projectId"
                :aria-label="t('manuscript.actions')"
              >
                <template #icon><ui-icon :component="Ellipsis" /></template>
              </ui-button>
            </ui-dropdown>
            <ManuscriptImport v-if="isNovelMode" ref="importDialog" :project="projectId || ''" dialog-only />
            <ChangeReview writer ref="reviewDialog" :project="projectId || ''" dialog-only />
            <NovelExport v-if="isNovelMode" :project="projectId" compact />
          </div>
        </div>
        <StorySaveStatus v-if="selectedFilePath" />
      </header>

      <div v-if="selectedFilePath" class="detail-content" :class="{ 'novel-detail-content': isNovelMode }">
        <DialogueTree v-if="workspaceMode === 'script'" />
        <NovelReader v-else :content="typeof sceneStore.scriptData === 'string' ? sceneStore.scriptData : ''" />
      </div>

      <WritingStart v-else-if="!loading" :create-story="() => handleFileAction(isNovelMode ? 'chapter' : 'scene')" />

      <div v-if="selectedFilePath" class="detail-bottom-actions" :class="{ novel: isNovelMode }">
        <ui-button v-if="!isNovelMode" quaternary @click="showNodeEditor = true" :disabled="!sceneStore.selectionType">
          <template #icon><ui-icon :component="Pencil" /></template>
          {{ t('views.production.mobile.editNode') }}
        </ui-button>
        <ui-button v-if="!isNovelMode" quaternary @click="showRuntimeTestDrawer = true" :disabled="!currentScene">
          <template #icon><ui-icon :component="RadioTower" /></template>
          {{ t('views.production.mobile.triggerTest') }}
        </ui-button>
        <ui-button type="primary" @click="showAiDrawer = true" :disabled="isNovelMode ? typeof sceneStore.scriptData !== 'string' : !currentScene">
          <template #icon><ui-icon :component="Sparkles" /></template>
          {{ t('nodeEditor.presentation.toolboxTitle') }}
        </ui-button>
      </div>
    </ui-spin>

    <!-- 场景信息编辑抽屉 -->
    <ui-drawer v-model:show="showSceneMetaDrawer" placement="bottom" height="80%">
      <ui-drawer-content closable>
        <template #header>{{ t('views.production.mobile.sceneInfo') }}</template>
        <div class="scene-meta-form" v-if="currentScene">
          <ui-tabs type="line" animated>
            <ui-tab-pane name="basic" :tab="t('views.production.mobile.tabBasic')">
              <div class="form-item">
                <label>{{ t('views.production.mobile.sceneName') }}</label>
                <SceneRename />
                <div style="display:flex;gap:16px;flex-wrap:wrap"><ArcObjectReferences /><ArcRecut /></div>
              </div>
              <div class="form-item">
                <label>{{ t('views.production.mobile.sceneIntro') }}</label>
                <MobileTextArea
                  :value="sceneStore.currentScene?.intro || ''"
                  @update:value="sceneStore.updateCurrentScene({ intro: $event })"
                  :title="t('views.production.mobile.sceneIntro')"
                  :placeholder="t('views.production.mobile.sceneIntro')"
                  customClass="intro-input"
                  :autosize="{ minRows: 3, maxRows: 10 }"
                />
              </div>
              <div class="form-item">
                <label>{{ t('views.production.mobile.sceneGuide') }}</label>
                <MobileTextArea
                  :value="sceneStore.currentScene?.guide || ''"
                  @update:value="sceneStore.updateCurrentScene({ guide: $event })"
                  :title="t('views.production.mobile.sceneGuide')"
                  :placeholder="t('views.production.mobile.sceneGuide')"
                  customClass="guide-input"
                  :autosize="{ minRows: 2, maxRows: 8 }"
                />
              </div>
              <div class="form-item">
                <label>{{ t('views.production.mobile.sceneThought') }}</label>
                <MobileTextArea
                  :value="sceneStore.currentScene?.thought || ''"
                  @update:value="sceneStore.updateCurrentScene({ thought: $event })"
                  :title="t('views.production.mobile.sceneThought')"
                  :placeholder="t('views.production.mobile.sceneThoughtPlaceholder')"
                  :autosize="{ minRows: 1, maxRows: 6 }"
                />
              </div>
            </ui-tab-pane>
            <ui-tab-pane name="logic" :tab="t('studio.rules')">
              <SceneBeats v-if="currentScene" :key="currentScene.__sid" :scene="currentScene" @change="sceneStore.updateCurrentScene" />
            </ui-tab-pane>
          </ui-tabs>
        </div>
      </ui-drawer-content>
    </ui-drawer>

    <!-- 触发测试抽屉：移动端只读，不编辑运行时参数 -->
    <ui-drawer v-model:show="showRuntimeTestDrawer" placement="bottom" height="58%">
      <ui-drawer-content closable>
        <template #header>{{ t('views.production.mobile.triggerTest') }}</template>
        <div class="runtime-test-body" v-if="currentScene">
          <div class="runtime-test-hero">
            <SparkTag :type="contentKindTagType(currentRuntimeSummary.kind)" size="small">
              {{ contentKindLabel(currentRuntimeSummary.kind) }}
            </SparkTag>
            <h3>{{ currentScene.scene || t('views.production.mobile.sceneDefaultName', { index: 1 }) }}</h3>
            <p>{{ runtimeTestHint }}</p>
          </div>

          <div class="runtime-test-grid">
            <div v-for="row in runtimeRows" :key="row.key" class="runtime-test-row">
              <span>{{ row.label }}</span>
              <strong>{{ row.value }}</strong>
            </div>
          </div>

          <ui-button
            block
            type="primary"
            secondary
            :disabled="!currentRuntimeSummary.triggerEvent"
            @click="copyRuntimeTriggerEvent"
          >
            <template #icon><ui-icon :component="Clipboard" /></template>
            {{ t('views.production.mobile.copyTriggerEvent') }}
          </ui-button>
        </div>
      </ui-drawer-content>
    </ui-drawer>

    <!-- AI 生成抽屉 -->
    <ui-drawer v-model:show="showAiDrawer" placement="bottom" height="80%">
      <ui-drawer-content closable>
        <template #header>{{ t('nodeEditor.presentation.toolboxTitle') }}</template>
        <AiPanel default-mode="multi-node" @located="showAiDrawer = false; showNodeEditor = true" />
      </ui-drawer-content>
    </ui-drawer>

    <!-- 移动端节点编辑器 -->
    <MobileNodeEditor v-model:show="showNodeEditor" />
  </div>
</template>

<script setup lang="ts">
import SceneBeats from '@/components/dlg-editor/SceneBeats.vue';
import SceneRename from '@/components/dlg-editor/SceneRename.vue';
import ArcObjectReferences from '@/components/dlg-editor/ArcObjectReferences.vue';
import ArcRecut from '@/components/dlg-editor/ArcRecut.vue';
import { ref, computed, h, onMounted, onUnmounted, inject, watch, type Ref } from 'vue';
import { UiIcon, UiSpin, UiButton, UiSelect, UiDrawer, UiDrawerContent, UiTabs, UiTabPane, UiDropdown, useMessage, type DropdownOption } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import WritingStart from '@/components/dlg-editor/WritingStart.vue';
import { Clipboard, FilePlus2, FolderPlus, Pencil, Ellipsis, RadioTower, Sparkles, SquarePen } from '@lucide/vue';
import { useSceneStore } from '../../components/stores/sceneStore';
import { useFileStore } from '../../components/stores/fileStore';
import { lastChapter } from '@/utils/novelResume';
import GlobalLoading from '../../components/share/GlobalLoading.vue';
import AiPanel from '../../components/dlg-editor/AiPanel.vue';
import DialogueTree from '../../components/dlg-editor/DialogueTree.vue';
import NovelReader from '../../components/dlg-editor/NovelReader.vue';
import StorySaveStatus from '@/components/dlg-editor/StorySaveStatus.vue';
import MobileNodeEditor from '../../components/dlg-editor/MobileNodeEditor.vue';
import SparkTag from '../../components/share/SparkTag.vue';
import MobileTextArea from '../../components/editors/mobile/MobileTextArea.vue';
import { useStoryFileOptions } from '../../composables/useStoryFileOptions';
import { getSceneRuntimeSummary, type SceneContentKind } from '../../utils/sceneContentRuntime';
import { storyTerminologyKey } from '../../utils/storyTerminology';
import ChangeReview from '../../components/dlg-editor/ChangeReview.vue';
import ManuscriptImport from '../../components/dlg-editor/ManuscriptImport.vue';
import NovelExport from '../../components/dlg-editor/NovelExport.vue';
import bus from '../../eventBus';

const { t } = useI18n();
const message = useMessage();

type SparkTagType = 'primary' | 'info' | 'success' | 'warning' | 'danger' | 'error' | 'default';

type SelectOption = {
  label: string;
  value: string;
};

const sceneStore = useSceneStore();
const fileStore = useFileStore();
const projectId = inject<Ref<string | null>>('projectId', ref<string | null>(null));

const loading = ref(false);
const showSceneMetaDrawer = ref(false);
const showRuntimeTestDrawer = ref(false);
const showAiDrawer = ref(false);
const showNodeEditor = ref(false);
const selectedFilePath = ref('');


const currentScene = computed(() => sceneStore.currentScene);
const workspaceMode = computed(() => sceneStore.workspaceMode || 'script');
const isNovelMode = computed(() => workspaceMode.value === 'novel');
const creatingFile = ref(false);
const importDialog = ref<InstanceType<typeof ManuscriptImport>>();
const reviewDialog = ref<InstanceType<typeof ChangeReview>>();
const fileActions = computed<DropdownOption[]>(() => {
  const review = { key: 'review', label: t('reviewDesk.title') };
  if (isNovelMode.value) {
    return [{
      key: 'chapter',
      label: t(storyTerminologyKey(workspaceMode.value, 'story', 'create')),
      icon: () => h(UiIcon, null, { default: () => h(FilePlus2) }),
    }, { key: 'import', label: t('manuscript.open') }, review];
  }
  return [
    {
      key: 'scene',
      label: t(storyTerminologyKey(workspaceMode.value, 'story', 'create')),
      icon: () => h(UiIcon, null, { default: () => h(FilePlus2) }),
    },
    {
      key: 'chapter',
      label: t(storyTerminologyKey(workspaceMode.value, 'folder', 'create')),
      icon: () => h(UiIcon, null, { default: () => h(FolderPlus) }),
    },
    review,
  ];
});


const { flatOptions: flatStoryOptions, groupedOptions } = useStoryFileOptions(
  () => t('views.production.mobile.rootFiles')
);

const storyOptions = computed<SelectOption[]>(() => flatStoryOptions.value);

const groupedStoryOptions = computed(() => groupedOptions.value);

const currentRuntimeSummary = computed(() => getSceneRuntimeSummary(currentScene.value));

const runtimeTestHint = computed(() => {
  const kind = currentRuntimeSummary.value.kind;
  if (kind === 'system') return t('views.production.mobile.runtimeHintSystem');
  if (kind === 'panel') return t('views.production.mobile.runtimeHintPanel');
  if (kind === 'side') return t('views.production.mobile.runtimeHintSide');
  return t('views.production.mobile.runtimeHintMainline');
});

const runtimeRows = computed(() => {
  const summary = currentRuntimeSummary.value;
  return [
    { key: 'kind', label: t('views.production.mobile.runtimeKind'), value: contentKindLabel(summary.kind) },
    { key: 'visibility', label: t('views.production.mobile.runtimeVisibility'), value: summary.hidden ? t('views.production.mobile.runtimeHidden') : t('views.production.mobile.runtimeVisible') },
    { key: 'trigger', label: t('views.production.mobile.triggerEvent'), value: summary.triggerEvent || t('views.production.mobile.runtimeEmpty') },
    { key: 'priority', label: t('views.production.mobile.priority'), value: String(summary.priority) },
    { key: 'button', label: t('views.production.mobile.buttonText'), value: summary.buttonText || t('views.production.mobile.runtimeEmpty') },
    { key: 'once', label: t('views.production.mobile.onceKey'), value: summary.onceKey || t('views.production.mobile.runtimeEmpty') },
    { key: 'conditions', label: t('views.production.mobile.conditions'), value: t('views.production.mobile.runtimeCount', { count: summary.conditionCount }) },
    { key: 'effects', label: t('views.production.mobile.effects'), value: t('views.production.mobile.runtimeCount', { count: summary.effectCount }) },
  ];
});

function contentKindLabel(kind: SceneContentKind) {
  return t(`nodeEditor.sceneRuntime.kind.${kind}.label`);
}

function contentKindTagType(kind: SceneContentKind): SparkTagType {
  if (kind === 'mainline') return 'success';
  if (kind === 'side') return 'warning';
  if (kind === 'panel') return 'primary';
  return 'danger';
}

async function copyRuntimeTriggerEvent() {
  const value = currentRuntimeSummary.value.triggerEvent;
  if (!value) return;
  try {
    await navigator.clipboard.writeText(value);
    message.success(t('views.production.mobile.copyTriggerEventSuccess'));
  } catch {
    message.error(t('views.production.mobile.copyTriggerEventFailed'));
  }
}


async function loadFiles() {
  if (!projectId.value) return;
  loading.value = true;
  try {
    await fileStore.loadFileTree(projectId.value, workspaceMode.value);
  } finally {
    loading.value = false;
  }
}

async function handleFileChange(val: string | null) {
  if (!val || !projectId.value) return;
  await fileStore.setCurrentFile(projectId.value, val);
  if (fileStore.selectedFile?.path === val) selectedFilePath.value = val;
}

function currentParentDir() {
  const path = selectedFilePath.value || fileStore.selectedFile?.path || '';
  const parts = String(path).split('/');
  parts.pop();
  return parts.join('/');
}

async function handleFileAction(key: string | number) {
  if (!projectId.value || creatingFile.value) return;
  if (key === 'review') return reviewDialog.value?.open();
  if (key === 'import') return importDialog.value?.open();
  if (key !== 'chapter' && key !== 'scene') return;
  creatingFile.value = true;
  try {
    const isChapterFolder = key === 'chapter' && !isNovelMode.value;
    const type = isChapterFolder ? 'folder' : 'story';
    const parentDir = isChapterFolder ? '' : currentParentDir();
    const nodeType = isChapterFolder ? 'folder' : 'story';
    const title = t(storyTerminologyKey(workspaceMode.value, nodeType, 'promptTitle'));
    const promptMessage = t(storyTerminologyKey(workspaceMode.value, nodeType, 'promptMessage'));
    const createdPath = await fileStore.createFile(type, parentDir, { title, message: promptMessage });
    if (createdPath && type === 'story') {
      await fileStore.setCurrentFile(projectId.value, createdPath, true);
    }
  } finally {
    creatingFile.value = false;
  }
}

async function openConfirmedChapter() {
  const project = projectId.value;
  const tree = fileStore.confirmedTree;
  if (!project || tree?.project !== project || tree.format !== (isNovelMode.value ? 'novel' : 'arc')) return;
  if (fileStore.selectedFile?.type === 'story') {
    selectedFilePath.value = fileStore.selectedFile.path;
    return;
  }
  const recent = isNovelMode.value && fileStore.resumeChapter(project);
  const written = isNovelMode.value && fileStore.resumeChapter(project, 'written');
  // 查资料和写正文停在不同章时，让作者选择，保留已有的打开状态。
  if (written && recent && written.path !== recent.path) return;
  const target = written || recent;
  if (target) {
    await fileStore.setCurrentFile(project, target.path, true);
  } else if ((!isNovelMode.value || !lastChapter(project)) && storyOptions.value[0]?.value) {
    await handleFileChange(storyOptions.value[0].value);
  }
}

onMounted(async () => {
  bus.emit('mobile-flow-immersive', true);
  await loadFiles();
});

watch([projectId, workspaceMode], async () => {
  selectedFilePath.value = '';
  await loadFiles();
});
watch(() => fileStore.confirmedTree, (tree) => {
  if (tree && !creatingFile.value && !selectedFilePath.value) void openConfirmedChapter();
});
watch(() => fileStore.selectedFile?.path, (val) => {
  selectedFilePath.value = val || '';
});

onUnmounted(() => {
  // 组件卸载时务必复位，防止离开创作页后导航仍处于隐藏态
  bus.emit('mobile-flow-immersive', false);
});
</script>

<style scoped>
.production-mobile {
  position: relative;
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  overflow: hidden;
}

.production-editor-state {
  flex: 1;
  min-height: 0;
}

.production-editor-state :deep(.ui-spin-container),
.production-editor-state :deep(.ui-spin-content) {
  height: 100%;
  min-height: 0;
}

.production-editor-state :deep(.ui-spin-content) {
  display: flex;
  flex-direction: column;
}

.workbench-context-bar {
  flex: 0 0 auto;
  display: flex;
  flex-direction: column;
  padding: calc(var(--sat, env(safe-area-inset-top, 0px)) + 2px) 2px 8px;
  border-bottom: 1px solid var(--spark-border);
}

.file-selector-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  gap: 6px;
}

.file-actions {
  display: flex;
  align-items: center;
  gap: 2px;
}

/* 空状态 */
.detail-content {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  margin-top: 8px;
  border: 1px solid var(--spark-border);
  border-radius: 6px;
  background: var(--spark-panel-bg);
  padding: 8px;
}

.detail-bottom-actions.novel { grid-template-columns: 1fr; }
.detail-bottom-actions {
  flex: 0 0 auto;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  padding: 8px 0 calc(var(--sab, 0px) + 2px);
  border-top: 1px solid var(--spark-border);
}

.detail-content.novel-detail-content {
  overflow: hidden;
}

.detail-bottom-actions :deep(.ui-button) {
  min-width: 0;
}

.detail-bottom-actions :deep(.ui-button__content) {
  min-width: 0;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

/* 场景信息表单 */
.scene-meta-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.form-item label {
  display: block;
  font-size: var(--spark-fs-base);
  font-weight: 600;
  color: var(--spark-text-muted);
  margin-bottom: 8px;
}

.runtime-test-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.runtime-test-hero {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px;
  border: 1px solid var(--spark-border);
  border-radius: 8px;
  background: color-mix(in srgb, var(--spark-panel-bg) 92%, var(--spark-primary) 8%);
}

.runtime-test-hero h3 {
  margin: 0;
  font-size: var(--spark-fs-lg);
  font-weight: 650;
  color: var(--spark-text);
}

.runtime-test-hero p {
  margin: 0;
  font-size: var(--spark-fs-xs);
  line-height: 1.45;
  color: var(--spark-text-muted);
}

.runtime-test-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.runtime-test-row {
  min-width: 0;
  padding: 9px 10px;
  border: 1px solid color-mix(in srgb, var(--spark-border) 82%, transparent);
  border-radius: 8px;
  background: color-mix(in srgb, var(--spark-bg) 36%, transparent);
}

.runtime-test-row span,
.runtime-test-row strong {
  display: block;
  min-width: 0;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.runtime-test-row span {
  font-size: var(--spark-fs-3xs);
  color: var(--spark-text-muted);
}

.runtime-test-row strong {
  margin-top: 3px;
  font-size: var(--spark-fs-xs);
  font-weight: 650;
  color: var(--spark-text);
}

</style>
