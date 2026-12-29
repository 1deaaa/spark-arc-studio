<template>
  <div class="world-mobile-host">
    <GlobalLoading scope="world" />
    <GlobalLoading scope="muse" variant="card" />
    <div class="world-mobile-flow">
      <!-- 灵感输入：种子 → 参数 → 点燃。先填写、再配置、最后提交，符合表单阅读顺序 -->
      <div class="flow-section">
        <div class="section-header">
          <ui-icon :component="Zap" size="18" />
          <span>{{ t('views.world.common.seed') }}</span>
        </div>
        <MobileTextArea
          v-model:value="museInput"
          :title="t('views.world.common.seed')"
          :placeholder="t('views.world.common.seedPlaceholder')"
          :autosize="{ minRows: 3, maxRows: 15 }"
          :disabled="isGenerating"
        />
        <!-- 灵感主题参数（影响点燃结果，所以放在点燃按钮之前） -->
        <InspireTagSelector
          :title="t('components.inspireTagsPanel.title')"
          v-model:genres="selectedGenres"
          v-model:tones="selectedTones"
          v-model:worldviews="selectedWorldviews"
          v-model:pov="selectedPov"
          v-model:lengthHint="selectedLength"
          :show-style="false"
          :show-length="true"
        />
        <!-- 尚无结果时只保留唯一的主操作，“采纳/生成设定”在结果出现后才有意义 -->
        <div class="m-action-bar">
          <ui-button
            type="primary"
            :loading="museLoading"
            :disabled="isGenerating"
            @click="handleIgnite"
          >
            <template #icon><ui-icon :component="Zap" /></template>
            {{ t('views.world.desktop.ignite') }}
          </ui-button>
        </div>
      </div>

      <!-- 历史记录快捷入口 -->
      <button type="button" class="history-hint" @click="showHistory = true">
        <ui-icon :component="Clock" size="16" />
        <span class="history-hint-copy">
          <strong>{{ historyEntryTitle }}</strong>
          <span>{{ historyEntrySummary }}</span>
        </span>
        <ui-badge v-if="unreadCount > 0" :value="unreadCount" :max="99" />
        <ui-icon :component="ChevronRight" size="16" />
      </button>

      <!-- 生成结果 -->
      <div v-if="museResult" class="flow-section result-section">
        <div class="section-header">
          <ui-icon :component="Sparkles" size="18" />
          <span>{{ t('views.world.mobile.result') }}</span>
          <ui-button class="header-clear" size="small" quaternary @click="museResult = ''">{{ t('views.world.mobile.clear') }}</ui-button>
        </div>
        <MobileTextArea
          v-model:value="museResult"
          :title="t('views.world.mobile.editResult')"
          :disabled="isGenerating"
          :autosize="{ minRows: 6, maxRows: 25 }"
        />
        <div class="m-action-bar">
          <ui-button
            type="primary"
            :disabled="!museResult || isGenerating"
            @click="handleGenerateSettingsAndScroll"
          >
            <template #icon><ui-icon :component="ArrowRight" /></template>
            {{ t('views.world.desktop.generateSettings') }}
          </ui-button>
          <ui-button
            type="primary"
            secondary
            :disabled="isGenerating || isCurrentInspirationBound"
            @click="handlePinInspiration"
          >
            <template #icon><ui-icon :component="Pin" /></template>
            {{ t('views.world.desktop.pinInspiration') }}
          </ui-button>
        </div>
      </div>

      <!-- 无结果时的引导空状态：给出示例种子，降低“不知道写什么”的冷启动成本 -->
      <MobileEmptyState
        v-else
        fill
        :icon="Sparkles"
        :title="t('views.world.mobile.emptyResultTitle')"
        :hint="t('views.world.mobile.emptyResultHint')"
      >
        <div class="seed-examples">
          <span class="seed-examples-label">{{ t('views.world.mobile.seedExamplesLabel') }}</span>
          <button
            v-for="seed in exampleSeeds"
            :key="seed"
            type="button"
            class="seed-chip"
            :disabled="isGenerating"
            @click="museInput = seed"
          >{{ seed }}</button>
        </div>
      </MobileEmptyState>

      <details v-if="sceneStore.workspaceMode==='script' && projectStore.currentProject" class="style-tools"
        @toggle="openStyleTools">
        <summary>{{ t('components.lorebookEditor.projectStyleTitle') }}</summary>
        <ProjectStyleToolbox v-if="styleVisited" embedded />
      </details>

      <!-- 历史记录抽屉 -->
      <ui-drawer v-model:show="showHistory" placement="bottom" height="70%">
        <ui-drawer-content :title="t('views.world.common.history')" closable>
          <HistoryPanel
            ref="museHistoryRef"
            type="muse"
            :show-header="false"
            @select="handleMobileHistorySelect"
            @unread-change="handleUnreadChange"
          />
        </ui-drawer-content>
      </ui-drawer>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, defineAsyncComponent, ref } from 'vue';
import { useSceneStore } from '@/components/stores/sceneStore';

