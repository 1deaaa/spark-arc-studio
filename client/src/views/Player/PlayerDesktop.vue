<template>
  <NovelPlayerReader v-if="novel && !loading && !error" :initial-data="novel" />
  <div v-else class="player-container" :class="{ loading, still, contrast: options.contrast }" :style="playerPresentationStyle">
    
    <!-- 0. 常驻免责标签（仅简体中文可见） -->
    <ZhOnlyTag type="disclaimer" class="persistent-disclaimer"><template v-if="disclaimerParts">{{ disclaimerParts.before }}<a :href="SPARKARC_GITHUB_URL" target="_blank" rel="noopener" class="disclaimer-brand-link">SparkArc</a>{{ disclaimerParts.after }}</template><template v-else>{{ t('views.player.desktop.zhDisclaimer') }}</template></ZhOnlyTag>

    <!-- 1. 背景层：氛围动画 -->
    <PlayerAmbient v-if="!still && !loading && !error" />
    <div v-else-if="!activeStageImageUrl && !stageBackgroundColor" class="quiet-sky" aria-hidden="true"></div>
    <ReadingOptions v-if="!loading && !error && !gameEnded" v-model="options"
      :reduced="reduced" :sample="displayedText.slice(0, 48)" />
    <transition name="fade-slow" :css="!still">
      <div v-if="activeStageImageUrl" class="presentation-bg-layer" :class="{ 'is-illustration': !!activeIllustrationUrl }" aria-hidden="true">
        <div class="presentation-bg-blur" :style="presentationBackgroundImageStyle"></div>
        <div class="presentation-bg-image" :style="presentationBackgroundImageStyle"></div>
        <div class="presentation-bg-vignette"></div>
      </div>
    </transition>

    <!-- 2. 加载界面 -->
    <transition name="fade">
      <div v-if="loading" class="screen loading-screen">
        <div class="loader-content">
          <svg class="feather-pen" viewBox="0 0 24 24" width="48" height="48" stroke="currentColor" stroke-width="1" fill="none" stroke-linecap="round" stroke-linejoin="round">
            <path d="M20.24 12.24a6 6 0 0 0-8.49-8.49L5 10.5V19h8.5z"></path>
            <line x1="16" y1="8" x2="2" y2="22"></line>
            <line x1="17.5" y1="15" x2="9" y2="15"></line>
          </svg>
          <p class="loading-text">{{ t('views.player.desktop.loadingStory') }}</p>
        </div>
      </div>
    </transition>

    <!-- 3. 错误界面 -->
    <transition name="fade">
      <div v-if="error" class="screen error-screen">
        <div class="error-content">
          <h3>{{ t('views.player.desktop.loadStoryFailed') }}</h3>
          <p>{{ error }}</p>
          <button class="btn-retry" @click="loadGame">{{ t('views.common.retry') }}</button>
        </div>
      </div>
    </transition>

    <!-- 4. 游戏主舞台 -->
    <transition name="fade-slow" :css="!still">
      <div v-if="!loading && !error && !gameEnded" ref="stageRef" class="game-stage" tabindex="0" :aria-label="t('playerReading.keys')" @click="handleStageClick">

        <!-- 场景翻页按钮（左上角） -->
        <div class="scene-book-nav" @click.stop>
          <BookNavButton
            :items="sceneNavItems"
            :current-id="sceneNavCurrentId"
            :panel-title="t('views.player.desktop.sceneNav')"
            :empty-hint="t('views.player.desktop.noScenesHint')"
            @select="handleSceneNavSelect"
            v-slot="{ close }"
          >
            <button v-if="forks.length" class="reconsider" type="button" @click="close(); historyPanel?.open()">
              <GitFork :size="16" />{{ t('forks.title') }}
            </button>
          </BookNavButton>
        </div>

        <button v-if="readAhead" class="read-ahead" type="button" @click.stop="skipRead"
          :title="t('playerReading.skipScope')" :aria-label="t('playerReading.skipRead',{ n:readAhead })">
          <ChevronsRight :size="17" aria-hidden="true" />{{ t('playerReading.skipRead',{ n:readAhead }) }}
        </button>

        <PlaytestCard v-if="playtest && currentDialogue && !showTitle && !isTyping" :key="playtest.snapshot"
          :snapshot="playtest" :scale="options.scale" :stories="storyData" :point="feedbackPoint" :capture="trail.capture" :recording="recording"
          @record="setRecording" @jump="jumpToFeedback" />

        <!-- 角色层 (预留) -->
        <div class="layer characters">
           <transition name="fade">
              <div v-if="currentCharacter" class="character-sprite" :class="`character-sprite--${currentCharacter.position}`">
                  <img :src="currentCharacter.url" :alt="currentCharacter.name" draggable="false" />
              </div>
           </transition>
        </div>

        <!-- 章节标题 -->
        <transition name="fade-slide-up" :css="!still">
            <div v-if="showTitle" class="chapter-title-overlay">
                <div class="title-content">
                  <span class="chapter-label">{{ t('views.player.desktop.chapterLabel', { chapter: currentScene?.chapter || '1' }) }}</span>
                    <h1>{{ currentScene?.scene_name || t('views.player.desktop.untitledScene', { index: currentSceneIndex + 1 }) }}</h1>
                    <div class="title-divider"></div>
                    <div v-if="currentScene?.intro" class="intro-text">{{ currentScene.intro }}</div>
                </div>
            </div>
        </transition>

        <!-- UI 层 -->
        <div class="layer ui">
          
          <div class="reading-flow" :class="{ deciding: waitingForChoice }" :inert="showTitle || showThought">
            <!-- 对话框 -->
            <transition name="slide-up">
              <div class="dialogue-container" v-show="currentDialogue && !showTitle">
                <div class="dialogue-box">
                  <!-- 名字标签 -->
                  <div class="name-tag-wrapper" v-if="currentSpeakerName">
                    <div class="name-tag">
                      {{ currentSpeakerName }}
                    </div>
                  </div>

                  <!-- 文本内容 -->
                  <div ref="textBox" class="text-content" tabindex="0">
                    {{ displayedText }}<span class="cursor" v-if="isTyping"></span>
                  </div>

                  <span class="sr-only" aria-live="polite" aria-atomic="true">{{ !isTyping && !showTitle ? displayedText : '' }}</span>
                  <button v-if="playtest?.owner && currentDialogue?.thought" :aria-label="t('views.player.desktop.thoughtProcess')" class="thought-toggle" @click.stop="showThought = !showThought">
                    <svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" stroke-width="2" fill="none">
                      <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"></path>
                    </svg>
                  </button>

                  <!-- 继续指示器 -->
                  <div class="next-indicator" v-if="!isTyping && !waitingForChoice">
                    <svg viewBox="0 0 24 24" width="24" height="24" stroke="currentColor" stroke-width="2" fill="none">
                      <polyline points="6 9 12 15 18 9"></polyline>
                    </svg>
                  </div>
                </div>
              </div>
            </transition>

            <!-- 选项层 -->
            <transition name="fade">
              <div class="choices-overlay" v-if="waitingForChoice" v-show="!showTitle">
                <div class="choices-container">
                  <button
                    v-for="(opt, idx) in currentChoices"
                    :key="idx"
                    class="choice-btn"
                    @click.stop="handleChoice(opt, idx)"
                  >
                    <span class="choice-no" aria-hidden="true"></span>
                    <span class="choice-text">{{ opt.optn }}
                      <small v-if="previousOption === idx" class="previous-option">{{ t('forks.previous') }}</small>
                    </span>
                  </button>
                </div>
              </div>
            </transition>

          </div>
          <!-- 仅作者查看旧快照中的构思 -->
          <transition name="fade">
            <div class="thought-overlay" v-if="showThought" @click.stop="showThought = false">
              <div class="thought-panel" @click.stop>
                <div class="thought-header">
                  <span>{{ t('views.player.desktop.thoughtProcess') }}</span>
                  <button class="close-btn" @click="showThought = false">×</button>
                </div>
                <div class="thought-body">
                  {{ currentDialogue?.thought }}
                </div>
              </div>
            </div>
          </transition>

        </div>
      </div>
    </transition>

    <!-- 5. 结束界面 -->
    <transition name="fade-slow" :css="!still">
      <div v-if="gameEnded" class="screen end-screen">
        <div class="end-content">
          <div class="end-icon">
            <svg viewBox="0 0 24 24" width="48" height="48" stroke="currentColor" stroke-width="1" fill="none">
              <path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"></path>
            </svg>
          </div>
          <h1>{{ t('views.player.desktop.theEnd') }}</h1>
          <p>{{ t('views.player.desktop.thanksForPlaying') }}</p>
          <ImageCredits :text="credits" />
          <button v-if="forks.length" class="reconsider" type="button" @click="historyPanel?.open()">
            <GitFork :size="17" />{{ t('forks.title') }}
          </button>
          <button class="btn-restart" @click="restartGame">{{ t('views.player.desktop.restart') }}</button>
        </div>
      </div>
    </transition>

    <PlaytestLayoutDialog v-if="layoutTrial && playtest?.owner && currentDialogue && layoutTrial.snapshot===playtest.snapshot"
      :local-scale="options.scale" :layout="layoutTrial.layout" :text="currentDialogue.txt || ''" :speaker="currentSpeakerName"
      :background="activeStageImageUrl || ''" :focus="activeIllustrationUrl ? undefined : backgroundAsset?.focus"
      :actor="currentCharacter" @close="layoutTrial=undefined" />
    <ChoiceHistory v-if="forks.length" ref="historyPanel" :entries="forks" :recording="recording" @clear="setRecording(false)" @return="rewind" />
  </div>
