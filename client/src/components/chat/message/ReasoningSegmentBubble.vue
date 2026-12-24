<template>
  <div class="reasoning-bubble">
    <div class="reasoning-block" :class="{ 'is-revealing': expanded || animating }">
      <button
        type="button"
        class="reasoning-toggle"
        :class="{ 'is-thinking': streaming }"
        :aria-expanded="desiredExpanded"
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
        :inert="!desiredExpanded"
        :class="{
          'is-expanded': expanded,
          'is-closing': phase === 'closing',
          'is-reading': expanded && !streaming && !animating && phase === '',
          'is-auto-streaming': autoExpandedOnce && streaming,
        }"
        :style="panelStyle"
      >
        <div ref="contentRef" class="reasoning-content">
          <div v-if="streaming || expanded || animating" class="reasoning-inner">
            <MarkdownRenderer
              class="reasoning-markdown"
              :content="text"
              :streaming="streaming"
              :deferred="!streaming && text.length > DEFERRED_REASONING_CHAR_THRESHOLD"
              :max-live-nodes="CHAT_MARKDOWN_MAX_LIVE_NODES"
            />
          </div>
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

type RevealPhase = '' | 'opening' | 'closing';

const STREAMING_REASONING_MAX_LINES = 5;
const STREAMING_REASONING_FALLBACK_MAX_HEIGHT = 108;
const REASONING_REVEAL_TIMER_MS = 360;
const REASONING_HEIGHT_STABLE_FRAMES = 2;
const REASONING_HEIGHT_MAX_SAMPLES = 5;
const REASONING_INTRINSIC_PLACEHOLDER_GAP_PX = 32;
const DEFERRED_REASONING_CHAR_THRESHOLD = 6000;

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
const expanded = ref(false);
const autoExpandedOnce = ref(false);
const animating = ref(false);
const phase = ref<RevealPhase>('');
const desiredExpanded = ref(false);
const panelHeight = ref(0);
const measuredHeight = ref(0);
const layoutVersion = ref(0);
let animationTimer = 0;
let streamingLayoutRaf = 0;
let streamingLayoutQueued = false;
let contentMutationObserver: MutationObserver | null = null;
let contentResizeObserver: ResizeObserver | null = null;

const panelId = useId();
const emit = defineEmits<{ manualToggle: [value: boolean] }>();
const panelStyle = computed(() => ({
  '--reasoning-panel-height': `${Math.max(0, panelHeight.value)}px`,
}));

function clearAnimationTimer() {
  if (!animationTimer) return;
  window.clearTimeout(animationTimer);
  animationTimer = 0;
}

function bumpLayoutVersion() {
  layoutVersion.value += 1;
  return layoutVersion.value;
}

function isLayoutVersionCurrent(version: number) {
  return layoutVersion.value === version;
}

function getWrapperElement() {
  return contentRef.value?.closest('.reasoning-content-wrapper') as HTMLElement | null;
}

function getVisibleHeight() {
  const wrapper = getWrapperElement();
  if (!wrapper) return panelHeight.value;
  return Math.max(0, Math.round(wrapper.getBoundingClientRect().height));
}

function measureRenderedChildHeight(root: HTMLElement) {
  const inner = (root.querySelector('.reasoning-inner') as HTMLElement | null) || root;
  const markdown = (inner.querySelector('.reasoning-markdown') as HTMLElement | null) || inner;
  const innerRect = inner.getBoundingClientRect();
  const paddingBottom = parseCssPx(window.getComputedStyle(inner).paddingBottom);
  let bottom = 0;

  for (const child of Array.from(markdown.children || []) as HTMLElement[]) {
    const rect = child.getBoundingClientRect();
    if (rect.width <= 0 && rect.height <= 0) continue;
    bottom = Math.max(bottom, rect.bottom - innerRect.top);
  }

  return bottom > 0 ? Math.ceil(bottom + paddingBottom) : 0;
}

function measureRenderedContentHeight(root: HTMLElement | null) {
  if (!root) return 0;
  const scrollHeight = Math.ceil(root.scrollHeight || 0);
  if (scrollHeight > 0 && typeof window !== 'undefined' && typeof window.getComputedStyle === 'function') {
    const markdown = root.querySelector('.reasoning-markdown') as HTMLElement | null;
    if (markdown) {
      const markdownStyle = window.getComputedStyle(markdown);
      const markdownHeight = Math.ceil(markdown.getBoundingClientRect().height || 0);
      const childHeight = measureRenderedChildHeight(root);
      const usesIntrinsicPlaceholder =
        markdownStyle.contentVisibility === 'auto' &&
        childHeight > 0 &&
        markdownHeight - childHeight >= REASONING_INTRINSIC_PLACEHOLDER_GAP_PX &&
        scrollHeight - childHeight >= REASONING_INTRINSIC_PLACEHOLDER_GAP_PX;
      if (usesIntrinsicPlaceholder) return childHeight;
    }
  }
  if (scrollHeight > 0) return scrollHeight;
  return Math.ceil(root.getBoundingClientRect().height || 0);
}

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

