<template>
  <div class="structure-mobile-flow" style="position: relative;">
    <GlobalLoading scope="outline" variant="card" />
    <FolioHeading v-if="!hasTree" scene="structure" :title="t('paper.structureTitle')" :hint="t('paper.structureHint')" />
    <section v-if="currentOutline" v-show="hasTree || outlineSaveState==='conflict' || outlineSaveState==='failed'" class="mobile-tree">
      <OutlineEditor ref="editor" :outline="currentOutline" :workspace-mode="workspaceMode"
        :key="projectStore.currentProject" @editing="outlineEditing=$event"
        :flush-outline="flushOutline" :save-state="outlineSaveState" @retry="retryOutline"
          @stash="keepLocalOutline" :archiving="archivingCopy"
        @update:outline="handleOutlineUpdate" @save-history="handleSaveToHistory"/>
    </section>
    <div v-if="hasTree" class="m-action-bar">
      <ui-button secondary @click="openAutoWrite">
        <template #icon><ui-icon :component="ArrowRight" /></template>
        {{ t(structureKey('startAutoWrite')) }}
      </ui-button>
    </div>
    <details :open="!hasTree" class="planning">
      <summary>{{ t('views.structure.mobile.outlinePlanning') }}</summary>
      <div class="flow-section">
        <MobileTextArea
          v-model:value="context"
          :autosize="{ minRows: 2, maxRows: 10 }"
          customClass="context-input"
          :title="t('views.structure.mobile.storyBackground')"
          :placeholder="t('views.structure.mobile.storyBackgroundPlaceholder')"
        />

        <MobileTextArea
          v-model:value="guidance"
          :autosize="{ minRows: 2, maxRows: 5 }"
          customClass="guidance-input"
          :title="t('views.structure.mobile.developmentGuidance')"
          :placeholder="t('views.structure.mobile.guidancePlaceholder')"
        />
      </div>

      <!-- 故事分组数量 + 生成；chapterCount/sceneCount 是历史兼容字段，界面按模式显示正式术语。 -->
      <div class="flow-section control-section">
        <div class="length-preset-group">
          <div class="setting-label-row">
            <span class="setting-label">{{ t('views.structure.mobile.lengthPreset') }}</span>
            <ui-tooltip trigger="click" placement="top">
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
          <div class="preset-grid">
            <button
              v-for="option in mobileLengthOptions"
              :key="option.value"
              type="button"
              class="preset-chip"
              :aria-pressed="lengthType === option.value"
              :class="{ 'is-active': lengthType === option.value }"
              @click="lengthType = option.value"
            >
              <span class="preset-chip-label">{{ option.label }}</span>
            </button>
          </div>
          <p class="preset-description">{{ activeMobileLengthOption.description }}</p>
        </div>

        <div class="custom-setting-grid" v-if="lengthType === 'custom'">
          <label class="custom-setting-card">
            <span class="custom-setting-label">{{ t(`views.structure.mobile.${workspaceMode}.plannedGroupCount`) }}</span>
            <ui-input-number v-model:value="chapterCount" :min="1" :max="50" size="small" class="compact-number-input" />
          </label>
          <label class="custom-setting-card">
            <span class="custom-setting-label">{{ t(`views.structure.mobile.${workspaceMode}.unitsPerGroup`) }}</span>
            <ui-input-number v-model:value="sceneCount" :min="1" :max="30" size="small" class="compact-number-input" />
          </label>
        </div>

        <div class="m-action-bar">
          <ui-button type="primary" :loading="isLoading" :disabled="!context?.trim() && !guidance?.trim()" @click="handleGenerateOutlineClick">
            <template #icon><ui-icon :component="Sparkles" /></template>
            {{ t('views.structure.mobile.generateOutline') }}
          </ui-button>
        </div>
      </div>
      <ui-button v-if="!hasTree && currentOutline" quaternary :disabled="isLoading" @click="editor?.addRootNode()">
        {{ t('components.outlineEditor.addFirstGroup',{label:t(workspaceMode==='novel'
          ? 'components.outlineNode.typeGroupNovel':'components.outlineNode.typeGroupScript')}) }}
      </ui-button>
    </details>

    <!-- 历史入口 -->
    <button type="button" class="history-hint" @click="showHistory = true">
      <ui-icon :component="Clock" size="16" />
      <span>{{ t('views.structure.mobile.history') }}</span>
      <ui-icon :component="ChevronRight" size="16" />
    </button>

    <!-- 历史抽屉 -->
    <ui-drawer v-model:show="showHistory" placement="bottom" height="70%">
      <ui-drawer-content :title="t('views.structure.mobile.history')" closable>
        <HistoryPanel 
          ref="outlineHistoryRef"
          type="outline" 
          :show-header="false"
          :prepare-outline="()=>editor?.prepareHistory()??false"
          @restore="handleOutlineRestore"
        />
      </ui-drawer-content>
    </ui-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue';
import { UiButton, UiIcon, UiInputNumber, UiDrawer, UiDrawerContent, UiTooltip } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import OutlineEditor from '@/components/dlg-editor/OutlineEditor.vue';
import GlobalLoading from '../../components/share/GlobalLoading.vue';
import MobileTextArea from '../../components/editors/mobile/MobileTextArea.vue';
import FolioHeading from '@/components/share/FolioHeading.vue';
import { ArrowRight, ChevronRight, Clock, Info, Sparkles } from '@lucide/vue';
import HistoryPanel from '../../components/dlg-editor/HistoryPanel.vue';
import { useStructureLogic } from '../../composables/useStructureLogic';


