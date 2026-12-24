<template>
  <div class="world-view">
    <GlobalLoading scope="world" />

    <!-- 顶部标题栏 -->
    <header class="world-header spark-desktop-header">
      <div class="spark-desktop-header__left">
        <div class="spark-desktop-header__title-row">
          <h2 class="spark-desktop-title">{{ t('views.world.desktop.title') }}</h2>
          <OnboardingHelpButton scene-id="page-world" />
          <span class="spark-desktop-subtitle">{{ t('views.world.desktop.subtitle') }}</span>
        </div>
      </div>
      <nav class="paper-tabs">
        <button data-section="world-seed" :aria-pressed="!editing" @click="editing = false">
          {{ t('views.world.desktop.workshop') }}
        </button>
        <button data-section="world-edit" :aria-pressed="editing" @click="editing = true">
          {{ t('views.world.desktop.worldview') }}
        </button>
      </nav>
      <div class="spark-desktop-header__right">
        <ui-button
          v-if="museResult"
          :disabled="isGenerating"
          size="small"
          secondary
          type="primary"
          @click="goToSynopsis({ autoGenerateSynopsis: true, autoGenerateBeats: true })"
        >
          {{ t('views.world.desktop.nextStep') }}
          <template #icon><ui-icon :component="ArrowRight" /></template>
        </ui-button>
      </div>
    </header>

    <main class="world-body" :class="{ 'toolbox-open': toolboxOpen }">
      <div v-show="!editing" class="workshop">
        <div
          class="workshop-sheet"
          :class="{
            'has-result': showResult,
            focused: focusMode && showResult,
            folded: isHistoryCollapsed,
            'history-active': historyActive,
          }"
        >
          <div v-if="showResult" class="paper-tabs workshop-tabs">
            <button :aria-pressed="!historyActive" @click="historyActive = false">
              {{ t('views.world.common.seed') }}
            </button>
            <button :aria-pressed="historyActive" @click="showIdeaHistory">
              {{ t('views.world.common.history') }}
              <ui-badge v-if="unreadCount" :value="unreadCount" :max="99" />
            </button>
          </div>
          <div class="seed-desk">
            <FolioHeading
              v-if="!showResult"
              scene="world"
              :title="t('paper.worldTitle')"
              :hint="t('paper.worldHint')"
            />
            <section class="world-panel-left">
              <div class="world-panel-title-row">
                <label for="muse-seed" class="world-panel-title">{{ t('views.world.common.seed') }}</label>
                <AiSettingsPanel :visible="true" compact agent-name="agent_muse" />
              </div>
              <ui-input
                id="muse-seed"
                v-model:value="museInput"
                type="textarea"
                :autosize="{ minRows: 3, maxRows: 8 }"
                :placeholder="t('views.world.common.seedPlaceholder')"
                :disabled="isGenerating"
              />
            </section>
            <section class="world-panel-result">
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
              <div class="muse-actions">
                <ui-button v-if="!showResult" secondary @click="writeIdea">
                  <PenLine /> {{ t('paper.writeResult') }}
                </ui-button>
                <ui-button
                  type="primary"
                  :loading="museLoading"
                  :disabled="isGenerating"
                  @click="handleIgnite"
                >
                  <Zap /> {{ t('views.world.desktop.ignite') }}
                </ui-button>
              </div>
            </section>
          </div>
          <section v-if="showResult" class="muse-manuscript">
            <GlobalLoading scope="muse" variant="card" />
            <div class="world-panel-title-row">
              <label for="muse-output" class="world-panel-title">{{
                t('views.world.desktop.workshop')
              }}</label>
              <ui-button
                class="focus-mode"
                size="small"
                quaternary
                @click="focusMode = !focusMode"
                :aria-pressed="focusMode"
              >
                <component :is="focusMode ? Minimize2 : Maximize2" />
                {{ t(focusMode ? 'paper.showTools' : 'paper.focusIdea') }}
              </ui-button>
              <ui-button
                v-if="!isGenerating"
                size="tiny"
                circle
                quaternary
                :aria-label="t('views.world.mobile.clear')"
                @click="
                  museResult = '';
                  direct = false;
                "
              >
                <X />
              </ui-button>
            </div>
            <ui-input
              id="muse-output"
              ref="manuscript"
              v-model:value="museResult"
              @focus="direct = true"
              type="textarea"
              :rows="8"
              class="muse-paper"
              :placeholder="t('views.world.desktop.resultPlaceholder')"
              :disabled="isGenerating"
            />
            <div class="muse-actions">
              <ui-button
                secondary
                :disabled="!museResult || isGenerating || isCurrentInspirationBound"
                @click="handlePinInspiration"
              >
                <Pin /> {{ t('views.world.desktop.pinInspiration') }}
              </ui-button>
              <ui-button
                type="primary"
                :disabled="!museResult || isGenerating"
                @click="handleGenerateFromMuseClick"
              >
                <Sparkles /> {{ t('views.world.desktop.generateSettings') }}
              </ui-button>
            </div>
          </section>
          <div class="inspire-split-bottom" :class="{ collapsed: isHistoryCollapsed }">
            <div class="history-header">
              <h3 class="world-panel-title">
                <ui-icon :component="Clock" />
                {{
                  projectStore.currentProject
                    ? t('views.world.history.projectInspiration')
                    : t('views.world.history.inspirationDrafts')
                }}
                <span v-if="projectStore.currentProject" class="history-project-name">
                  {{ projectStore.currentProject }}
                </span>
                <ui-badge v-if="unreadCount > 0" :value="unreadCount" :max="99" class="unread-badge" />
              </h3>
              <div class="history-actions">
                <ui-button
                  size="tiny"
                  quaternary
                  circle
                  :aria-label="t('views.common.reload')"
                  @click.stop="museHistoryRef?.refresh?.()"
                >
                  <template #icon><ui-icon :component="RefreshCw" /></template>
                </ui-button>
                <ui-button
                  size="tiny"
                  quaternary
                  circle
                  class="history-toggle"
                  :aria-label="t('paper.historyToggle')"
                  :aria-expanded="!isHistoryCollapsed"
                  @click="toggleHistoryCollapse"
                >
                  <template #icon
                    ><ui-icon :component="isHistoryCollapsed ? ChevronUp : ChevronDown"
                  /></template>
                </ui-button>
              </div>
            </div>
            <div class="history-content" v-show="!isHistoryCollapsed">
              <HistoryPanel
                ref="museHistoryRef"
                type="muse"
                :show-header="false"
                @select="handleMuseHistorySelect"
                @unread-change="handleUnreadChange"
              />
            </div>
          </div>
        </div>
      </div>

      <!-- 中栏：设定集 -->
      <section v-show="editing" class="world-panel world-panel-center">
        <div class="world-panel-content">
          <div class="lorebook-section">
            <div class="world-panel-title-row">
              <h3 class="world-panel-title">{{ t('views.world.desktop.worldview') }}</h3>
              <div class="title-row-actions">
                <AiSettingsPanel :visible="true" :compact="true" agent-name="agent_lorebook" />
              </div>
            </div>
            <LorebookEditor :visible="true" :embedded="true" mode="worldview" />
          </div>
        </div>
      </section>

      <!-- 右栏：工具箱 -->
      <aside class="world-panel world-panel-right">
        <ui-tooltip placement="left" trigger="hover">
          <template #trigger>
            <button
              type="button"
              class="toolbox-rail"
              :class="{ active: toolboxOpen }"
              :aria-label="
                toolboxOpen
                  ? t('views.world.desktop.collapseToolbox')
                  : t('views.world.desktop.expandToolbox')
              "
              @click="toolboxOpen = !toolboxOpen"
            >
              <ui-icon :component="toolboxOpen ? PanelRightClose : PanelLeftOpen" />
              <span>{{ t('views.world.desktop.toolbox') }}</span>
            </button>
          </template>
          {{
            toolboxOpen ? t('views.world.desktop.collapseToolbox') : t('views.world.desktop.expandToolbox')
          }}
        </ui-tooltip>
        <Transition name="toolbox-content">
          <div v-show="toolboxOpen" class="world-panel-content toolbox-content">
            <div class="toolbox-title-row">
              <h3 class="world-panel-title">{{ t('views.world.desktop.toolbox') }}</h3>
              <ui-button
                quaternary
                circle
                size="tiny"
                :aria-label="t('views.world.desktop.collapseToolbox')"
                @click="toolboxOpen = false"
              >
                <template #icon><ui-icon :component="X" /></template>
              </ui-button>
            </div>
            <ProjectStyleToolbox :embedded="true" />
            <WorldGeneratorPanel :embedded="true" />
          </div>
        </Transition>
      </aside>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue';
