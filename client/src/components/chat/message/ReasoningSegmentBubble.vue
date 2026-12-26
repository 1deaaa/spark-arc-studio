<template>
  <div class="reasoning-bubble">
    <div class="reasoning-block">
      <button
        type="button"
        class="reasoning-toggle"
        :class="{ 'is-thinking': streaming }"
        :aria-expanded="expanded"
        :aria-controls="panelId"
        @click="toggleReasoning"
      >
        <Feather class="pen" :size="16" />
        <span v-if="agentName">{{ agentName }} · </span>
        <span>{{
          t(streaming ? 'components.chatMessageList.thinkingDeep' : 'components.chatMessageList.thoughtDeep')
        }}</span>
        <span class="reasoning-len">{{
          t('components.chatMessageList.charCount', { count: text.length })
        }}</span>
        <ChevronDown class="turn" :size="14" />
      </button>
      <div
        :id="panelId"
        class="reasoning-content-wrapper"
        :inert="!expanded"
        :class="{
          'is-expanded': expanded,
          'is-closing': closing,
          'is-auto-streaming': streaming,
        }"
        :style="panelStyle"
      >
        <div v-if="closing && !pressing" ref="paperRef" class="retiring-paper"></div>
        <div class="ink-window" :class="{ 'is-pressing': pressing }">
          <div ref="sheetRef" class="reasoning-sheet">
            <div ref="pageRef" class="ink-page">
              <div ref="contentRef" class="reasoning-content" :class="{ 'is-long': deferred }">
                <div v-if="expanded || closing" class="reasoning-inner">
                  <MarkdownRenderer
                    class="reasoning-markdown"
                    :content="text"
                    :streaming="streaming"
                    :deferred="deferred"
                    :max-live-nodes="CHAT_MARKDOWN_MAX_LIVE_NODES"
                  />
                </div>
              </div>
            </div>
          </div>
        </div>
        <div v-if="pressing" class="ink-impact" aria-hidden="true">
          <div ref="sprayRef" class="ink-spray"></div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useId, computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Feather, ChevronDown } from '@lucide/vue';
import MarkdownRenderer from '@/components/share/MarkdownRenderer.vue';
import { CHAT_LAYOUT_FOLLOW_EVENT } from '@/components/chat/chatScrollEvents';
import { CHAT_MARKDOWN_MAX_LIVE_NODES } from '../chatMarkdownConfig';
import { createInkBloom, pressInk, spillInk, warmInkStamps } from './inkBloom';
import { captureReadingFlow } from './settleReadingFlow';

const STREAMING_REASONING_MAX_LINES = 5;
const STREAMING_REASONING_FALLBACK_MAX_HEIGHT = 108;
const DEFERRED_REASONING_CHAR_THRESHOLD = 6000;
const DEFERRED_REASONING_PARAGRAPHS = 24;
const BLOOM_MS = 540;

const { t } = useI18n();

const props = withDefaults(
  defineProps<{
    text: string;
    agentName?: string;
    streaming?: boolean;
  }>(),
  {
    agentName: '',
    streaming: false,
  },
);

const contentRef = ref<HTMLElement | null>(null);
const sheetRef = ref<HTMLElement | null>(null);
const pageRef = ref<HTMLElement | null>(null);
const paperRef = ref<HTMLElement | null>(null);
const sprayRef = ref<HTMLElement | null>(null);
const pressing = ref(false);
const expanded = ref(false);
const closing = ref(false);
const panelHeight = ref(0);
// 大量短段落的挂载开销也很高。只在阅读时判断，避免在每个流式增量上扫描全文。
const deferred = computed(() => {
  if (props.streaming || (!expanded.value && !closing.value)) return false;
  if (closing.value && panelHeight.value > 0) return false;
  return (
    props.text.length > DEFERRED_REASONING_CHAR_THRESHOLD ||
    props.text.split(/\r?\n(?:[ \t]*\r?\n)+/, DEFERRED_REASONING_PARAGRAPHS).length === DEFERRED_REASONING_PARAGRAPHS
  );
});
let bloom: Animation | undefined;
let pressure: ReturnType<typeof pressInk>;
let spill: AbortController | undefined;
let wash: ReturnType<typeof createInkBloom> | undefined;
let streamingLayoutRaf = 0;
let streamingLayoutQueued = false;
let contentMutationObserver: MutationObserver | null = null;
let contentResizeObserver: ResizeObserver | null = null;

const panelId = useId();
const emit = defineEmits<{ manualToggle: [value: boolean] }>();
const panelStyle = computed(() => ({
  '--reasoning-panel-height': panelHeight.value ? `${panelHeight.value}px` : undefined,
}));

function parseCssPx(value: string | null | undefined) {
  const parsed = Number.parseFloat(value || '');
  return Number.isFinite(parsed) ? parsed : 0;
}

