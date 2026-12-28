<template>
  <Transition name="daw-slide">
    <div
      v-if="visible"
      class="daw-overlay"
      role="dialog"
      aria-modal="true"
      :aria-label="t('components.directorAutoWrite.ariaLabel')"
    >
      <!-- 全局遮罩模糊层 -->
      <div class="daw-backdrop" aria-hidden="true" />

      <!-- 中央卡片 -->
      <div class="daw-card" :class="{ 'daw-card--setup': showSetup }">
        <SparkLoaderAnimation class="daw-loader-anim" />

        <!-- 标题行 -->
        <div class="daw-header">
          <div class="daw-header-left">
            <span class="daw-icon-wrap" aria-hidden="true">
              <ui-icon :component="SquarePen" :size="16" class="daw-pen-icon" />
            </span>
            <span class="daw-title">
              {{ showSetup ? t('components.directorAutoWrite.setupTitle') : t('components.directorAutoWrite.writingTitle') }}
            </span>
            <span
              v-if="!showSetup && snapshot?.status === 'chapter_paused'"
              class="daw-badge daw-badge--paused"
              style="margin-left: 10px;"
            >{{ t('components.directorAutoWrite.chapterComplete', { chapter: (snapshot?.lastCompletedChapterIndex ?? 0) + 1 }) }}</span>
            <span class="daw-dot-pulse" aria-hidden="true" v-if="!showSetup && snapshot?.status === 'running'">
              <span /><span /><span />
            </span>
          </div>
          <!-- 关闭按钮（setup 阶段和暂停/完成/错误阶段） -->
          <button
            v-if="showSetup || snapshot?.status !== 'running'"
            class="daw-close-btn"
            @click="handleDismiss"
            :aria-label="t('components.directorAutoWrite.closePanel')"
          >
            <ui-icon :component="X" :size="16" />
          </button>
        </div>

        <details v-if="receipts.length" :key="String((showSetup ? autoWriteState : snapshot)?.runId)" class="daw-receipts">
          <summary class="daw-saved-text">
            {{ t('components.directorAutoWrite.receipts', { count: receipts.length, chars: savedChars }) }}
          </summary>
          <ol>
            <li v-for="row in receipts" :key="row.chapterIndex + '/' + row.sceneIndex + '/' + row.revision">
              <span>{{ row.chapterIndex + 1 }}.{{ row.sceneIndex + 1 }}</span>
              <span>{{ row.filename }}</span>
              <span>{{ row.chars.toLocaleString() }}</span>
            </li>
          </ol>
        </details>

        <!-- ===== Setup 阶段 ===== -->
        <div v-if="showSetup" class="daw-setup">
          <!-- 项目名 -->
          <div class="daw-project-row">
            <ui-icon :component="FolderOpen" :size="13" class="daw-project-icon" />
            <span class="daw-project-name">{{ projectStore.currentProject || '—' }}</span>
          </div>

          <!-- 恢复提示 -->
          <div v-if="resumeSummary" class="daw-resume-row">
            <ui-icon :component="CircleAlert" :size="13" class="daw-row-icon daw-icon--warning" />
            <div class="daw-resume-content">
              <span class="daw-resume-text">{{ resumeSummary }}</span>
              <div v-if="resumeActions.length" class="daw-resume-actions">
                <button
                  v-for="action in resumeActions"
                  :key="action.key"
                  class="daw-action-btn daw-action-btn--small daw-action-btn--primary"
                  @click="startFromAction(action)"
                >{{ action.label }}</button>
                <button class="daw-action-btn daw-action-btn--small" @click="restartFromBeginning">
                  {{ t('components.directorAutoWrite.restartFromBeginning') }}
                </button>
              </div>
            </div>
          </div>

          <details v-if="verifiedPlan && (existingCount || attention.length || orphaned.length)" class="recovery">
            <summary>
              {{ t('writeRecovery.overview',{n:existingCount,total:orderedScenes.length}) }}
              <strong v-if="attention.length+orphaned.length">
                · {{ t('writeRecovery.check',{n:attention.length+orphaned.length}) }}
              </strong>
            </summary>
            <p>{{ t('writeRecovery.scope') }}</p>
            <p v-if="orphaned.length" role="alert">{{ t('writeRecovery.orphan',{n:orphaned.length}) }}</p>
            <ol>
              <li v-for="item in orderedScenes" :key="item.chapterIndex+'/'+item.sceneIndex" :class="item.recovery">
                <button type="button" :disabled="starting" @click="setOrigin(item)">
                  <span>{{ item.chapterIndex+1 }}.{{ item.sceneIndex+1 }}　{{ item.filename }}</span>
                  <small>{{ t('writeRecovery.'+item.recovery) }}</small>
                </button>
              </li>
            </ol>
          </details>
          <div v-if="gap" class="daw-resume-row">
            <ui-icon :component="TriangleAlert" :size="14" class="daw-icon--warning" />
            <div class="daw-resume-content">
              <span class="daw-resume-text">{{ t('writeRecovery.gap',{name:gap.filename}) }}</span>
              <button type="button" class="daw-action-btn daw-action-btn--small" :disabled="starting" @click="setOrigin(gap)">
                {{ t('writeRecovery.select') }}
              </button>
            </div>
          </div>

          <!-- 当前剧情进度 -->
          <div v-if="currentProgressAction" class="daw-resume-row">
            <ui-icon :component="FileText" :size="13" class="daw-row-icon daw-icon--warning" />
            <div class="daw-resume-content">
              <span class="daw-resume-text">{{ currentProgressSummary }}</span>
              <div class="daw-resume-actions">
                <button
                  class="daw-action-btn daw-action-btn--small daw-action-btn--primary"
                  @click="currentProgressAction && startFromAction(currentProgressAction)"
                >{{ currentProgressAction.label }}</button>
              </div>
            </div>
          </div>

          <!-- 配置表单 -->
          <div class="daw-form">
            <div class="daw-form-item">
              <span class="daw-form-label">{{ t('components.directorAutoWrite.genMode') }}</span>
              <SparkSegment
                v-model="config.mode"
                :options="[
                  { value: 'chapter_by_chapter', label: t('components.directorAutoWrite.chapterByChapter') },
                  { value: 'continuous_write', label: t('components.directorAutoWrite.continuousWrite') },
                ]"
              />
            </div>
            <div v-if="chapterOptions.length > 1" class="daw-form-item">
              <span class="daw-form-label">{{ t('components.directorAutoWrite.startChapter') }}</span>
              <select :aria-label="t('components.directorAutoWrite.startChapter')" v-model="config.startChapterIndex" class="daw-select" @change="config.startSceneIndex = 0">
                <option v-for="opt in chapterOptions" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
              </select>
            </div>
            <label v-if="sceneOptions.length > 1" class="daw-form-item">
              <span class="daw-form-label">{{ t('components.directorAutoWrite.startScene') }}</span>
              <select v-model="config.startSceneIndex" class="daw-select">
                <option v-for="scene in sceneOptions" :key="scene.sceneIndex" :value="scene.sceneIndex">
                  {{ scene.sceneTitle || scene.filename }}{{ scene.exists ? t('components.directorAutoWrite.existing') : '' }}
                </option>
              </select>
            </label>
            <label class="daw-check-row">
              <input v-model="config.autoReview" class="daw-check" type="checkbox" />
              <span class="daw-check-copy">
                <span class="daw-check-title">{{ t('components.directorAutoWrite.autoReview') }}</span>
                <span class="daw-check-desc">{{ t('components.directorAutoWrite.autoReviewHint') }}</span>
              </span>
            </label>
          </div>

          <!-- 覆盖警告 -->
          <details v-if="overwrites.length" class="daw-overwrite-row">
            <summary class="daw-overwrite-text">
              <ui-icon :component="TriangleAlert" :size="13" class="daw-row-icon daw-icon--warning" />
              {{ t('components.directorAutoWrite.overwriteWarning', { count: overwrites.length }) }}
            </summary>
            <ul>
              <li v-for="scene in overwrites" :key="scene.chapterIndex + '/' + scene.sceneIndex">
                {{ scene.chapterIndex + 1 }}.{{ scene.sceneIndex + 1 }} · {{ scene.filename }}
                <small v-if="scene.recovery"> · {{ t('writeRecovery.'+scene.recovery) }}</small>
              </li>
            </ul>
          </details>

          <!-- 启动失败提示（手动触发 success:false 时展示，不静默） -->
          <div v-if="startError" class="daw-error-row">
            <ui-icon :component="CircleAlert" :size="13" class="daw-row-icon daw-icon--danger" />
            <span class="daw-error-text">{{ startError }}</span>
          </div>

          <!-- 启动按钮 -->
          <div class="daw-start-row">
            <button
              class="daw-action-btn daw-action-btn--primary daw-action-btn--large"
              :disabled="starting || !autoWriteState || !sceneOptions.length"
              @click="handleStart"
            >
              <ui-icon v-if="starting" :component="RotateCw" :size="16" class="daw-spin" />
              <ui-icon v-else :component="Play" :size="16" />
              <span>{{ starting ? t('components.directorAutoWrite.starting') : overwrites.length ? t('components.directorAutoWrite.overwriteStart') : t('components.directorAutoWrite.startAutoWrite') }}</span>
            </button>
          </div>
        </div>

        <!-- ===== 运行阶段 ===== -->
        <div v-else>
          <!-- 项目名 -->
          <div class="daw-project-row">
            <ui-icon :component="FolderOpen" :size="13" class="daw-project-icon" />
            <span class="daw-project-name">{{ store.currentTask?.projectName ?? '—' }}</span>
          </div>

          <!-- 进度条 -->
          <div class="daw-progress-wrap">
            <div class="daw-progress-meta">
              <span class="daw-progress-label">{{ chapterProgressText }}</span>
              <span class="daw-progress-pct">{{ progressPercent }}%</span>
            </div>
            <div class="daw-progress-track">
              <div
                class="daw-progress-fill"
                :class="{ 'is-paused': snapshot?.status === 'chapter_paused' }"
                :style="{ width: progressPercent + '%' }"
              />
            </div>
          </div>

          <!-- 当前场景 -->
          <Transition name="daw-row-fade" mode="out-in">
            <div v-if="snapshot?.currentSceneTitle && snapshot?.status === 'running'" class="daw-scene-row">
              <ui-icon :component="FileText" :size="13" class="daw-row-icon" />
              <span class="daw-scene-text">{{ snapshot.currentSceneTitle }}</span>
            </div>
          </Transition>

          <Transition name="daw-row-fade" mode="out-in">
            <div v-if="snapshot?.phase && snapshot?.status === 'running'" class="daw-phase-row">
              <ui-icon :component="snapshot?.phaseEvent?.includes('failed') ? CircleAlert : Search" :size="13" class="daw-row-icon" />
              <span class="daw-phase-text">
                {{ lifecycleStatusText }}
              </span>
            </div>
          </Transition>

          <Transition name="daw-row-fade" mode="out-in">
            <div v-if="snapshot?.status === 'running' && snapshot?.phaseError" class="daw-error-row daw-error-row--recoverable">
              <ui-icon :component="CircleAlert" :size="13" class="daw-row-icon daw-icon--danger" />
              <span class="daw-error-text">{{ snapshot.phaseError }}</span>
            </div>
          </Transition>

          <Transition name="daw-row-fade" mode="out-in">
            <div v-if="snapshot?.status === 'running' && snapshot?.phaseEvent === 'tool_succeeded' && snapshot?.phaseResult" class="daw-saved-row">
              <ui-icon :component="CircleCheck" :size="13" class="daw-row-icon daw-icon--success" />
              <span class="daw-saved-text">{{ snapshot.phaseResult }}</span>
            </div>
          </Transition>

          <!-- 本场落盘统计（事后统计，非流式测速：工具调用是非流式的，一次性落盘） -->
          <Transition name="daw-row-fade" mode="out-in">
            <div
              v-if="showSceneStats"
              class="daw-streaming-row"
            >
              <span class="daw-streaming-stats">
                {{ t('components.directorAutoWrite.sceneStats', { chars: snapshot?.lastSceneChars ?? 0, speed: snapshot?.lastSceneSpeed ?? 0, elapsed: snapshot?.lastSceneElapsed ?? 0 }) }}
              </span>
              <span class="daw-streaming-preview">{{ snapshot?.lastScenePreview }}</span>
            </div>
          </Transition>

          <!-- 旧服务端只有最后写入的文件名。 -->
          <Transition name="daw-row-fade" mode="out-in">
            <div v-if="!receipts.length && snapshot?.lastSavedFilename" class="daw-saved-row">
              <ui-icon :component="CircleCheck" :size="13" class="daw-row-icon daw-icon--success" />
              <span class="daw-saved-text">{{ snapshot.lastSavedFilename }}</span>
            </div>
          </Transition>

          <div v-if="continueError" role="alert" class="daw-error-row">{{ continueError }}</div>
          <!-- 错误提示 -->
          <Transition name="daw-row-fade" mode="out-in">
            <div v-if="store.currentTask?.controlFailed" class="daw-error-row" role="alert">
              <span class="daw-error-text">{{ t('components.directorAutoWrite.controlFailed') }}</span>
            </div>
          </Transition>
          <Transition name="daw-row-fade" mode="out-in">
            <div v-if="snapshot?.lastError" class="daw-error-row">
              <ui-icon :component="CircleAlert" :size="13" class="daw-row-icon daw-icon--danger" />
              <span class="daw-error-text">{{ snapshot.lastError }}</span>
            </div>
          </Transition>

          <!-- 分割线 -->
          <div class="daw-divider" />

          <!-- 底部操作区 -->
          <div class="daw-footer">
            <span class="daw-hint">
              <ui-icon :component="Info" :size="12" class="daw-hint-icon" />
              {{ t('components.directorAutoWrite.switchProjectHint') }}
            </span>
            
            <button
              v-if="snapshot?.status === 'running'"
              class="daw-action-btn daw-action-btn--danger"
              :class="{ 'is-loading': pausing }"
              :disabled="pausing"
              @click="handlePause"
            >
              <ui-icon v-if="pausing" :component="RotateCw" :size="14" class="daw-spin" />
              <ui-icon v-else :component="Square" :size="14" />
              <span>{{ pausing ? t('components.directorAutoWrite.stopping') : t('components.directorAutoWrite.stopWriting') }}</span>
            </button>

            <template v-else-if="snapshot?.status === 'chapter_paused'">
              <button
                class="daw-action-btn daw-action-btn--primary"
                :class="{ 'is-loading': continuing }"
                :disabled="continuing"
                @click="handleContinue"
              >
                <ui-icon v-if="continuing" :component="RotateCw" :size="14" class="daw-spin" />
                <ui-icon v-else :component="Play" :size="14" />
                <span>{{ continuing ? t('components.directorAutoWrite.continuing') : t('components.directorAutoWrite.continueNextChapter') }}</span>
              </button>
              <button
                class="daw-action-btn"
                @click="handleDismiss"
              >
                <ui-icon :component="CircleX" :size="14" />
                <span>{{ t('components.directorAutoWrite.closePanel') }}</span>
              </button>
            </template>
            
            <button
              v-else
              class="daw-action-btn daw-action-btn--primary"
              @click="handleDismiss"
            >
              <ui-icon :component="CircleX" :size="14" />
              <span>{{ t('components.directorAutoWrite.closePanel') }}</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  </Transition>