</template>

<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue';
import ChoiceHistory from './ChoiceHistory.vue';
import { ChevronsRight, GitFork } from '@lucide/vue';
import { useRoute, useRouter } from 'vue-router';
import { useI18n } from 'vue-i18n';
import { fetchWithAuth } from '@/services/apiClient';
import ImageCredits from './ImageCredits.vue';
import type { PresentationAsset, PresentationManifest, PresentationPayload } from '@/services/presentationService';
import PlaytestCard from './PlaytestCard.vue';
import { createTrail, type PlaytestPoint, type PlaytestLayout, type PlaytestJump, type PlaytestSnapshot } from '@/services/playtestCard';
import PlayerAmbient from './PlayerAmbient.vue';
import ZhOnlyTag from '@/components/player/shared/ZhOnlyTag.vue';
import BookNavButton from '@/components/player/shared/BookNavButton.vue';
import type { NavItem } from '@/components/player/shared/SceneNavPanel.vue';
import { addVisitedIndex, filterItemsByVisited, normalizeVisitedIndexes } from '@/utils/playerProgress';
import { normalizeSpritePosition, framePosition, isCssColorValue, indexPresentationAssets, presentationAssetUrl, resolveDefaultCharacterSprite } from '@/utils/playerPresentation';
import { cueText, isHiddenImage, illustrationChange } from '@/services/dialogueCues';
import ReadingOptions from './ReadingOptions.vue';
import { useReadingOptions } from '@/composables/useReadingOptions';
import { SPARKARC_GITHUB_URL } from '@/config';