import FolioHeading from '@/components/share/FolioHeading.vue';
import { UiInput, UiButton, UiIcon, UiBadge, UiTooltip } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import {
  ArrowRight,
  ChevronDown,
  ChevronUp,
  Clock,
  PenLine,
  Maximize2,
  Minimize2,
  PanelLeftOpen,
  PanelRightClose,
  Pin,
  RefreshCw,
  Sparkles,
  X,
  Zap,
} from '@lucide/vue';
import LorebookEditor from '../../components/lorebook/LorebookEditor.vue';
import AiSettingsPanel from '../../components/lorebook/AiSettingsPanel.vue';
import WorldGeneratorPanel from '../../components/lorebook/WorldGeneratorPanel.vue';
import ProjectStyleToolbox from '../../components/lorebook/ProjectStyleToolbox.vue';
import OnboardingHelpButton from '../../onboarding/components/OnboardingHelpButton.vue';
import HistoryPanel from '../../components/dlg-editor/HistoryPanel.vue';
import GlobalLoading from '../../components/share/GlobalLoading.vue';
import InspireTagSelector from '../../components/lorebook/InspireTagSelector.vue';
import { useWorldLogic } from '../../composables/useWorldLogic';
import { useProjectStore } from '../../components/stores/projectStore';

const { t } = useI18n();
const projectStore = useProjectStore();
const toolboxOpen = ref(false);
const editing = ref(false);

