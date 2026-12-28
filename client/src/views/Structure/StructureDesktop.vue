<template>
  <div class="view-container">
    <div class="panel-header spark-desktop-header">
      <div class="spark-desktop-header__left">
        <div class="spark-desktop-header__title-row">
          <h2 class="spark-desktop-title">{{ t('views.structure.desktop.title') }}</h2>
          <OnboardingHelpButton scene-id="page-structure" />
          <AiSettingsPanel :visible="true" compact agent-name="agent_showrunner" />
          <span class="spark-desktop-subtitle">{{
            t(`views.structure.desktop.${workspaceMode}.subtitle`)
          }}</span>
        </div>
      </div>
      <div v-if="hasTree" class="spark-desktop-header__right">
        <ui-button :disabled="isLoading" size="small" secondary @click="openAutoWrite">
          <Sparkles /> {{ t(structureKey('startAutoWrite')) }}
        </ui-button>
        <ui-button :disabled="isLoading" size="small" secondary @click="goToScriptWriter">
          {{ t(structureKey('nextStep')) }} <ArrowRight />
        </ui-button>
      </div>
    </div>

    <main class="content-area" :class="{ fresh: !hasTree }">
      <GlobalLoading scope="outline" variant="card" />
      <section v-if="currentOutline" v-show="hasTree || outlineSaveState==='conflict' || outlineSaveState==='failed'" class="outline-panel">
        <OutlineEditor
          :key="projectStore.currentProject" @editing="outlineEditing=$event"
          ref="outlineEditorRef"
          :outline="currentOutline"
          :workspace-mode="workspaceMode"
          :flush-outline="flushOutline" :save-state="outlineSaveState" @retry="retryOutline"
          @stash="keepLocalOutline" :archiving="archivingCopy"
          @update:outline="handleOutlineUpdate"
          @save-history="handleSaveToHistory"
        />
      </section>
      <aside class="planning-panel">
        <FolioHeading
          v-if="!hasTree"
          class="outline-intro"
          scene="structure"
          :title="t('paper.structureTitle')"
          :hint="t('paper.structureHint')"
        />
        <nav class="paper-tabs">
          <button :aria-pressed="!historyVisible" @click="historyVisible = false">
            {{ t('views.structure.desktop.tabPlanning') }}
          </button>
          <button :aria-pressed="historyVisible" @click="historyVisible = true">
            <Clock :size="15" /> {{ t('views.structure.mobile.history') }}
          </button>
        </nav>
        <section v-show="!historyVisible" class="planning-section">
          <label for="outline-source">{{ t('views.synopsis.desktop.synopsisFull') }}</label>
          <ui-input
            id="outline-source"
            v-model:value="context"
            type="textarea"
            :autosize="{ minRows: 3, maxRows: hasTree ? 14 : 9 }"
            :placeholder="t('views.structure.mobile.synopsisPlaceholder')"
          />
          <button class="guidance-toggle" :aria-expanded="guidanceOpen" @click="guidanceOpen = !guidanceOpen">
            {{ t('views.structure.desktop.guidance') }}
            <span v-if="!guidance">{{ t('paper.optional') }}</span>
            <ChevronDown :size="16" />
          </button>
          <ui-input
            v-if="guidanceOpen"
            v-model:value="guidance"
            type="textarea"
            :autosize="{ minRows: 2, maxRows: 6 }"
            :aria-label="t('views.structure.desktop.guidance')"
            :placeholder="t('views.structure.mobile.guidancePlaceholder')"
          />
          <div class="generate-controls">
            <div class="length-control">
              <ui-select
                v-model:value="lengthType"
                :options="lengthOptions"
                size="small"
                class="ctrl-length"
              />
              <ui-tooltip trigger="hover" placement="top">
                <template #trigger>
                  <button
                    type="button"
                    class="length-help-button"
                    :aria-label="t('views.structure.lengthPresetTooltipLabel')"
                  >
                    <ui-icon :component="Info" size="14" />
                  </button>
                </template>
                <div class="length-help-text">{{ t('views.structure.lengthPresetTooltip') }}</div>
              </ui-tooltip>
            </div>
            <template v-if="lengthType === 'custom'">
              <ui-input-number v-model:value="chapterCount" :min="1" :max="50" size="small" class="ctrl-num">
                <template #prefix>{{
                  t(`views.structure.desktop.${workspaceMode}.groupCountPrefix`)
                }}</template>
              </ui-input-number>
              <ui-input-number v-model:value="sceneCount" :min="1" :max="30" size="small" class="ctrl-num">
                <template #prefix>{{
                  t(`views.structure.desktop.${workspaceMode}.unitPerGroupPrefix`)
                }}</template>
              </ui-input-number>
            </template>
            <ui-button
              type="primary"
              :loading="isLoading"
              :disabled="isLoading || (!context.trim() && !guidance.trim())"
              size="small"
              class="ctrl-btn"
              @click="handleGenerateOutlineClick"
            >
              <template #icon><ui-icon :component="Sparkles" /></template>
              {{
                hasTree
                  ? t('views.structure.desktop.regenerate')
                  : t('views.structure.mobile.generateOutline')
              }}
            </ui-button>
          </div>
          <ui-button
            v-if="!hasTree && currentOutline"
            class="by-hand"
            quaternary
            :disabled="isLoading"
            @click="outlineEditorRef?.addRootNode()"
          >
            <PenLine />{{
              t('components.outlineEditor.addFirstGroup', {
                label: t(
                  workspaceMode === 'novel'
                    ? 'components.outlineNode.typeGroupNovel'
                    : 'components.outlineNode.typeGroupScript',
                ),
              })
            }}
          </ui-button>
        </section>
        <div v-show="historyVisible" class="saved-outlines">
          <HistoryPanel
            ref="outlineHistoryRef"
            type="outline"
            :prepare-outline="()=>outlineEditorRef?.prepareHistory()??false"
            @restore="handleOutlineRestore"
          />
        </div>
      </aside>
    </main>
  </div>