</template>

<script setup lang="ts">
import { computed, ref, reactive, watch, onMounted, onUnmounted } from 'vue';
import { UiIcon } from '@/components/controls';
import { CircleAlert, CircleCheck, CircleX, FileText, FolderOpen, Info, Play, RotateCw, Search, Square, SquarePen, TriangleAlert, X } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import { mergeSavedScenes, useDirectorAutoWriteStore } from '@/components/stores/directorAutoWriteStore';
import { getToolNameLabelKey } from '@/components/stores/chat/toolUi';
import { useProjectStore } from '@/components/stores/projectStore';
import { fetchWithAuth } from '@/services/apiClient';
import SparkLoaderAnimation from '@/components/share/SparkLoaderAnimation.vue';
import SparkSegment from '@/components/share/SparkSegment.vue';
import bus from '@/eventBus';

const { t } = useI18n();

const store = useDirectorAutoWriteStore();
const projectStore = useProjectStore();
const pausing = ref(false);
const continuing = ref(false);
const continueError = ref('');

// ── Setup 阶段状态 ──

/** 是否显示 setup 面板（手动触发入口） */
const setupVisible = ref(false);

/** 启动中 */
const starting = ref(false);

/** 配置表单 */
const initialConfig = () => ({
  mode: 'chapter_by_chapter',
  startChapterIndex: 0,
  startSceneIndex: 0,
  autoReview: false,
});
const config = reactive(initialConfig());