import { resolveSceneTarget } from '@/services/arcReplay';
import { readScriptProgress, restoreBranch, restoreSceneCues, type StoryChoice, type StoryDialogue, type StoryScene,
  type DialogueStackItem, type ScriptProgressState } from '@/utils/scriptProgress';

type PlayerDataResponse = {
  script_revision?: string;
  playtest?: PlaytestSnapshot;
  format?: string;
  content?: string;
  stories?: StoryScene[];
  characters?: Record<string, string>;
  registry?: Record<string, unknown>;
  presentation?: PresentationPayload;
  credits?: string;
  show_full_directory?: boolean;
};

function normalizeQueryValue(value: unknown): string | null {
  if (Array.isArray(value)) {
    const first = value[0];
    return typeof first === 'string' ? first : null;
  }
  return typeof value === 'string' ? value : null;
}

function toOneBasedIndex(value: string | null): number | null {
  if (!value) return null;
  const parsed = Number.parseInt(value, 10);
  if (!Number.isFinite(parsed) || parsed < 1) return null;
  return parsed - 1;
}

function clampInt(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

function getErrorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  return String(error || t('views.player.desktop.loadFailed'));
}

async function readApiError(response: Response, fallback: string): Promise<string> {
  try {
    const data = await response.json() as Record<string, unknown>;
    const detail = data.detail;
    if (typeof data.error === 'string' && data.error) return data.error;
    if (typeof data.message === 'string' && data.message) return data.message;
    if (typeof detail === 'string' && detail) return detail;
    if (detail && typeof detail === 'object' && typeof (detail as { message?: unknown }).message === 'string') {
      return (detail as { message: string }).message;
    }
  } catch {
    // ignore invalid payload
  }
  return fallback;
}

const { t } = useI18n();

const route = useRoute();
const router = useRouter();
const shareId = computed(() => String(route.params.shareId || ''));

/** 将免责声明文本在第一个 "SparkArc" 处拆分，用于插入链接 */
const disclaimerParts = computed(() => {
  const text = t('views.player.desktop.zhDisclaimer');
  const idx = text.indexOf('SparkArc');
  if (idx === -1) return null;
  return { before: text.slice(0, idx), after: text.slice(idx + 'SparkArc'.length) };
});
const isVersionPlay = computed(() => route.path.includes('/play/v/'));
const scriptProgressStorageKey = computed(() => {
  const linkType = isVersionPlay.value ? 'version' : 'share';
  return `spark_player_progress_v2:script:${linkType}:${shareId.value}`;
});

const loading = ref(true);
const error = ref<string | null>(null);
const credits = ref('');
const gameEnded = ref(false);
const stageRef = ref<HTMLElement | null>(null);
const storyData = ref<StoryScene[]>([]);
let scriptRevision = '';
let sceneChoices:number[] | undefined;
const playtest = ref<PlaytestSnapshot>();
const PlaytestLayoutDialog = defineAsyncComponent(() => import('./PlaytestLayout.vue'));
const layoutTrial = ref<{ snapshot:string; layout:PlaytestLayout }>();
watch(playtest, () => { layoutTrial.value=undefined; }, {flush:'sync'});
let loadSequence = 0;
const charMap = ref<Record<string, string>>({});
const registry = ref<Record<string, unknown>>({});
const presentationManifest = ref<PresentationManifest | null>(null);
const presentationAssetBaseUrl = ref('');
const backgroundKey = ref('');
const backgroundAsset = computed(() => backgroundKey.value ? resolveAsset.value(backgroundKey.value, 'background') : undefined);
const activeIllustrationUrl = ref('');
const stageBackgroundColor = ref<string | null>(null);
const activeSprite = ref<{
  assetId: string;
  characterId: string;
  url: string;
  name: string;
  position: string;
} | null>(null);
const NovelPlayerReader = defineAsyncComponent(() => import('./NovelPlayerReader.vue'));
const novel = ref<PlayerDataResponse>();
const showFullDirectory = ref(true);

// Game State
const currentSceneIndex = ref(0);
const currentDialogueIndex = ref(0);
const dialogueStack = ref<DialogueStackItem[]>([]); // For nested choices
const displayedText = ref('');
const isTyping = ref(false);
const showTitle = ref(false);
const waitingForChoice = ref(false);
const showThought = ref(false);
const titleTimerId = ref<number | null>(null);
const typingTimerId = ref<number | null>(null);
const typingJobId = ref(0);
const visitedSceneIndexes = ref<number[]>([]);