</template>

<script setup lang="ts">
import FolioHeading from '@/components/share/FolioHeading.vue';
import { computed, ref, watch } from 'vue';
import { UiButton, UiIcon, UiInput, UiInputNumber, UiSelect, UiTooltip } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import GlobalLoading from '../../components/share/GlobalLoading.vue';
import { ArrowRight, Info, Sparkles, ChevronDown, Clock, PenLine } from '@lucide/vue';
import AiSettingsPanel from '../../components/lorebook/AiSettingsPanel.vue';
import OnboardingHelpButton from '../../onboarding/components/OnboardingHelpButton.vue';
import OutlineEditor from '../../components/dlg-editor/OutlineEditor.vue';
import HistoryPanel from '../../components/dlg-editor/HistoryPanel.vue';
import { useStructureLogic } from '../../composables/useStructureLogic';

const {
  context,
  guidance,
  isLoading,
  currentOutline,
  outlineEditing,
  outlineHistoryRef,
  chapterCount,
  sceneCount,
  lengthType,
  lengthOptions,
  handleGenerateOutline,
  handleOutlineUpdate,
  flushOutline, outlineSaveState, retryOutline, keepLocalOutline, archivingCopy,
  handleSaveToHistory,

  handleOutlineRestore,
  projectStore,
  workspaceMode,
} = useStructureLogic();

import { useRouter } from 'vue-router';
import { useViewStore } from '../../components/stores/viewStore';
const { t } = useI18n();
const router = useRouter();
const viewStore = useViewStore();
const outlineEditorRef = ref<InstanceType<typeof OutlineEditor>>();
const hasTree = computed(() => !!currentOutline.value?.nodes?.length);
const historyVisible = ref(false);
const guidanceOpen = ref(false);
watch(
  () => projectStore.currentProject,
  () => {
    guidanceOpen.value = false;
    historyVisible.value = false;
  },
);
watch(
  guidance,
  (value) => {
    if (value) guidanceOpen.value = true;
  },
  { immediate: true },
);