/** 大纲数据（setup 阶段加载） */
const autoWriteState = ref<Record<string, unknown> | null>(null);

/** 章节选项列表 */
const chapterOptions = computed(() => {
  const chapters = (autoWriteState.value?.chapterFiles as Array<{ chapterIndex: number; chapterTitle: string }>) ?? [];
  return chapters.map(ch => ({
    value: ch.chapterIndex,
    label: `#${ch.chapterIndex + 1} ${ch.chapterTitle}`,
  }));
});

const orderedScenes = computed(() => getOrderedSceneFiles());
const sceneOptions = computed(() => orderedScenes.value.filter(scene => scene.chapterIndex === config.startChapterIndex));
const overwrites = computed(() => orderedScenes.value.filter(scene => {
  if (!scene.exists) return false;
  if (scene.chapterIndex === config.startChapterIndex) return scene.sceneIndex >= config.startSceneIndex;
  return config.mode === 'continuous_write' && scene.chapterIndex > config.startChapterIndex;
}));

/** 恢复摘要 */
const resumeSummary = computed(() => {
  const s = autoWriteState.value;
  if (!s || s.status === 'idle') return '';
  if (s.status === 'running' || s.status === 'chapter_paused') {
    return t('components.directorAutoWrite.resumeRunning', { chapter: ((s.nextChapterIndex as number) ?? 0) + 1 });
  }
  if (s.status === 'interrupted') {
    return t('components.directorAutoWrite.resumeInterrupted', { chapter: ((s.availableResumeChapterIndex as number) ?? 0) + 1 });
  }
  if (s.status === 'error') {
    return t('components.directorAutoWrite.resumeError', { error: s.lastError || '' });
  }
  return '';
});