// Computed
const currentScene = computed(() => {
  if (!storyData.value.length) return null;
  return storyData.value[currentSceneIndex.value];
});

/* --- BookNavButton 场景导航数据 --- */
const allSceneNavItems = computed<NavItem[]>(() =>
  storyData.value.map((s, idx) => ({
    id: `scene-${idx}`,
    title: s.scene_name || t('views.player.desktop.untitledScene', { index: idx + 1 }),
  }))
);
const sceneNavItems = computed<NavItem[]>(() => filterItemsByVisited(
  allSceneNavItems.value,
  visitedSceneIndexes.value,
  showFullDirectory.value,
));

const sceneNavCurrentId = computed(() => `scene-${currentSceneIndex.value}`);

function handleSceneNavSelect(item: NavItem) {
  const idx = Number(String(item.id).replace('scene-', ''));
  if (Number.isSafeInteger(idx) && idx >= 0 && idx < storyData.value.length) {
    setRecording(false);
    clearForks();
    enterScene(idx);
  }
}

const currentDialogue = computed(() => {
  if (!currentScene.value) return null;

  if (dialogueStack.value.length > 0) {
    const group = dialogueStack.value[dialogueStack.value.length - 1];
    return group.list[group.index];
  }

  const dia = currentScene.value.dlg;
  if (!dia || currentDialogueIndex.value >= dia.length) return null;
  return dia[currentDialogueIndex.value];
});

const currentSpeakerName = computed(() => {
  if (!currentDialogue.value) return '';
  const speaker = String(currentDialogue.value.speaker || '').trim();
  if (speaker && speaker !== '旁白') return speaker;
  const chrId = currentDialogue.value.chr;
  if (chrId === undefined || chrId === null) return '';
  if (chrId === -1 || chrId === '-1' || chrId === '旁白') return '';
  if (typeof chrId === 'string' && Number.isNaN(Number(chrId))) return chrId;
  return charMap.value[chrId] || t('views.player.desktop.unknownSpeaker');
});

const currentChoices = computed(() => {
  if (!currentDialogue.value) return [];
  return currentDialogue.value.opt || [];
});

const currentCharacter = computed(() => activeIllustrationUrl.value ? null : activeSprite.value);
const activeStageImageUrl = computed(() => activeIllustrationUrl.value || resolvePresentationAssetUrl(backgroundAsset.value));

const { options, still, instant, reduced } = useReadingOptions();
const textBox = ref<HTMLElement>();
const playerPresentationStyle = computed(() => ({
  '--presentation-bg-color': stageBackgroundColor.value || undefined,
  '--read-scale': options.scale / 100,
}));
watch(instant, enabled => {
  if (enabled && isTyping.value) skipTyping();
});
watch(currentDialogue, () => {
  if (textBox.value) textBox.value.scrollTop = 0;
}, { flush: 'post' });

const presentationBackgroundImageStyle = computed<Record<string, string>>(() => {
  if (!activeStageImageUrl.value) return {} as Record<string, string>;
  return { backgroundPosition: framePosition(activeIllustrationUrl.value ? undefined : backgroundAsset.value?.focus), backgroundImage: `url("${activeStageImageUrl.value.replace(/"/g, '\\"')}")` };
});

function getManifestAssets(manifest: PresentationManifest | null): Record<string, PresentationAsset> {
  const assets = manifest?.assets;
  return assets && typeof assets === 'object' && !Array.isArray(assets) ? assets : {};
}

const resolveAsset = computed(() => indexPresentationAssets(getManifestAssets(presentationManifest.value)));

function resolvePresentationAssetUrl(asset: PresentationAsset | undefined): string {
  return presentationAssetUrl(asset, presentationAssetBaseUrl.value);
}

function resetPresentationBackground() {
  backgroundKey.value = '';
  activeIllustrationUrl.value = '';
  stageBackgroundColor.value = null;
}

function resetPresentationSprite() {
  activeSprite.value = null;
}

function applyBackgroundValue(rawValue: unknown) {
  const value = Array.isArray(rawValue) ? rawValue[0] : rawValue;
  const text = typeof value === 'string' ? value.trim() : '';
  if (!text) return;
  if (isCssColorValue(text)) {
    activeIllustrationUrl.value = '';
    stageBackgroundColor.value = text;
    backgroundKey.value = '';
    return;
  }
  activeIllustrationUrl.value = '';
  backgroundKey.value = text;
  stageBackgroundColor.value = null;
}

function applyIllustrationValue(rawValue: unknown) {
  const text = illustrationChange({illustration:rawValue});
  activeIllustrationUrl.value = text ? resolvePresentationAssetUrl(resolveAsset.value(text, 'scene_illustration')) : '';
}

function applySpriteValue(rawValue: unknown) {
  const text = cueText(rawValue);
  if (!text || isHiddenImage(text)) {
    resetPresentationSprite();
    return;
  }
  const asset = resolveAsset.value(text, 'character_sprite');
  const url = resolvePresentationAssetUrl(asset);
  if (!url) {
    resetPresentationSprite();
    return;
  }
  activeSprite.value = {
    assetId: text,
    characterId: String(asset?.characterId || '').trim(),
    url,
    name: String(asset?.title || currentSpeakerName.value || ''),
    position: normalizeSpritePosition(asset),
  };
}