function resolveLineHeightPx(style: CSSStyleDeclaration) {
  const rawLineHeight = (style.lineHeight || '').trim();
  const fontSize = parseCssPx(style.fontSize);
  const parsedLineHeight = Number.parseFloat(rawLineHeight);

  if (Number.isFinite(parsedLineHeight) && parsedLineHeight > 0) {
    if (rawLineHeight.endsWith('px')) return parsedLineHeight;
    if (rawLineHeight.endsWith('%') && fontSize > 0) return fontSize * (parsedLineHeight / 100);
    if (parsedLineHeight <= 4 && fontSize > 0) return fontSize * parsedLineHeight;
    return parsedLineHeight;
  }

  return fontSize > 0 ? fontSize * 1.32 : 0;
}

function measureStreamingContentMaxHeight(root: HTMLElement | null) {
  if (!root || typeof window === 'undefined' || typeof window.getComputedStyle !== 'function') {
    return STREAMING_REASONING_FALLBACK_MAX_HEIGHT;
  }

  const inner = (root.querySelector('.reasoning-inner') as HTMLElement | null) || root;
  const markdown = (inner.querySelector('.reasoning-markdown') as HTMLElement | null) || inner;
  const innerStyle = window.getComputedStyle(inner);
  const markdownStyle = window.getComputedStyle(markdown);
  const lineHeight = resolveLineHeightPx(markdownStyle) || resolveLineHeightPx(innerStyle);

  if (lineHeight <= 0) return STREAMING_REASONING_FALLBACK_MAX_HEIGHT;

  const verticalExtra =
    parseCssPx(innerStyle.paddingTop) +
    parseCssPx(innerStyle.paddingBottom) +
    parseCssPx(innerStyle.borderTopWidth) +
    parseCssPx(innerStyle.borderBottomWidth);

  return Math.ceil(lineHeight * STREAMING_REASONING_MAX_LINES + verticalExtra);
}

// 面板高度只变一次，列表在下一帧同步一次即可。
function requestOuterLayoutFollow() {
  const content = contentRef.value;
  if (!content || typeof CustomEvent === 'undefined') return;
  content.dispatchEvent(
    new CustomEvent(CHAT_LAYOUT_FOLLOW_EVENT, {
      bubbles: true,
      detail: { durationMs: 0 },
    }),
  );
}

function syncStreamingHeight() {
  const content = contentRef.value;
  if (!content) return false;
  const contentHeight = Math.ceil(content.scrollHeight || 0);
  const nextHeight = Math.min(contentHeight, measureStreamingContentMaxHeight(content));
  if (nextHeight <= 0) return false;
  const heightChanged = Math.abs(nextHeight - panelHeight.value) > 1;
  panelHeight.value = nextHeight;
  content.scrollTop = contentHeight;
  return heightChanged;
}

function cancelStreamingLayout() {
  streamingLayoutQueued = false;
  if (!streamingLayoutRaf) return;
  window.cancelAnimationFrame(streamingLayoutRaf);
  streamingLayoutRaf = 0;
}

/** 将密集流式 chunk 的布局读取合并为每帧至多一次。 */
function scheduleStreamingLayout() {
  if (!expanded.value || streamingLayoutQueued) return;
  streamingLayoutQueued = true;
  nextTick(() => {
    if (!props.streaming || !expanded.value) {
      streamingLayoutQueued = false;
      return;
    }
    streamingLayoutRaf = window.requestAnimationFrame(() => {
      streamingLayoutRaf = 0;
      streamingLayoutQueued = false;
      if (syncStreamingHeight()) requestOuterLayoutFollow();
    });
  });
}

function observeStreamingContent() {
  const content = contentRef.value;
  if (!content) return;

  if (typeof MutationObserver !== 'undefined') {
    contentMutationObserver = new MutationObserver(() => {
      if (props.streaming) scheduleStreamingLayout();
      if (bloom?.playState === 'paused' && expanded.value && !preparingMarkdown()) {
        bloom.play();
      }
    });
    contentMutationObserver.observe(content, {
      childList: true,
      characterData: true,
      subtree: true,
    });
  }

  if (typeof ResizeObserver !== 'undefined') {
    contentResizeObserver = new ResizeObserver(() => {
      if (props.streaming) scheduleStreamingLayout();
    });
    contentResizeObserver.observe(content);
  }
}

function preparingMarkdown() {
  return deferred.value && contentRef.value?.querySelector('.reasoning-markdown[aria-busy="true"]');
}

function clearInk() {
  bloom?.cancel();
  pressure?.layers.forEach(layer => layer.cancel());
  sheetRef.value?.style.removeProperty('mask-image');
  sheetRef.value?.style.removeProperty('mask-position');
  sheetRef.value?.style.removeProperty('mask-size');
  bloom = undefined;
  pressure = undefined;
}