/** 恢复操作列表 */
const resumeActions = computed(() => {
  const s = autoWriteState.value;
  if (!s) return [];
  const actions: Array<{ key: string; label: string; chapterIndex: number; sceneIndex: number }> = [];
  if (s.availableResumeChapterIndex != null && (s.availableResumeChapterIndex as number) >= 0) {
    const chapterIndex = s.availableResumeChapterIndex as number;
    const sceneIndex = typeof s.availableResumeSceneIndex === 'number'
      ? s.availableResumeSceneIndex as number
      : (typeof s.currentSceneIndex === 'number' && s.currentChapterIndex === chapterIndex ? s.currentSceneIndex as number : 0);
    if (!orderedScenes.value.some(row => row.chapterIndex === chapterIndex && row.sceneIndex === sceneIndex)) return [];
    actions.push({
      key: 'resume',
      label: sceneIndex > 0
        ? t('components.directorAutoWrite.resumeFromScene', { chapter: chapterIndex + 1, scene: sceneIndex + 1 })
        : t('components.directorAutoWrite.resumeFromChapter', { chapter: chapterIndex + 1 }),
      chapterIndex,
      sceneIndex,
    });
  }
  return actions;
});

type ScenePlanItem = {
  chapterIndex: number;
  sceneIndex: number;
  sceneTitle?: string;
  filename: string;
  exists?: boolean;
  recovery?: 'changed'|'verified'|'missing'|'existing'|'unchecked'|'pending'|'ambiguous';
};

type StartAction = {
  key: string;
  label: string;
  chapterIndex: number;
  sceneIndex: number;
};

function getOrderedSceneFiles(): ScenePlanItem[] {
  const sceneFiles = (autoWriteState.value?.sceneFiles as ScenePlanItem[] | undefined) ?? [];
  return sceneFiles
    .filter((item) => typeof item.chapterIndex === 'number' && typeof item.sceneIndex === 'number')
    .slice()
    .sort((a, b) => {
      const ac = Number(a.chapterIndex ?? 0);
      const bc = Number(b.chapterIndex ?? 0);
      if (ac !== bc) return ac - bc;
      return Number(a.sceneIndex ?? 0) - Number(b.sceneIndex ?? 0);
    });
}

const verifiedPlan = computed(()=>orderedScenes.value.some(scene=>scene.recovery));
const existingCount = computed(()=>orderedScenes.value.filter(scene=>scene.exists).length);
const attention = computed(()=>orderedScenes.value.filter(scene=>scene.recovery &&
  ['missing','changed','unchecked','ambiguous'].includes(scene.recovery)));
const orphaned = computed(()=>{
  if (!showSetup.value || !verifiedPlan.value) return [];
  const known=new Set(orderedScenes.value.map(scene=>scene.chapterIndex+'/'+scene.sceneIndex));
  return receipts.value.filter(item=>!known.has(item.chapterIndex+'/'+item.sceneIndex));
});
const gap = computed(()=>{
  const scenes=orderedScenes.value;
  const index=scenes.findIndex(scene=>!scene.exists);
  return index>=0 && scenes.slice(index+1).some(scene=>scene.exists) ? scenes[index] : undefined;
});

const currentProgressAction = computed<StartAction | null>(() => {
  if (gap.value || attention.value.length || orphaned.value.length) return null;
  const scenes = orderedScenes.value;
  if (!scenes.length) return null;

  let latestExistingIndex = -1;
  scenes.forEach((scene, index) => {
    if (scene.exists) latestExistingIndex = index;
  });
  if (latestExistingIndex < 0) return null;

  const nextScene = scenes[latestExistingIndex + 1];
  if (!nextScene) return null;

  const chapterIndex = Number(nextScene.chapterIndex ?? 0);
  const sceneIndex = Number(nextScene.sceneIndex ?? 0);
  return {
    key: 'current-progress',
    label: t('components.directorAutoWrite.startFromCurrentProgress', { chapter: chapterIndex + 1, scene: sceneIndex + 1 }),
    chapterIndex,
    sceneIndex,
  };
});

const currentProgressSummary = computed(() => {
  const action = currentProgressAction.value;
  if (!action) return '';
  return t('components.directorAutoWrite.currentProgressDetected', {
    chapter: action.chapterIndex + 1,
    scene: action.sceneIndex + 1,
  });
});

// ── 可见性与阶段 ──

/** 遮罩可见：运行/暂停/报错都要保留，报错必须可见不能直接卸载 */
const visible = computed(() => {
  if (setupVisible.value) return true;
  const status = store.currentTask?.snapshot.status;
  return status === 'running' || status === 'chapter_paused' || status === 'error';
});

/** 是否显示 setup 阶段 */
const showSetup = computed(() => setupVisible.value);

/** 是否显示本场落盘统计（scene_completed 事后统计，非流式测速；两种触发一致） */
const showSceneStats = computed(() => {
  const task = store.currentTask;
  if (!task) return false;
  if (task.snapshot.status !== 'running') return false;
  return Number(task.snapshot.lastSceneChars || 0) > 0
    || Boolean(task.snapshot.lastScenePreview);
});

const snapshot = computed(() => store.currentTask?.snapshot ?? null);
const receipts = computed(() => showSetup.value
  ? mergeSavedScenes([], autoWriteState.value?.savedScenes)
  : snapshot.value?.savedScenes ?? []);
const savedChars = computed(() => receipts.value
  .reduce((sum, row) => sum + row.chars, 0).toLocaleString());