function applyDefaultSpriteForDialogue(dialogue: StoryDialogue) {
  const assets = getManifestAssets(presentationManifest.value);
  const resolved = resolveDefaultCharacterSprite(dialogue, charMap.value, assets);
  if (!resolved) {
    resetPresentationSprite();
    return;
  }

  const url = resolvePresentationAssetUrl(resolveAsset.value(resolved.id, 'character_sprite'));
  if (!url) {
    resetPresentationSprite();
    return;
  }

  const position = normalizeSpritePosition(resolved.asset);
  activeSprite.value = {
    assetId: resolved.id,
    characterId: resolved.characterId,
    url,
    name: currentSpeakerName.value || String(resolved.asset.title || ''),
    position,
  };
}

function primeBackgroundForProgress(progress: ScriptProgressState) {
  resetPresentationBackground();
  resetPresentationSprite();
  const scene = storyData.value[progress.sceneIndex];
  const cues = scene && restoreSceneCues(scene, progress);
  if (cues) {
    sceneChoices = progress.choices?.slice();
    for (const cue of cues) applyPresentationCue(cue);
    return;
  }
  // 老进度没有经过的选项，保留根对白和仍在场的分支，不推测已走完的路线。
  sceneChoices = progress.dialogueIndex===0 && !dialogueStack.value.length ? [] : undefined;
  const dialogues = scene?.dlg || [];
  const end = Math.min(progress.dialogueIndex, dialogues.length - 1);
  for (let i = 0; i <= end; i += 1) {
    applyPresentationCue(dialogues[i]?.show || dialogues[i]?.presentation);
  }
  for (const { list, index } of dialogueStack.value) {
    for (const node of list.slice(0, index+1)) applyPresentationCue(node.show || node.presentation);
  }
}

function applyPresentationCue(cue: Record<string, unknown> | null | undefined) {
  if (!cue || typeof cue !== 'object') return;
  if (cue.bg !== undefined) applyBackgroundValue(cue.bg);
  if (cue.sprite !== undefined) applySpriteValue(cue.sprite);
  if (cue.illustration !== undefined) applyIllustrationValue(cue.illustration);
}

function applyCurrentNodePresentation(node: StoryDialogue) {
  const cue = (node.show || node.presentation) as Record<string, unknown> | undefined;
  applyPresentationCue(cue);
  if (!cue || !Object.prototype.hasOwnProperty.call(cue, 'sprite') || cue.sprite === undefined) {
    applyDefaultSpriteForDialogue(node);
  }
}

function clearTitleTimer() {
  if (titleTimerId.value !== null) {
    window.clearTimeout(titleTimerId.value);
    titleTimerId.value = null;
  }
}

function showSceneTitle() {
  clearTitleTimer();
  showTitle.value = true;
  // 有场景引言时不自动消失，等用户点击关闭；无引言时保持原 3.5s 自动消失
  if (!currentScene.value?.intro) {
    titleTimerId.value = window.setTimeout(() => {
      showTitle.value = false;
      titleTimerId.value = null;
    }, 3500);
  }
}

function clearTypingTimer() {
  if (typingTimerId.value !== null) {
    window.clearTimeout(typingTimerId.value);
    typingTimerId.value = null;
  }
}

function invalidateTypingJob() {
  typingJobId.value++;
  clearTypingTimer();
  isTyping.value = false;
}

function presentNodeText(text: string) {
  invalidateTypingJob();
  if (!text || instant.value || waitingForChoice.value) {
    displayedText.value = text;
    return;
  }
  typeText(text, typingJobId.value);
}

function readScriptProgressFromStorage(): ScriptProgressState | null {
  try {
    const raw = localStorage.getItem(scriptProgressStorageKey.value);
    return readScriptProgress(raw, scriptRevision, storyData.value);
  } catch {
    return null;
  }
}

function writeScriptProgressToStorage(progress: ScriptProgressState) {
  try {
    localStorage.setItem(scriptProgressStorageKey.value, JSON.stringify(progress));
  } catch {
    // ignore storage errors
  }
}

function clampScriptProgress(progress: ScriptProgressState): ScriptProgressState {
  const maxScene = Math.max(storyData.value.length - 1, 0);
  const sceneIndex = clampInt(progress.sceneIndex, 0, maxScene);
  const scene = storyData.value[sceneIndex];
  const maxDialogue = Math.max((scene?.dlg?.length || 1) - 1, 0);
  const dialogueIndex = clampInt(progress.dialogueIndex, 0, maxDialogue);
  return {
    sceneIndex,
    dialogueIndex,
    revision: scriptRevision || undefined,
    branch: dialogueIndex === progress.dialogueIndex && sceneIndex === progress.sceneIndex ? progress.branch : undefined,
    choices: dialogueIndex === progress.dialogueIndex && sceneIndex === progress.sceneIndex ? progress.choices : undefined,
    updatedAt: progress.updatedAt || Date.now(),
    visitedSceneIndexes: normalizeVisitedIndexes(
      progress.visitedSceneIndexes,
      sceneIndex,
      storyData.value.length,
      'branching',
    ),
  };
}

