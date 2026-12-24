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
            <ChangeReview ref="reviewDialog" :project="projectId || ''" dialog-only />
            <NovelExport v-if="isNovelMode" :project="projectId" compact />
          </div>
        </div>
        <StorySaveStatus v-if="selectedFilePath" />
      </header>

      <div v-if="selectedFilePath" class="detail-content" :class="{ 'novel-detail-content': isNovelMode }">
        <DialogueTree v-if="workspaceMode === 'script'" />
        <NovelReader v-else :content="typeof sceneStore.scriptData === 'string' ? sceneStore.scriptData : ''" />
      </div>

      <MobileEmptyState
        v-else-if="!loading"
        fill
        :icon="isNovelMode ? BookOpen : Clapperboard"
        :title="t('views.production.mobile.selectOrCreateFile')"
      />

      <div v-if="!isNovelMode && selectedFilePath" class="detail-bottom-actions">
        <ui-button quaternary @click="showNodeEditor = true" :disabled="!sceneStore.selectionType">
          <template #icon><ui-icon :component="Pencil" /></template>
          {{ t('views.production.mobile.editNode') }}
        </ui-button>
        <ui-button quaternary @click="showRuntimeTestDrawer = true" :disabled="!currentScene">
          <template #icon><ui-icon :component="RadioTower" /></template>
          {{ t('views.production.mobile.triggerTest') }}
        </ui-button>
        <ui-button type="primary" @click="showAiDrawer = true" :disabled="!currentScene">
          <template #icon><ui-icon :component="Sparkles" /></template>
          {{ t('views.production.mobile.sceneGeneration') }}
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
                  v-model:value="sceneIntro"
                  :title="t('views.production.mobile.sceneIntro')"
                  :placeholder="t('views.production.mobile.sceneIntro')"
                  customClass="intro-input"
                  :autosize="{ minRows: 3, maxRows: 10 }"
                />
              </div>
              <div class="form-item">
                <label>{{ t('views.production.mobile.sceneGuide') }}</label>
                <MobileTextArea
                  v-model:value="sceneGuide"
                  :title="t('views.production.mobile.sceneGuide')"
                  :placeholder="t('views.production.mobile.sceneGuide')"
                  customClass="guide-input"
                  :autosize="{ minRows: 2, maxRows: 8 }"
                />
              </div>
              <div class="form-item">
                <label>{{ t('views.production.mobile.sceneThought') }}</label>
                <MobileTextArea
                  v-model:value="sceneThought"
                  :title="t('views.production.mobile.sceneThought')"
                  :placeholder="t('views.production.mobile.sceneThoughtPlaceholder')"
                  :autosize="{ minRows: 1, maxRows: 6 }"
                />
              </div>
            </ui-tab-pane>
            <ui-tab-pane v-if="showRuntimeFields" name="advanced" :tab="t('views.production.mobile.tabAdvanced')">
              <div class="form-item">
                <label>{{ t('views.production.mobile.buttonText') }}</label>
                <ui-input v-model:value="sceneButtonText" :placeholder="t('views.production.mobile.buttonTextPlaceholder')" clearable />
              </div>
              <div class="form-item">
                <label>{{ t('views.production.mobile.triggerEvent') }}</label>
                <ui-input v-model:value="sceneTriggerEvent" :placeholder="t('views.production.mobile.triggerEventPlaceholder')" clearable />
              </div>
              <div class="form-item">
                <label>{{ t('views.production.mobile.priority') }}</label>
                <ui-input-number v-model:value="scenePriority" :show-button="true" style="width: 100%" />
              </div>
              <div class="form-item">
                <label>{{ t('views.production.mobile.onceKey') }}</label>
                <ui-input v-model:value="sceneOnceKey" :placeholder="t('views.production.mobile.onceKeyPlaceholder')" clearable />
              </div>
              <div class="form-item inline">
                <label>{{ t('views.production.mobile.hiddenScene') }}</label>
                <ui-switch v-model:value="sceneHidden" />
              </div>
            </ui-tab-pane>
            <ui-tab-pane v-if="showRuntimeFields" name="logic" :tab="t('views.production.mobile.tabLogic')">
              <div class="form-item">
                <label>{{ t('views.production.mobile.conditions') }}</label>
                <ConditionsEditor v-model:model-value="sceneConditions" style="width: 100%" />
              </div>
              <div class="form-item">
                <label>{{ t('views.production.mobile.effects') }}</label>
                <EffectsEditor v-model:model-value="sceneEffects" style="width: 100%" />
              </div>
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
        <template #header>{{ t('views.production.mobile.sceneGeneration') }}</template>
        <div class="ai-drawer-body">
          <AiPanel
            default-mode="multi-node"
          />
        </div>
      </ui-drawer-content>
    </ui-drawer>

    <!-- 移动端节点编辑器 -->
    <MobileNodeEditor v-model:show="showNodeEditor" />
  </div>
