<template>
  <nav class="flow-nav" :class="{ 'is-dimmed': dimmed }" :aria-label="t('mobileFlow.steps.home')">
    <div class="flow-nav-track">
      <button
        v-for="(step, index) in steps"
        :key="step.id"
        type="button"
        class="nav-item"
        :class="{ 'is-active': currentStep === index }"
        :aria-current="currentStep === index ? 'step' : undefined"
        :aria-label="step.label"
        :title="step.label"
        @click="scrollToStep(index)"
      >
        <PaperMotif v-if="step.id !== 'home'" :name="step.id === 'lorebook' ? 'world' : step.id" />
        <House v-else :size="21" />
      </button>
    </div>
  </nav>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, type PropType } from 'vue';
import { useFlowNavigation } from './flowNavigation';
import PaperMotif from '@/components/share/PaperMotif.vue';
import { House } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
const { t } = useI18n();
type StepItem = { id: string; label: string };

const props = defineProps({
  steps: {
    type: Array as PropType<StepItem[]>,
    required: true,
  },
  currentStep: {
    type: Number,
    required: true,
  },
  /** 需要监听滚动以便导航自动淡出的滚动容器选择器。 */
  scrollSelector: {
    type: String,
    default: '.flow-container',
  },
});

/** 内容滚动停止后恢复导航可交互的延迟。 */
const SCROLL_IDLE_MS = 600;

/**
 * 内容滚动（含惯性滚动）期间导航淡出并暂停响应，
 * 避免手指在边缘滑动或惯性滚动结束时误触切换步骤。
 */
const dimmed = ref(false);
let scrollIdleTimer: ReturnType<typeof setTimeout> | null = null;

const navigate = useFlowNavigation();
function scrollToStep(index: number) {
  if (index === props.currentStep) return;
  tapFeedback();
  void navigate(index);
}

/** 轻触觉反馈；不支持的设备（如 iOS Safari）静默忽略。 */
function tapFeedback() {
  try {
    navigator.vibrate?.(6);
  } catch {
    // 触觉反馈属于增强体验，失败不影响导航。
  }
}

// 滚动是 non-bubbling 事件，只能捕获阶段监听；仅响应主滚动容器，忽略输入框等内部滚动。
function onContentScroll(event: Event) {
  const target = event.target as HTMLElement | null;
  if (!target || !target.matches?.(props.scrollSelector)) return;
  dimmed.value = true;
  if (scrollIdleTimer) clearTimeout(scrollIdleTimer);
  scrollIdleTimer = setTimeout(() => {
    dimmed.value = false;
  }, SCROLL_IDLE_MS);
}

onMounted(() => {
  document.addEventListener('scroll', onContentScroll, { capture: true, passive: true });
});

onBeforeUnmount(() => {
  document.removeEventListener('scroll', onContentScroll, { capture: true });
  if (scrollIdleTimer) clearTimeout(scrollIdleTimer);
});
</script>

<style scoped>
.flow-nav {
  position: fixed;
  z-index: 22;
  bottom: 0;
  left: 0;
  right: 0;
  padding: 4px 6px calc(5px + var(--sab, 0px));
  background: var(--paper);
  border-top: 1px solid var(--spark-border);
  transition: opacity 0.22s;
}
.flow-nav-track {
  display: flex;
  max-width: 550px;
  margin: auto;
}
.nav-item {
  flex: 1;
  display: grid;
  place-items: center;
  position: relative;
  height: 44px;
  color: var(--ink);
}
.nav-item .motif {
  width: 27px;
  height: 27px;
}
.nav-item.is-active {
  background: linear-gradient(180deg, var(--soft), transparent);
  color: var(--spark-primary);
}
.nav-item.is-active:before {
  content: '';
  position: absolute;
  top: -4px;
  width: 90%;
  height: 3px;
  background: currentColor;
  clip-path: polygon(0 55%, 78% 0, 100% 70%, 10% 100%);
  animation: paper-draw 0.25s;
}
.is-dimmed {
  opacity: 0.48;
  pointer-events: none;
}
</style>