function markSceneVisited(sceneIndex: number) {
  visitedSceneIndexes.value = addVisitedIndex(
    visitedSceneIndexes.value,
    sceneIndex,
    storyData.value.length,
  );
}

function resolveInitialScriptProgress(): ScriptProgressState | null {
  const querySceneIndex = toOneBasedIndex(normalizeQueryValue(route.query.scene));
  const queryDialogueIndex = toOneBasedIndex(normalizeQueryValue(route.query.dia));
  const storedProgress = readScriptProgressFromStorage();

  const queryProgress: ScriptProgressState | null =
    querySceneIndex !== null || queryDialogueIndex !== null
      ? {
          sceneIndex: querySceneIndex ?? 0,
          dialogueIndex: queryDialogueIndex ?? 0,
          updatedAt: Date.now(),
          visitedSceneIndexes: storedProgress?.visitedSceneIndexes || [],
        }
      : null;

  if (queryProgress && storedProgress && queryProgress.sceneIndex === storedProgress.sceneIndex
      && queryProgress.dialogueIndex === storedProgress.dialogueIndex) {
    queryProgress.branch = storedProgress.branch;
    queryProgress.choices = storedProgress.choices;
  }

  const base = queryProgress || storedProgress;
  return base ? clampScriptProgress(base) : null;
}

function syncScriptProgressToQuery(progress: ScriptProgressState) {
  const nextScene = String(progress.sceneIndex + 1);
  const nextDialogue = String(progress.dialogueIndex + 1);

  const currentScene = normalizeQueryValue(route.query.scene);
  const currentDialogue = normalizeQueryValue(route.query.dia);
  if (currentScene === nextScene && currentDialogue === nextDialogue) {
    return;
  }

  const nextQuery: Record<string, string> = {};
  for (const [key, value] of Object.entries(route.query)) {
    const text = normalizeQueryValue(value);
    if (text !== null && key !== 'scene' && key !== 'dia') {
      nextQuery[key] = text;
    }
  }
  nextQuery.scene = nextScene;
  nextQuery.dia = nextDialogue;

  void router.replace({ query: nextQuery }).catch(() => {
    // ignore duplicated navigation
  });
}

const historyPanel = ref<InstanceType<typeof ChoiceHistory>>();
const previousOption = ref<number>();
const forks = shallowRef<ReturnType<typeof captureFork>[]>([]);

function clearForks() {
  forks.value = [];
  previousOption.value = undefined;
}

// 只记真正走过的选项。未带版本号的旧作品也能在本次播放中还原背景，不把素材地址写入存档。
function captureFork(via: number) {
  return {
    scene: allSceneNavItems.value[currentSceneIndex.value].title,
    question: currentDialogue.value?.txt || '',
    answer: currentChoices.value[via].optn || '',
    via,
    point: {...feedbackPoint.value, choices:sceneChoices?.slice()},
    background: backgroundKey.value,
    color: stageBackgroundColor.value,
    illustration: activeIllustrationUrl.value,
  };
}

function rewind(index: number) {
  const target = forks.value[index];
  if (!target || loading.value || error.value || recording.value) return;
  forks.value = forks.value.slice(0, index);
  startGame({ ...target.point, visitedSceneIndexes:visitedSceneIndexes.value, updatedAt:Date.now() }, target);
  void nextTick(() => stageRef.value?.focus({preventScroll:true}));
}

const trail = createTrail();
const recording = ref(false);
function setRecording(enabled: boolean) {
  trail.reset();
  recording.value = enabled;
}
const feedbackPoint = computed<PlaytestPoint>(() => ({
  sceneIndex: currentSceneIndex.value,
  dialogueIndex: currentDialogueIndex.value,
  branch: dialogueStack.value.map(({ via, index }) => ({ via, index })),
}));

function jumpToFeedback(point: PlaytestJump,layout?:PlaytestLayout) {
  if (!playtest.value?.owner) return;
  startGame({ ...point, visitedSceneIndexes: visitedSceneIndexes.value, updatedAt: Date.now() });
  layoutTrial.value = layout ? {snapshot:playtest.value.snapshot,layout} : undefined;
}

function persistScriptProgress() {
  if (loading.value || error.value || novel.value || storyData.value.length === 0) {
    return;
  }
  const progress = clampScriptProgress({
    sceneIndex: currentSceneIndex.value,
    dialogueIndex: currentDialogueIndex.value,
    updatedAt: Date.now(),
    visitedSceneIndexes: visitedSceneIndexes.value,
    branch: scriptRevision ? feedbackPoint.value.branch : undefined,
    choices: scriptRevision ? sceneChoices : undefined,
  });
  writeScriptProgressToStorage(progress);
  syncScriptProgressToQuery(progress);
}

