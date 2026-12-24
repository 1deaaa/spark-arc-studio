<template>
  <div class="view-container">
    <div class="view-header spark-desktop-header">
      <div class="spark-desktop-header__left">
        <div class="spark-desktop-header__title-row">
          <h2 class="spark-desktop-title">{{ t('views.synopsis.desktop.title') }}</h2>
          <OnboardingHelpButton scene-id="page-synopsis" />
          <AiSettingsPanel :visible="true" compact agent-name="agent_showrunner" />
          <span class="spark-desktop-subtitle">{{ t('views.synopsis.desktop.subtitle') }}</span>
        </div>
      </div>
      <nav class="paper-tabs">
        <button data-section="synopsis-text" :aria-pressed="!beatsVisible" @click="beatsVisible = false">
          {{ t('views.synopsis.desktop.synopsisFull') }}
        </button>
        <button data-section="synopsis-beats" :aria-pressed="beatsVisible" @click="beatsVisible = true">
          {{ t('views.synopsis.common.beatSheet') }}
        </button>
      </nav>
      <div class="spark-desktop-header__actions">
        <ui-button secondary @click="loadFromProject">
          <template #icon
            ><ui-icon><RefreshCw /></ui-icon
          ></template>
          {{ t('views.common.reload') }}
        </ui-button>
      </div>
      <div class="spark-desktop-header__right">
        <ui-button
          v-if="synopsisData.synopsis_text"
          size="small"
          secondary
          type="primary"
          @click="goToStructure({ autoGenerateOutline: true })"
        >
          {{ t('views.synopsis.desktop.nextStep') }}
          <template #icon
            ><ui-icon><ArrowRight /></ui-icon
          ></template>
        </ui-button>
      </div>
    </div>

    <main class="synopsis-grid" :class="{ fresh: !showEditor && !beatsVisible }">
      <section v-show="!beatsVisible" class="context-panel">
        <FolioHeading
          v-if="!showEditor"
          scene="synopsis"
          :title="t('paper.synopsisTitle')"
          :hint="t('paper.synopsisHint')"
        />
        <button
          v-if="showEditor"
          class="source-toggle"
          :aria-expanded="sourceOpen"
          @click="sourceOpen = !sourceOpen"
        >
          <ChevronDown :size="16" /> {{ t('views.synopsis.common.logline') }} ·
          {{ t('views.synopsis.common.guidance') }}
        </button>
        <div v-show="!showEditor || sourceOpen" class="synopsis-source">
          <label for="synopsis-seed">{{ t('views.synopsis.common.logline') }}</label>
          <ui-input
            id="synopsis-seed"
            v-model:value="synopsisData.logline"
            type="textarea"
            :placeholder="t('views.synopsis.common.loglinePlaceholder')"
            :autosize="{ minRows: 2, maxRows: 6 }"
          />
          <label for="synopsis-guidance"
            >{{ t('views.synopsis.common.guidance') }} <small>{{ t('paper.optional') }}</small></label
          >
          <ui-input
            id="synopsis-guidance"
            v-model:value="synopsisData.guidance"
            type="textarea"
            :placeholder="t('views.synopsis.common.guidancePlaceholder')"
            :autosize="{ minRows: 2, maxRows: 6 }"
          />
          <div class="write-actions">
            <ui-button v-if="!showEditor" class="direct-write" secondary @click="writeDirect">
              <PenLine /> {{ t('paper.writeDirect') }}
            </ui-button>
            <ui-button type="primary" :loading="isGenerating" @click="handleGenerateSynopsisClick">
              <Sparkles />
              {{ isGenerating ? t('views.common.generating') : t('views.synopsis.desktop.generateSynopsis') }}
            </ui-button>
          </div>
        </div>
      </section>

      <!-- 中间：节拍表 -->
      <div v-show="beatsVisible" class="beats-panel">
        <div class="section-card beats-editor">
          <GlobalLoading scope="synopsis" target="beats" variant="card" />
          <div class="section-header">
            <h4>{{ t('views.synopsis.common.beatSheet') }}</h4>
            <ui-button
              type="primary"
              ghost
              size="small"
              :loading="isGeneratingBeats"
              :disabled="!synopsisData.synopsis_text.trim()"
              @click="handleGenerateBeatsClick"
            >
              <template #icon><ui-icon :component="Zap" /></template>
              {{ t('views.synopsis.desktop.generateBeatsFromSynopsis') }}
            </ui-button>
          </div>

          <!-- 情感曲线预览 -->
          <p v-if="!beatSheet.beats.length" class="beats-hint">{{ t('paper.beatsHint') }}</p>
          <div v-else class="visualizer-mini">
            <div class="chart-container">
              <div
                v-for="(beat, index) in beatSheet.beats"
                :key="beat.beat_id || index"
                class="chart-node"
                :style="{
                  height: getTensionHeight(beat.tension_level),
                  backgroundColor: getBeatColor(beat.emotional_goal),
                }"
              ></div>
            </div>
          </div>

          <div class="beats-list">
            <div v-for="(beat, index) in beatSheet.beats" :key="beat.beat_id || index" class="beat-card">
              <div class="beat-header">
                <SparkTag type="info" size="small">#{{ Number(index) + 1 }}</SparkTag>
                <ui-input
                  v-model:value="beat.beat_type"
                  :placeholder="t('views.synopsis.desktop.beatType')"
                  size="small"
                  class="type-input"
                />
                <ui-select
                  v-model:value="beat.tension_level"
                  :options="tensionOptions"
                  size="small"
                  style="width: 80px"
                />
                <ui-button quaternary circle size="small" @click="removeBeat(index)">
                  <template #icon
                    ><ui-icon><X /></ui-icon
                  ></template>
                </ui-button>
              </div>
              <ui-input
                v-model:value="beat.narrative_action"
                type="textarea"
                :placeholder="t('views.synopsis.desktop.narrativeAction')"
                :autosize="{ minRows: 1, maxRows: 3 }"
                size="small"
              />
            </div>
          </div>
          <div class="beats-footer">
            <ui-button block dashed size="small" @click="addBeat">{{
              t('views.synopsis.desktop.addBeat')
            }}</ui-button>
          </div>
        </div>
      </div>

      <!-- 右侧：梗概编辑区 -->
      <div v-show="!beatsVisible" class="editor-panel" :class="{ dormant: !showEditor }">
        <div class="section-card main-editor">
          <GlobalLoading scope="synopsis" target="content" variant="card" />
          <div v-if="showEditor" class="editor-header">
            <h4>{{ t('views.synopsis.desktop.synopsisFull') }}</h4>
          </div>
          <ui-input
            v-if="showEditor"
            ref="manuscript"
            v-model:value="synopsisData.synopsis_text"
            :autosize="{ minRows: 3, maxRows: 26 }"
            @focus="direct = true"
            @blur="direct = false"
            type="textarea"
            :placeholder="t('views.synopsis.desktop.synopsisPlaceholder')"
            class="synopsis-textarea"
            :disabled="isGenerating"
          />
        </div>
      </div>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue';