function finishBloom() {
  clearInk();
  pressing.value = false;
  closing.value = false;
  if (!expanded.value) panelHeight.value = 0;
}

function playBloom(sheet: HTMLElement, opening: boolean) {
  if (
    !sheet.animate ||
    window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ||
    (!opening && bloom?.currentTime === 0) ||
    (opening && pressure?.retreat.currentTime === 0)
  ) {
    finishBloom();
    return;
  }
  if (pressing.value && sprayRef.value && pageRef.value) {
    if (pressure) {
      // 连点时两层从同一个时间点折返，避免浏览器在边界自动跳到另一端。
      for (const layer of pressure.layers) {
        layer.playbackRate = opening ? -1 : 1;
        layer.play();
      }
    } else {
      pressure = pressInk(sheet, pageRef.value, sprayRef.value);
      if (pressure) pressure.retreat.onfinish = finishBloom;
      else finishBloom();
    }
    // 退墨结束时正文已归位，纸边落下的墨滴可以继续走完自己的轨迹。
    if (!opening && pressure) spill = spillInk(pageRef.value, sprayRef.value);
    return;
  }
  if (!wash || (opening && !bloom)) wash = createInkBloom(wash?.first);
  if (!bloom) {
    sheet.style.setProperty('--ink-origin', wash.origin);
    sheet.style.maskImage = wash.image;
    sheet.style.maskPosition = wash.position;
    bloom = sheet.animate(wash.frames, { duration: BLOOM_MS, fill: 'both' });
    if (!opening) bloom.currentTime = BLOOM_MS;
    bloom.onfinish = finishBloom;
  }
  // 连点只改变播放方向，保留水痕当前的扩散进度。
  bloom.playbackRate = opening ? 1 : -1.8;
  // 阅读窗口已经就位。等后台解析的占位节点换成正文再落墨，避免对着骨架播放动画。
  if (opening && contentMutationObserver && preparingMarkdown()) {
    bloom.pause();
    bloom.currentTime = 0;
    return;
  }
  bloom.play();
  // 下方正文已就位，让底纸比墨迹晚一点退去，避免半透明边缘处叠字。
  if (!opening && paperRef.value) {
    const paper = paperRef.value;
    paper.style.maskImage = sheet.style.maskImage;
    paper.style.maskPosition = wash.position;
    const backing = paper.animate(wash.frames, {
      duration: BLOOM_MS,
      fill: 'both',
      easing: 'cubic-bezier(.25, .61, .45, 1)',
    });
    backing.currentTime = bloom.currentTime;
    backing.playbackRate = bloom.playbackRate;
  }
}

function setExpanded(opening: boolean) {
  if (opening === expanded.value) return;
  spill?.abort();
  spill = undefined;
  // 已铺满的墨面从下往上瓦解；还在洇开的局部笔触沿原路径收回，避免突然补全。
  if (!opening && !bloom) pressing.value = true;
  expanded.value = opening;
  closing.value = !opening;
  if (opening && !props.streaming) panelHeight.value = 0;
  if (!opening) cancelStreamingLayout();
  nextTick(() => {
    const sheet = sheetRef.value;
    if (!sheet || expanded.value !== opening) return;
    if (opening && props.streaming) syncStreamingHeight();
    requestOuterLayoutFollow();
    playBloom(sheet, opening);
  });
}

function toggleReasoning(event: MouseEvent) {
  const settle = captureReadingFlow(event.currentTarget as HTMLElement);
  emit('manualToggle', !expanded.value);
  setExpanded(!expanded.value);
  void settle?.();
}

watch(() => props.streaming, setExpanded, { immediate: true });

watch(
  () => props.text,
  () => {
    if (!props.streaming) return;
    scheduleStreamingLayout();
  },
);

onMounted(() => {
  warmInkStamps();
  observeStreamingContent();
});

onBeforeUnmount(() => {
  spill?.abort();
  clearInk();
  cancelStreamingLayout();
  contentMutationObserver?.disconnect();
  contentMutationObserver = null;
  contentResizeObserver?.disconnect();
  contentResizeObserver = null;
});
</script>