function measurePanelHeight(streaming = props.streaming) {
  const fullHeight = measureRenderedContentHeight(contentRef.value);
  if (!streaming) return fullHeight;
  if (fullHeight <= 0) return 0;
  return Math.min(fullHeight, measureStreamingContentMaxHeight(contentRef.value));
}

function getTargetHeight(streaming = props.streaming) {
  const measured = measurePanelHeight(streaming);
  if (measured > 0) return measured;
  if (measuredHeight.value > 0) {
    return streaming
      ? Math.min(measuredHeight.value, measureStreamingContentMaxHeight(contentRef.value))
      : measuredHeight.value;
  }
  return streaming ? measureStreamingContentMaxHeight(contentRef.value) : 0;
}

function finishRevealAnimation(nextHeight: number) {
  clearAnimationTimer();
  animating.value = false;
  phase.value = '';
  panelHeight.value = nextHeight;
}

function animateReveal(nextPhase: Exclude<RevealPhase, ''>, nextHeight: number, onDone?: () => void) {
  clearAnimationTimer();
  animating.value = true;
  phase.value = nextPhase;
  panelHeight.value = nextHeight;
  animationTimer = window.setTimeout(() => {
    if (onDone) {
      onDone();
    } else {
      finishRevealAnimation(nextHeight);
    }
    animationTimer = 0;
  }, REASONING_REVEAL_TIMER_MS);
}

function flushLayout() {
  void getWrapperElement()?.offsetHeight;
}

function waitAnimationFrame() {
  return new Promise<void>((resolve) => {
    if (typeof window === 'undefined' || typeof window.requestAnimationFrame !== 'function') {
      resolve();
      return;
    }
    window.requestAnimationFrame(() => resolve());
  });
}

async function measureStableTargetHeight(streaming = props.streaming, version: number) {
  let lastHeight = 0;
  let stableFrames = 0;

  for (let index = 0; index < REASONING_HEIGHT_MAX_SAMPLES; index += 1) {
    await waitAnimationFrame();
    if (!isLayoutVersionCurrent(version)) return 0;

    const nextHeight = getTargetHeight(streaming);
    if (lastHeight > 0 && nextHeight > 0 && Math.abs(nextHeight - lastHeight) <= 1) {
      stableFrames += 1;
    } else {
      stableFrames = 0;
    }
    lastHeight = nextHeight;

    if (stableFrames >= REASONING_HEIGHT_STABLE_FRAMES - 1) {
      break;
    }
  }

  return lastHeight || getTargetHeight(streaming);
}

function scrollToBottom() {
  const content = contentRef.value;
  if (!content) return;
  content.scrollTop = content.scrollHeight;
}

/** 通知外层聊天列表在高度动画期间持续跟随底部。 */
function requestOuterLayoutFollow(durationMs = 0) {
  const content = contentRef.value;
  if (!content || typeof CustomEvent === 'undefined') return;
  content.dispatchEvent(
    new CustomEvent(CHAT_LAYOUT_FOLLOW_EVENT, {
      bubbles: true,
      detail: { durationMs },
    }),
  );
}

function syncStreamingHeight() {
  const content = contentRef.value;
  if (!content) return;
  const contentHeight = Math.ceil(content.scrollHeight || 0);
  const nextHeight = Math.min(contentHeight, measureStreamingContentMaxHeight(content));
  if (nextHeight <= 0) return;
  const heightChanged = Math.abs(nextHeight - panelHeight.value) > 1;
  panelHeight.value = nextHeight;
  measuredHeight.value = nextHeight;
  content.scrollTop = contentHeight;
  if (heightChanged) requestOuterLayoutFollow(REASONING_REVEAL_TIMER_MS);
}

function cancelStreamingLayout() {
  streamingLayoutQueued = false;
  if (!streamingLayoutRaf) return;
  window.cancelAnimationFrame(streamingLayoutRaf);
  streamingLayoutRaf = 0;
}

/** 将密集流式 chunk 的布局读取合并为每帧至多一次。 */
function scheduleStreamingLayout() {
  if (streamingLayoutQueued) return;
  streamingLayoutQueued = true;
  nextTick(() => {
    if (!props.streaming) {
      streamingLayoutQueued = false;
      return;
    }
    streamingLayoutRaf = window.requestAnimationFrame(() => {
      streamingLayoutRaf = 0;
      streamingLayoutQueued = false;
      syncStreamingHeight();
    });
  });
}