const structureKey = (variant: string) => `views.structure.desktop.${workspaceMode.value}.${variant}`;

function openAutoWrite() {
  outlineEditorRef.value?.openAutoWriteModal();
}

function handleGenerateOutlineClick() {
  void handleGenerateOutline();
}

function goToScriptWriter() {
  viewStore.setView('production');
  if (projectStore.currentProject) {
    router.push({
      path: `/project/${encodeURIComponent(projectStore.currentProject)}`,
      query: { view: 'production' },
    });
    return;
  }
  router.push('/');
}
</script>

<style scoped>
.view-container {
  height: 100%;
  width: 100%;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.spark-desktop-header__right,
.generate-controls,
.length-control,
.guidance-toggle,
.paper-tabs button {
  display: flex;
  gap: 8px;
  align-items: center;
}
.content-area {
  flex: 1;
  min-height: 0;
  display: grid;
  position: relative;
  grid-template-columns: minmax(0, 1fr) clamp(315px, 34%, 480px);
}
.outline-panel,
.planning-panel {
  min-height: 0;
  overflow: auto;
  min-width: 0;
}
.planning-panel {
  border-left: 1px solid var(--rule);
  padding: 18px 22px;
}
.content-area.fresh {
  display: flex;
  flex-direction: column;
  align-items: center;
  overflow: auto;
  padding: clamp(24px, 7vh, 78px) 5%;
}
.fresh .planning-panel {
  flex: none;
  width: min(100%, 800px);
  overflow: visible;
  border: 0;
  padding: 0;
}
.by-hand {
  justify-self: end;
}
.fresh .planning-panel {
  animation: paper-in 0.32s var(--ease-paper);
}
.paper-tabs {
  gap: 16px;
  margin-bottom: 20px;
  flex-wrap: wrap;
}
.paper-tabs button {
  padding: 5px 2px;
}
.planning-section {
  display: grid;
  gap: 10px;
  grid-template-columns: minmax(0, 1fr);
}
.planning-section label,
.guidance-toggle {
  font-size: 16px;
  color: var(--ink);
}
.planning-section :deep(textarea) {
  line-height: 1.9;
  padding: 10px 4px;
  font-size: 16px;
}
.guidance-toggle {
  justify-self: start;
  padding-block: 6px;
}
.guidance-toggle span {
  font-size: 13px;
  color: var(--spark-text-muted);
}
.guidance-toggle svg {
  transition: rotate 0.24s var(--ease-paper);
}
.guidance-toggle[aria-expanded='true'] svg {
  rotate: 180deg;
}
.guidance-toggle:hover,
.length-help-button:hover {
  color: var(--spark-primary);
}
.generate-controls {
  padding-top: 18px;
  border-top: 1px solid var(--rule);
  flex-wrap: wrap;
  gap: 12px;
}
.length-control {
  min-width: 0;
  max-width: 100%;
  flex: 1 1 230px;
}
.content-area:not(.fresh) .length-control {
  flex-basis:100%;
}
.ctrl-length :deep(.ui-select-trigger) {
  height:auto;
  min-height:36px;
}
.ctrl-length :deep(.ui-selection) {
  white-space:normal;
  padding-block:4px;
}
.ctrl-length {
  flex: 1;
  max-width: 390px;
  min-width: 0;
}
.length-help-button {
  flex: none;
  padding: 4px;
  color: var(--spark-text-muted);
}
.length-help-text {
  max-width: 280px;
}
.ctrl-num {
  flex: 1 1 130px;
  min-width: 120px;
}
.ctrl-btn {
  margin-left: auto;
}
.saved-outlines {
  min-height: 175px;
  height: clamp(210px, 45vh, 560px);
}
@media (max-width: 980px) {
  .content-area:not(.fresh) {
    display: block;
    overflow: auto;
  }
  .outline-panel {
    max-height: 64vh;
  }
  .planning-panel {
    border-left: 0;
  }
}
</style>