import { useProjectStore } from '@/components/stores/projectStore';
import FolioHeading from '@/components/share/FolioHeading.vue';
const beatsVisible = ref(false);
const direct = ref(false);
const sourceOpen = ref(false);
const manuscript = ref<InstanceType<typeof UiInput>>();
const project = useProjectStore();
watch(
  () => project.currentProject,
  () => {
    direct.value = sourceOpen.value = beatsVisible.value = false;
  },
);
async function writeDirect() {
  direct.value = true;
  await nextTick();
  manuscript.value?.focus();
}
import { UiInput, UiButton, UiIcon, UiSelect } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import SparkTag from '../../components/share/SparkTag.vue';
import { ArrowRight, RefreshCw, X, Zap, Sparkles, PenLine, ChevronDown } from '@lucide/vue';
import { useSynopsisLogic } from '../../composables/useSynopsisLogic';
import AiSettingsPanel from '../../components/lorebook/AiSettingsPanel.vue';
import GlobalLoading from '../../components/share/GlobalLoading.vue';
import OnboardingHelpButton from '../../onboarding/components/OnboardingHelpButton.vue';

const { t } = useI18n();

const {
  synopsisData,
  isGenerating,
  isSaving,
  beatSheet,
  isGeneratingBeats,
  tensionOptions,
  getTensionHeight,
  getBeatColor,
  loadFromProject,
  handleGenerateSynopsis,
  handleGenerateBeats,
  addBeat,
  removeBeat,
  goToStructure,
} = useSynopsisLogic();

const showEditor = computed(() => !!synopsisData.synopsis_text || direct.value || isGenerating.value);

function handleGenerateSynopsisClick() {
  void handleGenerateSynopsis();
}

function handleGenerateBeatsClick() {
  void handleGenerateBeats();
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
.synopsis-grid {
  display: block;
  width: 100%;
  padding: 30px 5%;
  overflow: auto;
}
.synopsis-grid > * {
  max-width: 880px;
  margin-inline: auto;
}
.synopsis-grid.fresh {
  padding-top: clamp(16px, 6vh, 66px);
}
.fresh .context-panel {
  max-width: 800px;
  animation: paper-in 0.32s var(--ease-paper);
}
.synopsis-source {
  display: grid;
  gap: 10px;
  grid-template-columns: minmax(0, 1fr);
}
.synopsis-source :deep(textarea) {
  padding: 10px 4px;
  line-height: 1.85;
}
.synopsis-source label {
  color: var(--ink);
  font-size: 16px;
}
.synopsis-source small {
  color: var(--spark-text-muted);
  margin-inline-start: 6px;
}
.write-actions,
.source-toggle {
  display: flex;
  gap: 12px;
  align-items: center;
}
.write-actions {
  margin-top: 10px;
  justify-content: flex-end;
  flex-wrap: wrap;
}
.source-toggle {
  color: var(--spark-primary);
  margin-bottom: 18px;
}
.source-toggle[aria-expanded='true'] svg {
  rotate: 180deg;
}
.beats-editor,
.main-editor {
  position: relative;
}
.editor-header {
  margin-block: 20px 12px;
  color: var(--ink);
  font-size: 19px;
}
.beats-hint {
  color: var(--spark-text-muted);
  margin: 24px auto;
}
.synopsis-textarea :deep(textarea) {
  font-size: 18px;
  line-height: 2.05;
}
.visualizer-mini {
  height: 60px;
  margin-bottom: 12px;
  background: var(--soft);
  border-radius: 4px;
  padding: 4px;
}

.chart-container {
  display: flex;
  align-items: flex-end;
  height: 100%;
  gap: 4px;
}

.chart-node {
  flex: 1;
  min-width: 4px;
  border-radius: 2px 2px 0 0;
  transition: height 0.3s ease;
}

.beats-list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding-right: 4px;
  min-height: 0;
  padding-bottom: 8px;
}

.beats-footer {
  flex-shrink: 0;
  padding-top: 8px;
}

.beat-card {
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid var(--spark-border);
  border-radius: 6px;
  padding: 8px;
}

.beat-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}

.type-input {
  flex: 1;
}

.editor-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.section-header h3 {
  margin: 0;
}
</style>