// Methods
// 每次载入新的剧本都重新记。已访问场景、跳转目标和同文台词都不能代替读完这一句。
let passedLines = new WeakSet<StoryDialogue>();
async function loadGame() {
  passedLines = new WeakSet();
  clearForks();
  const sequence = ++loadSequence;
  setRecording(false);
  loading.value = true;
  error.value = null;
  invalidateTypingJob();
  displayedText.value = '';
  waitingForChoice.value = false;
  showThought.value = false;
  gameEnded.value = false;
  try {
    const id = encodeURIComponent(shareId.value);
    const apiUrl = isVersionPlay.value ? `/api/play/v/${id}/data` : `/api/play/${id}/data`;

    const res = await fetchWithAuth(apiUrl);
    if (!res.ok) {
      throw new Error(await readApiError(res, t('views.player.desktop.invalidLinkError')));
    }
    const data = await res.json() as PlayerDataResponse;
    if (sequence !== loadSequence) return;
    scriptRevision = data.script_revision || '';
    novel.value = data.format === 'novel' ? data : undefined;
    credits.value = data.credits ?? '';
    showFullDirectory.value = data.show_full_directory !== false;
    const presentation = data.presentation || {};
    presentationManifest.value = presentation.manifest || null;
    playtest.value = data.playtest?.owner
      ? { ...data.playtest, characters: data.characters ?? {}, assets: getManifestAssets(presentationManifest.value) }
      : data.playtest;
    presentationAssetBaseUrl.value = String(
      presentation.assetBaseUrl || (presentation as Record<string, unknown>).asset_base_url || ''
    );
    if (novel.value) {
      storyData.value = [];
      charMap.value = {};
      registry.value = {};
      resetPresentationBackground();
      return;
    }
    storyData.value = data.stories || [];
    charMap.value = data.characters || {};
    registry.value = data.registry || {};

    const initialProgress = resolveInitialScriptProgress();
    startGame(initialProgress);
  } catch (e: unknown) {
    if (sequence === loadSequence) error.value = getErrorMessage(e);
  } finally {
    if (sequence === loadSequence) loading.value = false;
  }
}

function startGame(initialProgress: ScriptProgressState | null = null, fork?: ReturnType<typeof captureFork>) {
  setRecording(false);
  if (!fork) clearForks();
  const progress = initialProgress
    ? clampScriptProgress(initialProgress)
    : { sceneIndex: 0, dialogueIndex: 0, updatedAt: Date.now(), visitedSceneIndexes: [] };

  currentSceneIndex.value = progress.sceneIndex;
  currentDialogueIndex.value = progress.dialogueIndex;
  visitedSceneIndexes.value = progress.visitedSceneIndexes;
  markSceneVisited(progress.sceneIndex);
  dialogueStack.value = restoreBranch(currentScene.value ?? undefined, progress);
  invalidateTypingJob();
  displayedText.value = '';
  waitingForChoice.value = false;
  showThought.value = false;
  gameEnded.value = false;
  if (fork) {
    clearTitleTimer();
    showTitle.value = false;
    previousOption.value = fork.via;
    sceneChoices = fork.point.choices?.slice();
    resetPresentationSprite();
    backgroundKey.value = fork.background;
    stageBackgroundColor.value = fork.color;
    activeIllustrationUrl.value = fork.illustration;
  } else {
    primeBackgroundForProgress(progress);
    showSceneTitle();
  }
  processCurrentNode(!!initialProgress);
}

function restartGame() {
  startGame(null);
}

function processCurrentNode(restoring = false) {
  const node = currentDialogue.value;
  if (!node) {
    if (dialogueStack.value.length > 0) {
      dialogueStack.value.pop();
      advanceIndex();
      processCurrentNode();
    } else {
      nextScene();
    }
    return;
  }

  if (!restoring && node.act) {
    for (const [key, value] of Object.entries(node.act)) {
      executeAction(key, value);
    }
  }
  applyCurrentNodePresentation(node);

  waitingForChoice.value = !!node.opt?.length;
  presentNodeText(node.txt || '');

  persistScriptProgress();
}

function executeAction(key: string, value: unknown) {
  switch (key.toLowerCase()) {
    case 'shake': {
      if (still.value) return;
      const stage = stageRef.value;
      if (stage) {
        stage.classList.add('shake-anim');
        setTimeout(() => stage.classList.remove('shake-anim'), 500);
      }
      break;
    }
    case 'sound':
      console.log('Playing sound:', value);
      break;
  }
}

function typeText(text: string, jobId: number) {
  displayedText.value = '';
  isTyping.value = true;
  let i = 0;
  const glyphs = Array.from(text);
  const speed = 30;

  function type() {
    if (jobId !== typingJobId.value) {
      return;
    }
    if (i < glyphs.length) {
      displayedText.value += glyphs[i];
      i++;
      typingTimerId.value = window.setTimeout(type, speed);
    } else {
      isTyping.value = false;
      typingTimerId.value = null;
    }
  }

  type();
}

function skipTyping() {
  invalidateTypingJob();
  const node = currentDialogue.value;
  displayedText.value = node ? node.txt || '' : '';
}

const readAhead = computed(() => {
  if (loading.value || gameEnded.value || showTitle.value || waitingForChoice.value ||
      showThought.value || recording.value) return 0;
  const branch = dialogueStack.value.at(-1);
  const lines = branch?.list ?? currentScene.value?.dlg;
  if (!lines) return 0;
  const start = branch?.index ?? currentDialogueIndex.value;
  let end = start;
  // 只在当前层的连续对白内移动，最后一句留给读者翻页。进入下一节点仍走正常演出流程。
  while (end < lines.length - 1) {
    const row = lines[end];
    if (!passedLines.has(row) || row.opt?.length || row.next || row.thought ||
        [row.act, row.show, row.presentation].some(cue => cue && Object.keys(cue).length)) break;
    end++;
  }
  return end - start;
});