function handleGenerateFromMuseClick() {
  if (museResult.value?.trim()) editing.value = true;
  void handleGenerateFromMuse();
}

const {
  museInput,
  museLoading,
  museResult,
  museHistoryRef,
  isGenerating,
  isHistoryCollapsed,
  isCurrentInspirationBound,
  unreadCount,
  toggleHistoryCollapse,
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
  goToSynopsis,
} = useWorldLogic();

const historyActive = ref(false);
function showIdeaHistory() {
  isHistoryCollapsed.value = false;
  historyActive.value = true;
}
watch(isHistoryCollapsed, (collapsed) => {
  if (collapsed) historyActive.value = false;
});
const focusMode = ref(false);
const direct = ref(false);
const manuscript = ref<InstanceType<typeof UiInput>>();
const showResult = computed(() => direct.value || museLoading.value || !!museResult.value);
watch(showResult, (visible) => {
  if (!visible) {
    focusMode.value = false;
    historyActive.value = false;
  }
});
watch(
  () => projectStore.currentProject,
  () => {
    focusMode.value = false;
    direct.value = false;
    historyActive.value = false;
  },
);
async function writeIdea() {
  direct.value = true;
  await nextTick();
  manuscript.value?.focus();
}
</script>

<style scoped>
.world-view {
  height: 100%;
  width: 100%;
  display: flex;
  flex-direction: column;
  background: var(--spark-bg);
  overflow: hidden;
  position: relative;
}