const prewriteToolLabel = computed(() => {
  const toolName = String(snapshot.value?.phaseToolName || '').trim();
  if (!toolName) return '';
  const labelKey = getToolNameLabelKey(toolName);
  return labelKey ? t(labelKey) : toolName;
});

const lifecycleStatusText = computed(() => {
  const s = snapshot.value;
  if (!s) return '';
  const attempt = s.phaseAttempt || 0;
  const max = s.phaseMaxAttempts || 0;
  const attemptParams = { attempt, max };
  // 调研轮次计数只属于 prewrite：attempt/max 永远读作“第几次调研请求”，
  // 落盘本身是单次原子写入，不带计数。writeStarted 置位前的一切都是调研。
  const isResearch = !s.writeStarted;
  if (s.phaseEvent === 'model_request_started') {
    return isResearch
      ? t('components.directorAutoWrite.researchRequestRunning', attemptParams)
      : t('components.directorAutoWrite.writingStatus');
  }
  if (s.phaseEvent === 'model_request_succeeded') {
    return isResearch
      ? t('components.directorAutoWrite.researchRequestSucceeded', attemptParams)
      : t('components.directorAutoWrite.writingStatus');
  }
  if (s.phaseEvent === 'model_request_failed') {
    return t('components.directorAutoWrite.modelRequestFailed', attemptParams);
  }
  if (s.phaseEvent === 'tool_started') {
    // 落盘工具（创建分组目录 / 落盘正文）不带轮次计数：单次原子写入。
    if (s.phaseToolName === 'create_chapter' || s.phaseToolName === 'create_or_rewrite_script') {
      return t('components.directorAutoWrite.toolRunning', { tool: prewriteToolLabel.value });
    }
    return t('components.directorAutoWrite.toolRunning', { tool: prewriteToolLabel.value });
  }
  if (s.phaseEvent === 'tool_succeeded') {
    return t('components.directorAutoWrite.toolSucceeded', { tool: prewriteToolLabel.value });
  }
  if (s.phaseEvent === 'tool_failed_retrying') {
    return t('components.directorAutoWrite.toolFailedRetrying', {
      tool: prewriteToolLabel.value,
      attempt,
      max,
    });
  }
  if (s.phaseEvent === 'tool_failed') {
    return t('components.directorAutoWrite.toolFailed', { tool: prewriteToolLabel.value });
  }
  return s.phase === 'prewrite'
    ? t('components.directorAutoWrite.prewriteStatus')
    : t('components.directorAutoWrite.writingStatus');
});

/** 章节进度文本 */
const chapterProgressText = computed(() => {
  const s = snapshot.value;
  if (!s) return t('components.directorAutoWrite.preparing');
  const total = s.totalChapters ?? '?';
  const cur = s.currentChapterIndex !== null ? s.currentChapterIndex + 1 : '—';
  const title = s.currentChapterTitle ? ` · ${s.currentChapterTitle}` : '';
  return t('components.directorAutoWrite.chapterProgress', { current: cur, total, title });
});

/** 进度百分比（基于场景精细计算，保留1位小数） */
const progressPercent = computed(() => {
  const s = snapshot.value;
  if (!s || !s.totalScenes) return 0;
  const completed = s.completedScenes ?? 0;
  return Math.min(100, Math.round((completed / s.totalScenes) * 1000) / 10);
});

// ── 操作方法 ──

/** 打开 setup 面板（由 OutlineEditor 调用） */
async function openSetup(): Promise<void> {
  autoWriteState.value = null;
  startError.value = '';
  config.startChapterIndex = 0;
  config.startSceneIndex = 0;
  setupVisible.value = true;
  // 加载大纲和状态
  const proj = projectStore.currentProject;
  if (!proj) return;
  try {
    const response = await fetchWithAuth(`/api/outline/${encodeURIComponent(proj)}/auto-write-state?verify_saved=true`);
    if (!response.ok) throw new Error('读取自动写作进度失败');
    const state = await response.json();
    if (!setupVisible.value || proj !== projectStore.currentProject) return;
    autoWriteState.value = state;
  } catch {
    if (setupVisible.value && proj === projectStore.currentProject) {
      startError.value = t('components.directorAutoWrite.setupFailed');
    }
  }
}

watch(() => projectStore.currentProject, () => {
  setupVisible.value = false;
  Object.assign(config, initialConfig());
  autoWriteState.value = null;
  startError.value = '';
});

/** 手动启动失败信息（startManualWrite 返回 success:false 时展示，不静默） */
const startError = ref('');

async function handleStart(): Promise<void> {
  const proj = projectStore.currentProject;
  if (!proj || !autoWriteState.value || starting.value ||
      !sceneOptions.value.some(scene => scene.sceneIndex === config.startSceneIndex)) return;
  starting.value = true;
  startError.value = '';
  try {
    const result = await store.startManualWrite(proj, {
      mode: config.mode,
      startChapterIndex: config.startChapterIndex,
      startSceneIndex: config.startSceneIndex,
      autoReview: config.autoReview,
    });
    if (proj !== projectStore.currentProject) return;
    if (result.success) {
      setupVisible.value = false;
    } else {
      startError.value = result.error || '';
    }
  } finally {
    starting.value = false;
  }
}

function setOrigin(action: { chapterIndex: number; sceneIndex?: number }): void {
  config.startChapterIndex = action.chapterIndex;
  config.startSceneIndex = action.sceneIndex ?? 0;
}
function startFromAction(action: { chapterIndex: number; sceneIndex?: number }): void {
  if (starting.value) return;
  setOrigin(action);
  // 有历史回执差异或前序空缺时，快捷键只定位，不直接启动模型调用。
  if (!overwrites.value.length && !attention.value.length && !orphaned.value.length && !gap.value) void handleStart();
}

function restartFromBeginning(): void {
  startFromAction({ chapterIndex: 0 });
}

watch([() => store.currentTask, () => snapshot.value?.runId], () => { continueError.value = ''; });