</template>

<script setup lang="ts">
import SceneRename from '@/components/dlg-editor/SceneRename.vue';
import ArcObjectReferences from '@/components/dlg-editor/ArcObjectReferences.vue';
import ArcRecut from '@/components/dlg-editor/ArcRecut.vue';
import { ref, computed, h, onMounted, onUnmounted, inject, watch, type Ref } from 'vue';
import { UiIcon, UiSpin, UiButton, UiInput, UiInputNumber, UiSelect, UiDrawer, UiDrawerContent, UiTabs, UiTabPane, UiSwitch, UiDropdown, useMessage, type DropdownOption } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import MobileEmptyState from '../../components/layouts/mobile/MobileEmptyState.vue';
import { BookOpen, Clapperboard, Clipboard, FilePlus2, FolderPlus, Pencil, Ellipsis, RadioTower, Sparkles, SquarePen } from '@lucide/vue';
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
import ConditionsEditor from '../../components/dlg-editor/ConditionsEditor.vue';
import EffectsEditor from '../../components/dlg-editor/EffectsEditor.vue';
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
const showRuntimeFields = false;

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

const sceneIntro = ref('');
const sceneGuide = ref('');
const sceneThought = ref('');
const sceneButtonText = ref('');
const sceneTriggerEvent = ref('');
const scenePriority = ref(0);
const sceneOnceKey = ref('');
const sceneHidden = ref(false);
const sceneConditions = ref<any>(null);
const sceneEffects = ref<any>(null);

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
      await fileStore.setCurrentFile(projectId.value, createdPath);
      selectedFilePath.value = createdPath;
      hydrateSceneForm();
    }
  } finally {
    creatingFile.value = false;
  }
}

function hydrateSceneForm() {
  if (!currentScene.value) {
    sceneIntro.value = '';
    sceneGuide.value = '';
    sceneThought.value = '';
    sceneButtonText.value = '';
    sceneTriggerEvent.value = '';
    scenePriority.value = 0;
    sceneOnceKey.value = '';
    sceneHidden.value = false;
    sceneConditions.value = null;
    sceneEffects.value = null;
    return;
  }
  sceneIntro.value = currentScene.value.intro || '';
  sceneGuide.value = currentScene.value.guide || '';
  sceneThought.value = currentScene.value.thought || '';
  sceneButtonText.value = typeof currentScene.value.button_text === 'string' ? currentScene.value.button_text : '';
  sceneTriggerEvent.value = typeof currentScene.value.trigger_event === 'string' ? currentScene.value.trigger_event : '';
  scenePriority.value = Number.isFinite(Number(currentScene.value.priority)) ? Number(currentScene.value.priority) : 0;
  sceneOnceKey.value = typeof currentScene.value.once_key === 'string' ? currentScene.value.once_key : '';
  sceneHidden.value = !!currentScene.value.hiden;
  sceneConditions.value = (currentScene.value.conditions != null && typeof currentScene.value.conditions === 'object') ? currentScene.value.conditions : null;
  sceneEffects.value = (currentScene.value.effects != null) ? currentScene.value.effects : null;
}

function syncSceneMeta() {
  if (!currentScene.value) return;
  sceneStore.updateCurrentScene({
    intro: sceneIntro.value,
    guide: sceneGuide.value,
    thought: sceneThought.value,
    button_text: sceneButtonText.value.trim() || undefined,
    trigger_event: sceneTriggerEvent.value.trim() || undefined,
    priority: Number.isFinite(Number(scenePriority.value)) ? Number(scenePriority.value) : 0,
    once_key: sceneOnceKey.value.trim() || undefined,
    hiden: !!sceneHidden.value,
    conditions: sceneConditions.value,
    effects: sceneEffects.value,
  });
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
  if (recent) {
    await fileStore.setCurrentFile(project, recent.path, true);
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
  if (tree && !selectedFilePath.value) void openConfirmedChapter();
});
watch(() => fileStore.selectedFile?.path, (val) => {
  selectedFilePath.value = val || '';
});

watch(currentScene, () => {
  hydrateSceneForm();
});

watch(
  [sceneIntro, sceneGuide, sceneThought, sceneButtonText, sceneTriggerEvent, scenePriority, sceneOnceKey, sceneHidden, sceneConditions, sceneEffects],
  () => {
    if (showSceneMetaDrawer.value) syncSceneMeta();
  },
  { deep: true },
);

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

/* AI 抽屉 */
.ai-drawer-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

</style>