.world-body {
  flex: 1;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 42px;
  min-height: 0;
  overflow: hidden;
  width: 100%;
}
.world-body.toolbox-open {
  grid-template-columns: minmax(0, 1fr) minmax(270px, 30%);
}
.workshop {
  container: workshop / inline-size;
  overflow: auto;
  padding: clamp(20px, 3.3vh, 44px) clamp(18px, 2.4vw, 62px);
}
.workshop-sheet {
  --gutter: clamp(20px, 2.1cqw, 50px);
  margin-inline: auto;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  max-width: 840px;
  gap: var(--gutter);
  animation: paper-in 0.32s var(--ease-paper);
}
.seed-desk,
.muse-manuscript,
.inspire-split-bottom {
  min-width: 0;
  min-height: 0;
}
.world-panel-result {
  margin-top: 16px;
}
.muse-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 14px;
}
.workshop :deep(textarea) {
  font-size: 16px;
  line-height: 1.85;
  padding: 10px 4px;
}
.muse-manuscript {
  position: relative;
  display: flex;
  flex-direction: column;
  height: clamp(380px, 62dvh, 820px);
  animation: paper-in 0.32s var(--ease-paper);
}
.focus-mode {
  margin-left: auto;
}
.muse-paper {
  flex: 1;
  min-height: 0;
  border: 0;
  border-block: 1px solid var(--rule);
  border-radius: 0;
  background: linear-gradient(165deg, var(--soft), transparent 120px);
  padding: 0;
}
.muse-paper:focus-within {
  border-color: var(--action-edge);
  box-shadow: none;
}
.muse-paper :deep(textarea) {
  padding: 14px clamp(6px, 1.2cqw, 22px) 28px;
  min-height: 0;
  resize: none;
  font-size: clamp(16px, 1.05cqw, 19px);
  line-height: 2;
  scrollbar-gutter: stable;
}
.inspire-split-bottom {
  display: flex;
  flex-direction: column;
}
.history-content {
  min-height: 0;
  height: clamp(270px, 46dvh, 580px);
}
.inspire-split-bottom.collapsed {
  align-self: start;
}
.workshop-tabs {
  display: none;
}
@container workshop (min-width:880px) {
  .workshop-sheet {
    max-width: 1550px;
    grid-template-columns: minmax(0, 1fr) clamp(310px, 32cqw, 490px);
    grid-template-rows: minmax(0, 1fr);
    height: 100%;
    min-height: 450px;
  }
  .seed-desk {
    overflow-y: auto;
    padding: 3px 5px;
  }
  .inspire-split-bottom {
    border-inline-start: 1px solid var(--rule);
    padding-inline-start: var(--gutter);
  }
  .history-content {
    flex: 1;
    height: auto;
  }
  .workshop-sheet.has-result {
    grid-template-columns: clamp(326px, 33cqw, 440px) minmax(0, 1fr);
    grid-template-rows: auto minmax(0, 1fr);
  }
  .has-result .muse-manuscript {
    grid-column: 2;
    grid-row: 1/-1;
    height: 100%;
  }
  .has-result .inspire-split-bottom {
    grid-column: 1;
    border: 0;
    padding: 0;
  }
}
@container workshop (880px <= width < 1350px) {
  .has-result:not(.focused) .workshop-tabs {
    display: flex;
    align-items: center;
    justify-content: space-around;
    border-bottom: 1px solid var(--rule);
  }
  .has-result .history-toggle,
  .has-result.history-active .seed-desk,
  .has-result:not(.history-active) .inspire-split-bottom {
    display: none;
  }
  .has-result .seed-desk,
  .has-result .inspire-split-bottom {
    grid-area: 2/1;
    animation: paper-in 0.3s var(--ease-paper);
  }
}
@container workshop (min-width:1350px) {
  .workshop-sheet.has-result:not(.folded) {
    max-width: 2180px;
    grid-template-columns: clamp(330px, 22cqw, 450px) minmax(0, 1fr) clamp(345px, 23cqw, 490px);
    grid-template-rows: minmax(0, 1fr);
    min-height: 450px;
  }
  .has-result.folded {
    grid-template-rows: minmax(0, 1fr) auto;
  }
  .has-result:not(.folded) .inspire-split-bottom {
    grid-column: 3;
    border: 0;
    border-inline-start: 1px solid var(--rule);
    padding: 0 0 0 var(--gutter);
  }
}
.workshop-sheet.has-result.focused {
  grid-template-columns: minmax(0, 1fr);
  grid-template-rows: minmax(0, 1fr);
  height: 100%;
  min-height: 360px;
  max-width: 1150px;
}
.workshop-sheet.focused .muse-manuscript {
  grid-column: 1;
  height: 100%;
}
.focused .seed-desk,
.focused .inspire-split-bottom {
  display: none;
}