async function handleContinue(): Promise<void> {
  const task = store.currentTask;
  if (!task || continuing.value) return;
  const { nextChapterIndex, mode, autoReviewEnabled } = task.snapshot;
  if (nextChapterIndex == null) {
    continueError.value = t('components.directorAutoWrite.controlFailed');
    return;
  }
  continuing.value = true;
  continueError.value = '';
  try {
    const result = await store.startManualWrite(task.projectName, {
      mode, startChapterIndex: nextChapterIndex, startSceneIndex: 0, autoReview: autoReviewEnabled === true,
    });
    if (!result.success && store.currentTask === task) {
      continueError.value = result.error || t('components.directorAutoWrite.controlFailed');
    }
  } finally {
    continuing.value = false;
  }
}

async function handlePause(): Promise<void> {
  const proj = store.currentTask?.projectName;
  if (!proj) return;
  pausing.value = true;
  try {
    await store.requestPause(proj);
  } finally {
    pausing.value = false;
  }
}

function handleDismiss(): void {
  if (setupVisible.value) {
    setupVisible.value = false;
    return;
  }
  const proj = store.currentTask?.projectName;
  if (proj) {
    store.dismissTask(proj);
  }
}

// ── 完成时自动关闭面板 ──
watch(
  [() => store.currentTask, () => snapshot.value?.status, () => snapshot.value?.runId],
  ([task, status, runId], _, onCleanup) => {
    if (!task || status !== 'complete') return;
    const timer = setTimeout(() => {
      if (store.currentTask === task && task.snapshot.runId === runId && task.snapshot.status === 'complete') {
        void store.dismissTask(task.projectName);
      }
    }, 2000);
    onCleanup(() => clearTimeout(timer));
  },
);

// 暴露 openSetup 供外部组件调用
defineExpose({ openSetup });

// ── 事件监听 ──
onMounted(() => {
  bus.on('open-auto-write-setup', () => {
    openSetup();
  });
});
onUnmounted(() => {
  bus.off('open-auto-write-setup');
});
</script>

<style scoped>
/* ── 顶层容器：固定定位占满全屏，低于顶部栏但高于聊天面板 ── */
.daw-overlay {
  position: fixed;
  inset: 0;
  top: 60px; /* 桌面端：为顶部 TitleBar 保留完全清晰的空间 */
  z-index: 2000; /* TitleBar(9999) 位于其上；聊天浮窗位于其下 */
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

/* ── 全局遮罩背景 ── */
.daw-backdrop {
  position: absolute;
  inset: 0;
  background: rgba(10, 10, 18, 0.72);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
  z-index: 1;
}

/* ── 中央卡片 ── */
.daw-card {
  position: relative;
  z-index: 2;
  width: 100%;
  max-width: 440px;
  background: var(--spark-panel-bg);
  border: 1px solid var(--spark-border);
  border-radius: var(--spark-radius-lg);
  padding: 24px 28px 24px;
  box-shadow:
    var(--spark-shadow-lg),
    0 0 0 1px color-mix(in srgb, var(--spark-primary), transparent 86%),
    inset 0 1px 0 color-mix(in srgb, white, transparent 92%);
  max-height: 94dvh;
  overflow-y: auto;
}

/* ── 角落动画装饰 ── */
.daw-card .daw-loader-anim {
  position: absolute;
  top: 10px;
  right: 10px;
  width: 84px;
  pointer-events: none;
  opacity: 0.85;
  z-index: 1; /* 在卡片底色之上，文字之下 */
}


/* ── 标题行 ── */
.daw-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
  gap: 8px;
}