import { UiBadge, UiButton, UiIcon, UiDrawer, UiDrawerContent } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import { ArrowRight, ChevronRight, Clock, Pin, Sparkles, Zap } from '@lucide/vue';
import HistoryPanel from '../../components/dlg-editor/HistoryPanel.vue';
import GlobalLoading from '../../components/share/GlobalLoading.vue';
import InspireTagSelector from '../../components/lorebook/InspireTagSelector.vue';
import MobileTextArea from '../../components/editors/mobile/MobileTextArea.vue';
import MobileEmptyState from '../../components/layouts/mobile/MobileEmptyState.vue';
import { useWorldLogic } from '../../composables/useWorldLogic';
import { MOBILE_FLOW_STEP, scrollToFlowStep } from '../../utils/mobileFlow';
import { useProjectStore } from '../../components/stores/projectStore';

const { t } = useI18n();
const projectStore = useProjectStore();
const sceneStore=useSceneStore();
const ProjectStyleToolbox=defineAsyncComponent(()=>import('@/components/lorebook/ProjectStyleToolbox.vue'));
const styleVisited=ref(false);
function openStyleTools(event:Event) {
  if ((event.currentTarget as HTMLDetailsElement).open) styleVisited.value=true;
}
const showHistory = ref(false);

const {
  museInput,
  museLoading,
  museResult,
  museHistoryRef,
  isGenerating,
  isCurrentInspirationBound,
  unreadCount,
  handleUnreadChange,
  selectedGenres,
  selectedTones,
  selectedWorldviews,
  selectedPov,
  selectedLength,
  handleIgnite,
  handleMuseHistorySelect,
  handleGenerateFromMuse,
  handlePinInspiration,
} = useWorldLogic();

const exampleSeeds = computed(() => [
  t('views.world.mobile.seedExample1'),
  t('views.world.mobile.seedExample2'),
  t('views.world.mobile.seedExample3'),
]);

const historyEntryTitle = computed(() => projectStore.currentProject
  ? t('views.world.history.projectInspiration')
  : t('views.world.history.inspirationDrafts'));

const historyEntrySummary = computed(() => {
  if (!projectStore.currentProject) return t('views.world.history.draftsSummary');
  return projectStore.boundInspirationSource || t('views.world.history.noActiveInspiration');
});

function handleMobileHistorySelect(item: Parameters<typeof handleMuseHistorySelect>[0]) {
  handleMuseHistorySelect(item);
  showHistory.value = false;
}

function handleGenerateSettingsAndScroll() {
  void handleGenerateFromMuse({
      beforeGenerate: () => scrollToFlowStep(MOBILE_FLOW_STEP.world),
  });
}
</script>

<style scoped>
.style-tools {min-width:0; overflow-wrap:anywhere;}
.style-tools summary {padding:12px 0;cursor:pointer;color:var(--spark-revision-mark);}
.world-mobile-flow {
  display: flex;
  flex-direction: column;
  flex: 1;
  gap: 16px;
  position: relative;
}

.world-mobile-host {
  position: relative;
  display: flex;
  flex-direction: column;
  flex: 1;
  width: calc(100% + 20px);
  margin: 0 -10px;
  padding: 10px;
  box-sizing: border-box;
}

.flow-section {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.section-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: var(--spark-fs-base);
  font-weight: 600;
  color: var(--spark-primary);
}

.section-header > .ui-button {
  margin-left: auto;
}

.result-section {
  padding: 10px 12px;
  background: rgba(var(--spark-primary-rgb), 0.05);
  border: 1px solid rgba(var(--spark-primary-rgb), 0.15);
  border-radius: 12px;
}

.result-actions {
  display: flex;
  gap: 10px;
  margin-top: 12px;
}

.seed-examples {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 100%;
}

.seed-examples-label {
  font-size: var(--spark-fs-xs);
  color: var(--spark-text-muted);
}

.seed-chip {
  width: 100%;
  min-height: 40px;
  padding: 9px 14px;
  border: 1px solid rgba(var(--spark-primary-rgb), 0.2);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.5);
  color: var(--spark-text);
  font: inherit;
  font-size: var(--spark-fs-sm);
  line-height: 1.4;
  text-align: left;
  cursor: pointer;
  transition: background 0.2s, transform 0.15s;
}

.seed-chip:active:not(:disabled) {
  background: rgba(var(--spark-primary-rgb), 0.12);
  transform: scale(0.985);
}

.seed-chip:disabled {
  opacity: 0.5;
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
  width: 100%;
  font-family: inherit;
  text-align: left;
}

.history-hint:active {
  background: rgba(var(--spark-primary-rgb), 0.05);
}

.history-hint-copy {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.history-hint-copy strong,
.history-hint-copy span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.history-hint-copy strong {
  color: var(--spark-text);
  font-size: var(--spark-fs-sm);
  font-weight: 600;
}

.history-hint-copy span {
  color: var(--spark-text-muted);
  font-size: var(--spark-fs-xs);
}

:deep(.ui-input-wrapper),
:deep(.ui-input__state-border),
:deep(.ui-input__border) {
  height: 100% !important;
}

:deep(.ui-input__textarea-el) {
  height: 100% !important;
  overflow-y: auto !important;
}
</style>