function observeStreamingContent() {
  const content = contentRef.value;
  if (!content) return;

  if (typeof MutationObserver !== 'undefined') {
    contentMutationObserver = new MutationObserver(() => {
      if (props.streaming) scheduleStreamingLayout();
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

function openPanel(streaming = props.streaming) {
  clearAnimationTimer();
  const version = bumpLayoutVersion();
  const wrapper = getWrapperElement();
  if (wrapper) {
    wrapper.style.height = '';
    wrapper.style.overflow = '';
    wrapper.style.transition = '';
  }

  expanded.value = true;
  phase.value = 'opening';
  desiredExpanded.value = true;
  panelHeight.value = 0;

  nextTick(async () => {
    // 先让展开态真正落到 DOM，再测目标高度，避免折叠态窄宽度把首展高度量虚高。
    if (!isLayoutVersionCurrent(version) || !expanded.value || !desiredExpanded.value) return;

    const targetHeight = await measureStableTargetHeight(streaming, version);
    if (!isLayoutVersionCurrent(version) || !expanded.value || !desiredExpanded.value) return;

    flushLayout();
    animateReveal('opening', targetHeight, () => {
      // 动画结束后再按最终布局落一次实高，防止流式 Markdown 首次成型时高度仍有轻微漂移。
      const nextMeasuredHeight = measurePanelHeight(streaming) || targetHeight;
      measuredHeight.value = nextMeasuredHeight;
      finishRevealAnimation(nextMeasuredHeight);
      requestOuterLayoutFollow();
    });
    requestOuterLayoutFollow(REASONING_REVEAL_TIMER_MS);
    scrollToBottom();
  });
}

function closePanel() {
  clearAnimationTimer();
  bumpLayoutVersion();

  desiredExpanded.value = false;
  expanded.value = true;
  panelHeight.value = getVisibleHeight();

  flushLayout();
  animateReveal('closing', 0, () => {
    expanded.value = false;
    finishRevealAnimation(0);
    // 收起完成后 content-visibility 和正文布局可能再次改变，继续通知外层跟随最终底部。
    requestOuterLayoutFollow();
  });
  // 收起动画期间列表高度持续变化，外层必须逐帧跟随，避免滚动位置停在旧底部。
  requestOuterLayoutFollow(REASONING_REVEAL_TIMER_MS);
}

function toggleReasoning() {
  emit('manualToggle', !desiredExpanded.value);
  if (desiredExpanded.value) {
    closePanel();
    return;
  }
  openPanel();
}

watch(
  () => props.streaming,
  (streaming, wasStreaming) => {
    if (streaming) {
      if (!autoExpandedOnce.value) {
        autoExpandedOnce.value = true;
        if (!expanded.value) {
          openPanel(true);
          return;
        }
      }
      scheduleStreamingLayout();
      return;
    }

    if (wasStreaming && autoExpandedOnce.value && expanded.value && desiredExpanded.value) {
      closePanel();
    }
  },
  { immediate: true },
);

watch(
  () => props.text,
  () => {
    if (!props.streaming) return;
    scheduleStreamingLayout();
  },
);

onMounted(() => {
  observeStreamingContent();
});

onBeforeUnmount(() => {
  clearAnimationTimer();
  cancelStreamingLayout();
  contentMutationObserver?.disconnect();
  contentMutationObserver = null;
  contentResizeObserver?.disconnect();
  contentResizeObserver = null;
});
</script>

<style scoped>
.reasoning-block.is-revealing,
.reasoning-block.is-revealing .reasoning-content-wrapper {
  overflow-anchor: none;
}
.reasoning-block.is-revealing .reasoning-markdown {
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
  height: 0;
  overflow: hidden;
  contain: layout paint style;
  transition: height 320ms cubic-bezier(0.22, 0.72, 0.16, 1);
  max-height: min(48dvh, 460px);
}

.reasoning-content-wrapper.is-expanded {
  height: var(--reasoning-panel-height, auto);
}

.reasoning-content-wrapper.is-reading {
  height: auto;
}
.reasoning-content-wrapper.is-closing {
  height: 0;
}

.reasoning-content {
  overflow: hidden;
  min-height: auto;
}

.reasoning-content-wrapper.is-auto-streaming .reasoning-content {
  height: 100%;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.reasoning-inner {
  padding: 5px 15px 9px;
  border-inline-start: 1px solid var(--rule);
  background: linear-gradient(100deg, var(--soft), transparent 68%);
  color: color-mix(in oklab, var(--ink) 72%, var(--paper));
  user-select: text;
}
.reasoning-markdown {
  font-size: 14px;
  line-height: 1.6;
  color: inherit;
  --ms-text-body: 14px;
  --ms-leading-body: 1.6;
}
.reasoning-content-wrapper.is-expanded:not(.is-auto-streaming) .reasoning-content {
  max-height: min(48dvh, 460px);
  overflow: auto;
}
@media (prefers-reduced-motion: reduce) {
  .is-thinking .pen {
    animation: none;
  }
  .reasoning-content-wrapper,
  .turn {
    transition: none;
  }
}
</style>