.daw-header-left {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.daw-icon-wrap {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 10px;
  background: var(--spark-primary-container);
  color: var(--spark-primary);
  flex-shrink: 0;
}

.daw-pen-icon {
  animation: dawPenRock 2.4s ease-in-out infinite;
}

@keyframes dawPenRock {
  0%, 100% { transform: rotate(-8deg); }
  50%       { transform: rotate(8deg); }
}

.daw-title {
  font-size: var(--spark-fs-lg);
  font-weight: 600;
  color: var(--spark-text);
  white-space: nowrap;
}

/* ── 脉动点 ── */
.daw-dot-pulse {
  display: flex;
  align-items: center;
  gap: 3px;
  flex-shrink: 0;
  margin-top: 4px;
}

.daw-dot-pulse span {
  display: block;
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: var(--spark-primary);
  animation: dawDot 1.4s ease-in-out infinite;
}

.daw-dot-pulse span:nth-child(2) { animation-delay: 0.2s; }
.daw-dot-pulse span:nth-child(3) { animation-delay: 0.4s; }

@keyframes dawDot {
  0%, 80%, 100% { opacity: 0.25; transform: scale(0.8); }
  40%            { opacity: 1;    transform: scale(1); }
}

/* ── 状态徽章 ── */
.daw-badge {
  font-size: var(--spark-fs-xs);
  font-weight: 600;
  padding: 4px 10px;
  border-radius: 20px;
  flex-shrink: 0;
  letter-spacing: 0.02em;
}

.daw-badge--running {
  background: color-mix(in srgb, var(--spark-success), transparent 82%);
  color: var(--spark-success);
}
.daw-badge--paused {
  background: color-mix(in srgb, var(--spark-warning), transparent 82%);
  color: var(--spark-warning);
}
.daw-badge--success {
  background: color-mix(in srgb, var(--spark-primary), transparent 82%);
  color: var(--spark-primary);
}
.daw-badge--error {
  background: var(--spark-danger-bg);
  color: var(--spark-danger);
}

/* ── 项目名 ── */
.daw-project-row {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 20px;
}

.daw-project-icon {
  color: var(--spark-text-muted);
  flex-shrink: 0;
}

.daw-project-name {
  font-size: var(--spark-fs-sm);
  color: var(--spark-text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* ── 进度区 ── */
.daw-progress-wrap {
  margin-bottom: 16px;
}

.daw-progress-meta {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 8px;
}

.daw-progress-label {
  font-size: var(--spark-fs-sm);
  color: var(--spark-text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  flex: 1;
  min-width: 0;
  margin-right: 8px;
}

.daw-progress-pct {
  font-size: var(--spark-fs-md);
  font-weight: 700;
  color: var(--spark-primary);
  flex-shrink: 0;
}

.daw-progress-track {
  height: 6px;
  border-radius: 99px;
  background: color-mix(in srgb, var(--spark-primary), transparent 85%);
  overflow: hidden;
}

.daw-progress-fill {
  height: 100%;
  border-radius: 99px;
  background: linear-gradient(
    90deg,
    var(--spark-primary-dim),
    var(--spark-primary)
  );
  transition: width 0.8s cubic-bezier(0.22, 1, 0.36, 1);
  position: relative;
}

.daw-progress-fill.is-paused {
  background: linear-gradient(
    90deg,
    color-mix(in srgb, var(--spark-warning), black 20%),
    var(--spark-warning)
  );
}

.daw-progress-fill::after {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 40px;
  background: linear-gradient(90deg, transparent, rgba(255,255,255,0.25));
  animation: dawShimmer 2s ease-in-out infinite;
}

@keyframes dawShimmer {
  0%   { opacity: 0; transform: translateX(-40px); }
  50%  { opacity: 1; }
  100% { opacity: 0; transform: translateX(80px); }
}

/* ── 数据行通用 ── */
.daw-scene-row,
.daw-phase-row,
.daw-saved-row,
.daw-error-row {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  font-size: var(--spark-fs-sm);
  margin-bottom: 8px;
  padding: 8px 10px;
  border-radius: 8px;
  line-height: 1.5;
}

.daw-row-icon {
  flex-shrink: 0;
  margin-top: 2px;
  color: var(--spark-text-muted);
}

.daw-icon--success { color: var(--spark-success); }
.daw-icon--danger  { color: var(--spark-danger); }

/* 当前场景行 */
.daw-scene-row {
  background: var(--spark-primary-container);
  border-left: 3px solid var(--spark-primary);
}

.daw-scene-text {
  color: var(--spark-text);
  flex: 1;
  min-width: 0;
  word-break: break-all;
}

/* 保存行 */
.recovery {font-size:14px;line-height:1.6;color:var(--spark-text)}
.recovery summary {cursor:pointer;color:var(--spark-revision-mark)}
.recovery p {margin-block:6px;color:var(--spark-text-muted)}
.recovery ol {margin:0;padding:0;list-style:none;max-height:25dvh;overflow:auto}
.recovery li {border-top:1px dashed var(--spark-revision-rule)}
.recovery button {display:flex;align-items:center;gap:12px;justify-content:space-between;width:100%;background:none;color:inherit;border:0;
  padding:8px 4px;text-align:start;cursor:pointer;font:inherit;overflow-wrap:anywhere}
.recovery button:hover {background:linear-gradient(105deg,var(--spark-revision-wash),transparent)}
.recovery small {flex:none;color:var(--spark-revision-mark)}
.recovery .pending small,.recovery .existing small {color:var(--spark-text-muted)}
.recovery :is(.missing,.changed,.unchecked,.ambiguous) small {font-weight:700;text-decoration:underline dotted;text-underline-offset:4px}
.daw-receipts {
  margin-bottom: 10px;
  padding: 8px 12px;
  border-radius: 8px;
  font-size: 13px;
  background: color-mix(in srgb, var(--spark-success), transparent 90%);
}

.daw-overwrite-row summary, .daw-receipts summary { cursor: pointer; }
.daw-overwrite-row ul, .daw-receipts ol { margin: 6px 0 0; padding: 0; max-height: min(18vh, 144px); overflow: auto; }
.daw-receipts li {
  display: grid;
  grid-template-columns: auto 1fr auto;
  gap: 10px;
  padding: 4px 0;
  overflow-wrap: anywhere;
  font-variant-numeric: tabular-nums;
}

.daw-saved-row {
  background: color-mix(in srgb, var(--spark-success), transparent 90%);
}

.daw-saved-text {
  color: color-mix(in srgb, var(--spark-success), var(--spark-text) 20%);
  flex: 1;
  min-width: 0;
  word-break: break-all;
}

/* 错误行 */
.daw-error-row {
  background: var(--spark-danger-bg);
  border-left: 3px solid var(--spark-danger);
}

.daw-error-text {
  color: var(--spark-danger);
  flex: 1;
  min-width: 0;
  word-break: break-all;
}

/* ── 分割线 ── */
.daw-divider {
  height: 1px;
  background: var(--spark-border);
  margin: 16px 0;
}

/* ── 底部 ── */
.daw-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.daw-hint {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: var(--spark-fs-xs);
  color: var(--spark-text-muted);
  min-width: 0;
  flex: 1;
}

.daw-hint-icon {
  flex-shrink: 0;
  opacity: 0.7;
}

/* 底部操作按钮 */
.daw-action-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 14px;
  border-radius: 8px;
  border: 1px solid var(--spark-border);
  font-size: var(--spark-fs-sm);
  font-weight: 500;
  cursor: pointer;
  flex-shrink: 0;
  transition:
    background 0.2s ease,
    border-color 0.2s ease,
    color 0.2s ease,
    box-shadow 0.2s ease,
    transform 0.15s ease;
  font-family: var(--spark-font);
}

.daw-action-btn--danger {
  background: transparent;
  color: var(--spark-text-muted);
}
.daw-action-btn--danger:hover:not(:disabled) {
  border-color: var(--spark-danger);
  color: var(--spark-danger);
  background: var(--spark-danger-bg);
  box-shadow: 0 0 12px color-mix(in srgb, var(--spark-danger), transparent 75%);
  transform: translateY(-1px);
}

.daw-action-btn--primary {
  background: var(--spark-primary-container);
  color: var(--spark-primary);
  border-color: var(--spark-primary);
}
.daw-action-btn--primary:hover:not(:disabled) {
  background: var(--action-paper);
  color: var(--action-ink);
  border: 1px solid var(--action-edge);
  box-shadow: 0 4px 12px color-mix(in srgb, var(--spark-primary), transparent 60%);
  transform: translateY(-1px);
}

.daw-action-btn:active:not(:disabled) {
  transform: scale(0.96);
}

.daw-action-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.daw-action-btn.is-loading {
  opacity: 0.8;
  cursor: wait;
}

/* 旋转 loader */
.daw-spin {
  animation: dawSpin 0.8s linear infinite;
}

@keyframes dawSpin {
  to { transform: rotate(360deg); }
}

/* ── 进出场动画 ── */
.daw-slide-enter-active {
  transition: opacity 0.35s ease;
}
.daw-slide-leave-active {
  transition: opacity 0.25s ease;
}
.daw-slide-enter-from,
.daw-slide-leave-to {
  opacity: 0;
}

.daw-slide-enter-active .daw-card {
  transition: transform 0.4s cubic-bezier(0.22, 1, 0.36, 1);
}
.daw-slide-leave-active .daw-card {
  transition: transform 0.25s cubic-bezier(0.55, 0, 1, 0.45);
}
.daw-slide-enter-from .daw-card {
  transform: translateY(20px) scale(0.95);
}
.daw-slide-leave-to .daw-card {
  transform: translateY(14px) scale(0.97);
}

/* ── 数据行淡入动画 ── */
.daw-row-fade-enter-active,
.daw-row-fade-leave-active {
  transition: opacity 0.3s ease, transform 0.3s ease;
}
.daw-row-fade-enter-from,
.daw-row-fade-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

/* ── Setup 卡片加宽 ── */
.daw-card--setup {
  max-width: 480px;
}

/* ── 关闭按钮 ── */
.daw-close-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 8px;
  border: 1px solid var(--spark-border);
  background: transparent;
  color: var(--spark-text-muted);
  cursor: pointer;
  flex-shrink: 0;
  transition: background 0.2s ease, color 0.2s ease, border-color 0.2s ease;
}
.daw-close-btn:hover {
  background: var(--spark-danger-bg);
  border-color: var(--spark-danger);
  color: var(--spark-danger);
}

/* ── Setup 阶段 ── */
.daw-setup {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

/* ── 恢复提示行 ── */
.daw-resume-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 12px;
  border-radius: 8px;
  background: color-mix(in srgb, var(--spark-warning), transparent 88%);
  border-left: 3px solid var(--spark-warning);
}
.daw-icon--warning { color: var(--spark-warning); }
.daw-resume-content {
  flex: 1;
  min-width: 0;
}
.daw-resume-text {
  font-size: var(--spark-fs-sm);
  color: var(--spark-text);
  line-height: 1.5;
}
.daw-resume-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}

/* ── 配置表单 ── */
.daw-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.daw-form-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.daw-form-label {
  font-size: var(--spark-fs-xs);
  font-weight: 600;
  color: var(--spark-text-muted);
  letter-spacing: 0.02em;
}
.daw-select {
  width: 100%;
  height: 34px;
  padding: 0 10px;
  border-radius: 8px;
  border: 1px solid var(--spark-border);
  background: var(--spark-panel-bg);
  color: var(--spark-text);
  font-size: var(--spark-fs-sm);
  font-family: var(--spark-font);
  cursor: pointer;
  outline: none;
  transition: border-color 0.2s ease;
}
.daw-select:focus {
  border-color: var(--spark-primary);
}

.daw-phase-row {
  background: var(--spark-surface-variant);
  border-left: 3px solid var(--spark-info);
}

.daw-phase-text {
  color: var(--spark-text-secondary);
}

.daw-check-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 12px;
  border: 1px solid var(--spark-border);
  border-radius: 8px;
  background: color-mix(in srgb, var(--spark-primary), transparent 94%);
  cursor: pointer;
}