const { t } = useI18n();

const editor=ref<InstanceType<typeof OutlineEditor>>();
const showHistory = ref(false);

const {
  context,
  guidance,
  isLoading,
  currentOutline,
  projectStore,outlineEditing,
  handleOutlineUpdate,
  flushOutline, outlineSaveState, retryOutline, keepLocalOutline, archivingCopy,
  handleSaveToHistory,
  outlineHistoryRef,
  chapterCount,
  sceneCount,
  lengthType,
  handleGenerateOutline,

  handleOutlineRestore,
  workspaceMode,
} = useStructureLogic();

const hasTree=computed(()=>!!currentOutline.value?.nodes?.length);

const structureKey = (variant: string) => `views.structure.mobile.${workspaceMode.value}.${variant}`;

const mobileLengthOptions = computed(() => [
  {
    value: 'short',
    label: t('views.structure.mobile.lengthPresetOptions.short'),
    description: t(structureKey('lengthPresetDescriptions.short')),
  },
  {
    value: 'medium',
    label: t('views.structure.mobile.lengthPresetOptions.medium'),
    description: t(structureKey('lengthPresetDescriptions.medium')),
  },
  {
    value: 'long',
    label: t('views.structure.mobile.lengthPresetOptions.long'),
    description: t(structureKey('lengthPresetDescriptions.long')),
  },
  {
    value: 'unlimited',
    label: t('views.structure.mobile.lengthPresetOptions.unlimited'),
    description: t(structureKey('lengthPresetDescriptions.unlimited')),
  },
  {
    value: 'custom',
    label: t('views.structure.mobile.lengthPresetOptions.custom'),
    description: t(structureKey('lengthPresetDescriptions.custom')),
  },
]);

const activeMobileLengthOption = computed(() => {
  return mobileLengthOptions.value.find((option) => option.value === lengthType.value) || mobileLengthOptions.value[0];
});

function handleGenerateOutlineClick() {
  void handleGenerateOutline();
}

function openAutoWrite() {
  editor.value?.openAutoWriteModal();
}
</script>

<style scoped>
.structure-mobile-flow {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding:0 10px 20px;
}

.flow-section {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.mobile-tree {min-width:0;height:clamp(320px,68dvh,780px);flex-shrink:0}
.planning summary {cursor:pointer;color:var(--action-ink);padding:10px 0}
.planning[open] summary {margin-bottom:6px}

.control-section {
  gap: 10px;
  padding-block: 12px;
  border-top: 1px solid var(--rule);
}

.length-preset-group {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.preset-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 6px;
}

.preset-chip {
  min-width: 0;
  min-height: 40px;
  padding: 5px 6px;
  border: 1px solid color-mix(in srgb, var(--spark-border), transparent 18%);
  border-radius: 999px;
  background: color-mix(in srgb, var(--spark-panel-bg), var(--spark-bg) 45%);
  color: var(--spark-text-muted);
  display: flex;
  align-items: center;
  justify-content: center;
  text-align: center;
  transition: border-color 0.18s ease, background 0.18s ease, color 0.18s ease, box-shadow 0.18s ease;
}

.preset-chip.is-active {
  border-color: color-mix(in srgb, var(--spark-primary), transparent 20%);
  background: var(--action-paper);
  color: var(--spark-primary);
  box-shadow: none;
}

.preset-chip-label {
  font-size: var(--spark-fs-xs);
  font-weight: 600;
  line-height: 1.15;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.setting-label {
  font-size: var(--spark-fs-sm);
  font-weight: 600;
  color: var(--spark-text);
}

.setting-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

/* 扩展点击热区到 44px，视觉尺寸不变 */
.length-help-button::after {
  content: '';
  position: absolute;
  inset: -11px;
}

.length-help-button {
  width: 22px;
  height: 22px;
  position: relative;
  flex: 0 0 22px;
  padding: 0;
  border: 1px solid var(--spark-border);
  border-radius: 50%;
  background: var(--spark-panel-bg);
  color: var(--spark-text-muted);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: color 0.18s ease, border-color 0.18s ease, background 0.18s ease;
}

.length-help-button:active {
  color: var(--spark-primary);
  border-color: color-mix(in srgb, var(--spark-primary), transparent 35%);
  background: color-mix(in srgb, var(--spark-panel-bg), var(--spark-primary) 8%);
}

.length-help-text {
  max-width: min(280px, 72vw);
  line-height: 1.5;
}

.preset-description {
  margin: 0;
  font-size: var(--spark-fs-xs);
  line-height: 1.35;
  color: var(--spark-text-muted);
}

.custom-setting-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.custom-setting-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  padding: 10px 12px;
  border: 1px solid color-mix(in srgb, var(--spark-border), transparent 10%);
  border-radius: 10px;
  background: color-mix(in srgb, var(--spark-panel-bg), var(--spark-primary) 2%);
}

.custom-setting-label {
  font-size: var(--spark-fs-xs);
  line-height: 1.4;
  color: var(--spark-text-muted);
}

.compact-number-input {
  width: 100%;
}

.history-hint {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 14px 16px;
  background: var(--spark-panel-bg);
  border: 1px solid var(--spark-border);
  border-radius: 10px;
  font-size: var(--spark-fs-base);
  color: var(--spark-text-muted);
  cursor: pointer;
  transition: all 0.2s;
}

.history-hint:active {
  background: rgba(var(--spark-primary-rgb), 0.05);
}

.history-hint span {
  flex: 1;
}

@media (max-width: 380px) {
  .preset-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .custom-setting-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