function skipRead() {
  const distance = readAhead.value;
  if (!distance || error.value) return;
  stageRef.value?.focus({preventScroll:true});
  const branch = dialogueStack.value.at(-1);
  if (branch) branch.index += distance;
  else currentDialogueIndex.value += distance;
  processCurrentNode();
}

function handleStageClick() {
  if (loading.value || error.value) return;

  if (showTitle.value) {
    clearTitleTimer();
    showTitle.value = false;
    return;
  }

  if (waitingForChoice.value || showThought.value) return;
  if (isTyping.value) {
    skipTyping();
    return;
  }

  const node = currentDialogue.value;
  if (node) passedLines.add(node);
  if (node && recording.value) trail.record(feedbackPoint.value, null);
  if (node && node.next) {
    jumpToScene(node.next);
  } else {
    advanceIndex();
    processCurrentNode();
  }
}

function advanceIndex() {
  if (dialogueStack.value.length > 0) {
    const group = dialogueStack.value[dialogueStack.value.length - 1];
    group.index++;
  } else {
    currentDialogueIndex.value++;
  }
}

function handleChoice(opt: StoryChoice, via: number) {
  if (!waitingForChoice.value || currentChoices.value[via] !== opt) return;
  if (currentChoices.value.length > 1) forks.value = [...forks.value.slice(-31), captureFork(via)];
  previousOption.value = undefined;
  sceneChoices?.push(via);
  if (recording.value) trail.record(feedbackPoint.value, via);
  if (document.activeElement?.classList.contains('choice-btn')) stageRef.value?.focus({ preventScroll: true });
  if (opt.dia && opt.dia.length > 0) {
    dialogueStack.value.push({
      list: opt.dia,
      via,
      index: 0,
    });
    waitingForChoice.value = false;
    processCurrentNode();
  } else {
    waitingForChoice.value = false;
    advanceIndex();
    processCurrentNode();
  }
}

function enterScene(index: number) {
  sceneChoices = [];
  currentSceneIndex.value = index;
  markSceneVisited(index);
  currentDialogueIndex.value = 0;
  dialogueStack.value = [];
  resetPresentationBackground();
  resetPresentationSprite();
  showSceneTitle();
  processCurrentNode();
}

function nextScene() {
  if (currentSceneIndex.value < storyData.value.length - 1) {
    enterScene(currentSceneIndex.value + 1);
  } else {
    gameEnded.value = true;
    persistScriptProgress();
  }
}

function jumpToScene(sceneName: string) {
  const target = resolveSceneTarget(storyData.value, sceneName, scene => scene.scene_name);
  if (typeof target !== 'number') {
    const source = currentScene.value?.scene_name || String(currentSceneIndex.value + 1);
    const message = target === 'missing' ? t('routeReplay.missing') : t('routeReplay.ambiguous');
    error.value = `${message} · ${source} → ${sceneName}`;
    return;
  }
  enterScene(target);
}

watch(
  () => [currentSceneIndex.value, currentDialogueIndex.value],
  () => {
    persistScriptProgress();
  }
);

watch(
  () => [route.params.shareId, route.path],
  (nextVal, prevVal) => {
    const nextKey = `${String(nextVal[0] || '')}|${String(nextVal[1] || '')}`;
    const prevKey = `${String(prevVal?.[0] || '')}|${String(prevVal?.[1] || '')}`;
    if (nextKey !== prevKey) {
      loadGame();
    }
  }
);

watch(
  () => [route.query.scene, route.query.dia],
  () => {
    if (loading.value || error.value || novel.value || storyData.value.length === 0) {
      return;
    }

    const nextProgress = resolveInitialScriptProgress();
    if (
      nextProgress && nextProgress.sceneIndex === currentSceneIndex.value
      && nextProgress.dialogueIndex === currentDialogueIndex.value
    ) {
      return;
    }

    startGame(nextProgress);
  },
);

function handleReadingKey(event: KeyboardEvent) {
  const stage = stageRef.value;
  if (!stage || event.defaultPrevented || event.ctrlKey || event.altKey || event.metaKey || event.isComposing
      || (event.target !== document.body && event.target !== stage && event.target !== textBox.value)) return;
  if (showThought.value) {
    if (event.key === 'Escape') showThought.value = false;
    return;
  }
  if (event.repeat || document.querySelector('dialog[open]')) return;
  if (!showTitle.value && waitingForChoice.value && /^[1-9]$/.test(event.key)) {
    const index = Number(event.key) - 1;
    const choice = currentChoices.value[index];
    if (choice) {
      event.preventDefault();
      handleChoice(choice, index);
    }
  } else if ([' ', 'Enter', 'ArrowRight'].includes(event.key)) {
    event.preventDefault();
    handleStageClick();
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleReadingKey);
  loadGame();
});

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleReadingKey);
  ++loadSequence;
  clearTitleTimer();
  invalidateTypingJob();
});
</script>

<style scoped src="./PlayerDesktop.scoped.css"></style>