.daw-check {
  width: 16px;
  height: 16px;
  margin: 2px 0 0;
  accent-color: var(--spark-primary);
  flex-shrink: 0;
}

.daw-check-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.daw-check-title {
  font-size: var(--spark-fs-sm);
  font-weight: 600;
  color: var(--spark-text);
}

.daw-check-desc {
  font-size: var(--spark-fs-xs);
  line-height: 1.45;
  color: var(--spark-text-muted);
}

/* ── 覆盖警告 ── */
.daw-overwrite-row {
  overflow-wrap: anywhere;
  padding: 8px 10px;
  border-radius: 8px;
  background: color-mix(in srgb, var(--spark-warning), transparent 90%);
  font-size: var(--spark-fs-sm);
  color: var(--spark-warning);
}

/* ── 启动按钮行 ── */
.daw-start-row {
  display: flex;
  justify-content: center;
  padding-top: 4px;
}

/* ── 小按钮 ── */
.daw-action-btn--small {
  padding: 4px 10px;
  font-size: var(--spark-fs-xs);
  border-radius: 6px;
}
.daw-action-btn--large {
  padding: 10px 24px;
  font-size: var(--spark-fs-md);
  border-radius: 10px;
}

/* ── 实时流式预览 ── */
.daw-streaming-row {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px 12px;
  border-radius: 8px;
  background: color-mix(in srgb, var(--spark-primary), transparent 90%);
  border-left: 3px solid var(--spark-primary);
  margin-bottom: 8px;
  min-height: 78px; /* 固定三行高度：stats(18px) + gap(4px) + preview(3行×18px) + padding */
}
.daw-streaming-stats {
  font-size: var(--spark-fs-xs);
  font-weight: 600;
  color: var(--spark-primary);
  letter-spacing: 0.02em;
  flex-shrink: 0;
}
.daw-streaming-preview {
  font-size: var(--spark-fs-sm);
  color: var(--spark-text);
  line-height: 1.4;
  word-break: break-all;
  white-space: pre-wrap;
  height: calc(1.4em * 3); /* 固定三行 */
  overflow: hidden;
  text-overflow: ellipsis;
  opacity: 0.85;
}

/* ── 移动端适配 ── */
:global(html.viewport-mobile .daw-overlay) {
  top: calc(var(--mobile-header-height, 48px) + var(--sat, 0px)); /* 移动端：为 flow-header 保留空间，刚好不遮住标题栏 */
}

@media (max-width: 600px) {
  .daw-overlay {
    padding: 16px;
    align-items: flex-end; /* 移动端靠下 */
  }

  .daw-card {
    max-width: 100%;
    border-radius: 20px;
    padding: 24px 20px;
  }
}
</style>