<style scoped>
.reasoning-block,
.reasoning-content-wrapper {
  overflow-anchor: none;
}
.reasoning-markdown {
  content-visibility: visible;
  contain-intrinsic-size: none;
}
.reasoning-toggle {
  display: flex;
  align-items: center;
  gap: 7px;
  min-height: 32px;
  max-width: 100%;
  flex-wrap: wrap;
  font-size: 14px;
  line-height: 1.5;
  color: var(--spark-text-muted);
  transition: color 0.18s;
}
.pen,
.reasoning-toggle:is(:hover, .is-thinking, [aria-expanded='true']) {
  color: var(--spark-primary);
}
.turn {
  transition: transform 0.28s var(--ease-paper);
}
[aria-expanded='true'] .turn {
  transform: rotate(180deg);
}
.is-thinking .pen {
  transform-origin: bottom left;
  animation: quill 1.4s ease-in-out infinite;
}
@keyframes quill {
  0%,
  100% {
    transform: rotate(-6deg);
  }
  30% {
    transform: translateX(3px) rotate(9deg);
  }
  55% {
    transform: translate(1px, -2px) rotate(-3deg);
  }
}
.reasoning-len {
  font-size: 12px;
  color: var(--spark-text-muted);
  font-variant-numeric: tabular-nums;
}
.reasoning-content-wrapper {
  position: relative;
  display: grid;
  grid-template: max-content / minmax(0, 1fr);
  height: 0;
  visibility: hidden;
}
.reasoning-content-wrapper.is-expanded {
  height: auto;
  visibility: visible;
}
.reasoning-content-wrapper.is-closing {
  visibility: visible;
  pointer-events: none;
  z-index: 2;
}
.ink-page {
  position: relative;
  isolation: isolate;
}
.retiring-paper,
.ink-window {
  grid-area: 1 / 1;
  mask-repeat: no-repeat;
}
.ink-window {
  display: grid;
  grid-template: max-content / minmax(0, 1fr);
  overflow: clip;
}
.reasoning-sheet {
  min-width: 0;
  mask-repeat: no-repeat;
}
/* 多出的半页只用来容纳断边，网格行高始终由正文决定。 */
.is-pressing .reasoning-sheet {
  height: 150%;
}
.ink-impact {
  /* 字迹留在原页，残墨可以进到纸边留白；不让溢出的笔触改变列表滚动宽度。 */
  --bleed: var(--ink-gutter, 8px);
  grid-area: 1 / 1;
  margin-inline: calc(-1 * var(--bleed));
  position: relative;
  overflow: clip;
  pointer-events: none;
  mask-image:
    linear-gradient(to right, transparent, black var(--bleed), black calc(100% - var(--bleed)), transparent),
    linear-gradient(transparent, black 11%, black 91%, transparent);
  mask-composite: intersect;
}
.ink-spray {
  position: absolute;
  inset: 0 var(--bleed) auto;
  height: 60%;
  opacity: 0;
  color: var(--spark-primary);
}
.ink-spray::before {
  content: '';
  position: absolute;
  inset: 0;
  mask: var(--ink-edge) center / 100% 100% no-repeat;
  background: color-mix(in oklab, currentColor 70%, var(--ink));
}
.retiring-paper,
.is-closing .reasoning-sheet {
  background: var(--paper);
}
.reasoning-content {
  --reading-height: min(48dvh, 460px);
  max-height: var(--reading-height);
  overflow: auto;
  overscroll-behavior: contain;
}
/* 后台解析和分批渲染期间沿用同一个阅读窗口，正文只需定位一次。 */
.reasoning-content.is-long {
  height: var(--reading-height);
}
.is-auto-streaming .reasoning-content {
  max-height: min(var(--reasoning-panel-height, 108px), 48dvh);
}
.is-closing .reasoning-content {
  max-height: min(var(--reasoning-panel-height, 460px), 48dvh);
  scrollbar-color: transparent transparent;
}
.reasoning-inner {
  padding: 10px 18px 13px;
  color: color-mix(in oklab, var(--ink) 77%, var(--paper));
  user-select: text;
}
.ink-page::before,
.ink-page::after {
  content: '';
  position: absolute;
  inset: 0;
  z-index: -1;
  pointer-events: none;
  mask: url('./ink-paper.svg') center / 100% 100% no-repeat;
}
.ink-page::before {
  background:
    radial-gradient(ellipse at 0% 27%, var(--wash), transparent 68%),
    radial-gradient(ellipse at 96% 100%, var(--wash), transparent 55%),
    var(--soft);
}
.ink-page::after {
  opacity: 0.025;
  background: radial-gradient(ellipse at var(--ink-origin, 0% 0%), var(--spark-primary), transparent 69%);
}
@media (prefers-reduced-motion: no-preference) {
  .is-expanded .ink-page::after {
    animation: dry-ink 780ms ease-out both;
  }
  @keyframes dry-ink {
    0%, 18% { opacity: 0.25; }
    100% { opacity: 0.025; }
  }
}
.reasoning-markdown {
  font-size: 14px;
  line-height: 1.6;
  color: inherit;
  --ms-text-body: 14px;
  --ms-leading-body: 1.6;
}
@media (prefers-reduced-motion: reduce) {
  .is-thinking .pen {
    animation: none;
  }
  .turn {
    transition: none;
  }
}
</style>