.world-panel-result,
.world-panel-center {
  animation: paper-in 0.32s var(--ease-paper);
}
.world-panel {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  min-width: 0;
}

.world-panel-center {
  background: var(--spark-bg);
}

.world-panel-right {
  flex-direction: row;
  background: var(--spark-panel-bg);
  border-left: 1px solid var(--spark-border);
  overflow: hidden;
}

.world-panel-right .world-panel-content {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.toolbox-rail {
  width: 41px;
  height: 100%;
  flex: 0 0 41px;
  display: flex;
  align-items: center;
  justify-content: flex-start;
  flex-direction: column;
  gap: 10px;
  padding: 12px 0;
  border: 0;
  color: var(--spark-text-muted);
  background: transparent;
  cursor: pointer;
  transition:
    color 160ms ease,
    background 160ms ease;
}

.toolbox-rail:hover,
.toolbox-rail.active {
  color: var(--spark-primary);
  background: var(--spark-primary-container);
}

.toolbox-rail span {
  writing-mode: vertical-rl;
  font-size: var(--spark-fs-xs);
  letter-spacing: 0;
}

.toolbox-content {
  flex: 1;
  min-width: 218px;
}

.toolbox-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.toolbox-content-enter-active,
.toolbox-content-leave-active {
  transition:
    opacity 180ms ease,
    transform 220ms ease;
}

.toolbox-content-enter-from,
.toolbox-content-leave-to {
  opacity: 0;
  transform: translateX(18px);
}

.world-panel-content {
  height: 100%;
  padding: var(--spark-panel-padding);
  overflow-y: auto;
  overflow-x: hidden;
}

.world-panel-center .world-panel-content {
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.world-panel-title {
  margin: 0;
  font-size: var(--spark-fs-base);
  color: var(--spark-primary);
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: none;
  padding: 0;
  flex-shrink: 0;
  line-height: 24px;
  height: 24px;
}

.world-panel-title-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
  min-height: 24px;
  flex-shrink: 0;
}

.title-row-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.world-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 20px;
}

.history-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
  user-select: none;
}

.inspire-split-bottom.collapsed .history-header {
  margin-bottom: 0;
  cursor: pointer;
}

.inspire-split-bottom.collapsed .history-header:hover .world-panel-title {
  color: var(--spark-primary);
}

.history-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.history-project-name {
  min-width: 0;
  max-width: 88px;
  overflow: hidden;
  color: var(--spark-text-muted);
  font-size: var(--spark-fs-3xs);
  font-weight: 500;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.lorebook-section {
  background: transparent;
  border: none;
  border-radius: 0;
  padding: 0;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.lorebook-section :deep(#settings-editor-container) {
  flex: 1;
  min-height: 0;
  height: 100%;
}

.lorebook-section :deep(.settings-editor-container.is-embedded) {
  height: 100%;
  overflow: hidden;
}

.unread-badge {
  margin-left: 8px;
}
</style>
