<script setup lang="ts">
import { computed, ref, useId } from 'vue';
import { useI18n } from 'vue-i18n';
import { ChevronDown, CircleAlert } from '@lucide/vue';
import { useAgentRegistry } from '@/composables/useAgentRegistry';
import { getToolNameLabelKey } from '@/components/stores/chat/toolUi';
import { isRunning, type ProcessStep } from './readingFlow';
import { CHAT_LAYOUT_FOLLOW_EVENT } from '../chatScrollEvents';
import ToolTraceSegment from './ToolTraceSegment.vue';
import ReasoningSegmentBubble from './ReasoningSegmentBubble.vue';

const props = defineProps<{ steps: ProcessStep[]; active: number; author: string }>();
const { t } = useI18n();
const { getAgentName } = useAgentRegistry();
const id = useId();
const expanded = ref(false);
const openTools = ref(new Set<number>());
const grouped = computed(() => props.steps.length > 1);
const thoughts = computed(() => props.steps.filter((step) => step.thought).length);
const calls = computed(() => props.steps.length - thoughts.value);
const current = computed(() => {
  for (let i = props.steps.length - 1; i >= 0; i--) {
    const step = props.steps[i];
    if (isRunning(step.status) || (step.thought && step.index === props.active)) return step;
  }
  return undefined;
});
const notices = computed(() => {
  const failed = props.steps.filter((s) => s.status === 'failed').length;
  const cancelled = props.steps.filter((s) => s.status === 'cancelled').length;
  return [
    failed && t('paper.callFailed', { count: failed }),
    cancelled && t('paper.callCancelled', { count: cancelled }),
    props.steps.some((s) => s.status === 'unconfirmed') && t('paper.callPending'),
  ]
    .filter(Boolean)
    .join(' · ');
});
function toolName({ segment }: ProcessStep) {
  const name = String(segment.tool_name || segment.toolName || '');
  if (name === 'delegate_task' && segment.target_agent)
    return t('components.chatMessageList.delegateTarget', {
      target: getAgentName(String(segment.target_agent)),
    });
  const key = getToolNameLabelKey(name, segment);
  return key ? t(key) : t('components.chatMessageList.toolFallback');
}
function toolLabel(step: ProcessStep) {
  const { status, segment } = step;
  const prefix =
    status === 'unconfirmed'
      ? t('paper.callPending')
      : status === 'failed'
        ? t('components.chatMessageList.toolStatus.failed')
        : status === 'cancelled'
          ? t('components.chatMessageList.toolStatus.cancelled')
          : isRunning(status)
            ? t('components.chatMessageList.toolStatus.running')
            : t('components.chatMessageList.toolStatus.finished');
  const agent =
    segment.source_agent && segment.tool_name !== 'delegate_task' && segment.source_agent !== props.author
      ? getAgentName(segment.source_agent)
      : '';
  return [
    prefix + ' ' + toolName(step),
    agent,
    segment.duration && segment.duration > 0 ? segment.duration + 's' : '',
    status === 'failed' && segment.message,
  ]
    .filter(Boolean)
    .join(' · ');
}
const summary = computed(() => {
  if (current.value)
    return current.value.thought ? t('components.chatMessageList.thinkingDeep') : toolLabel(current.value);
  return [
    thoughts.value && t('paper.thoughtCount', { count: thoughts.value }),
    calls.value && t('paper.callCount', { count: calls.value }),
  ]
    .filter(Boolean)
    .join(' · ');
});
function inspect(event: MouseEvent) {
  if (!(event.target instanceof Element) || !event.target.closest('button[aria-expanded]')) return;
  event.target.dispatchEvent(
    new CustomEvent(CHAT_LAYOUT_FOLLOW_EVENT, { bubbles: true, detail: { intent: 'inspect' } }),
  );
}
function toggleTool(index: number) {
  if (openTools.value.has(index)) openTools.value.delete(index);
  else openTools.value.add(index);
  // 第一条详情已被主动打开时，随后到达的调用不能把它收起。
  if (!grouped.value) expanded.value = openTools.value.has(index);
}
</script>
<template>
  <div class="activity-fold" @click.capture="inspect" :class="{ grouped, 'is-live': !!current }">
    <button
      v-if="grouped"
      class="fold-trigger"
      type="button"
      :aria-expanded="expanded"
      :aria-controls="expanded ? id : undefined"
      @click="expanded = !expanded"
    >
      <svg class="thread" viewBox="0 0 38 18" aria-hidden="true">
        <path d="M1 13Q7 13 11 8T19 9T27 8T37 6" fill="none" stroke="currentColor" stroke-linecap="round" />
        <g fill="currentColor">
          <circle cx="4" cy="12.5" r="2" />
          <path d="M14 2Q15 6 18 6Q15 7 14 10Q13 7 10 6Q13 6 14 2M30 3L34 6L30 9L27 6Z" />
        </g>
      </svg>
      <span class="fold-title" :title="summary" aria-live="polite">{{ summary }}</span>
      <span v-if="notices" class="notice"><CircleAlert :size="14" />{{ notices }}</span>
      <ChevronDown class="fold-arrow" :size="14" />
    </button>
    <Transition name="unfurl">
      <div v-if="!grouped || expanded" :id="id" class="fold-window">
        <div class="fold-lines">
          <template v-for="step in steps" :key="step.index">
            <ReasoningSegmentBubble
              v-if="step.thought"
              :text="step.thought"
              :agent-name="
                grouped && step.segment.source_agent && step.segment.source_agent !== author
                  ? getAgentName(step.segment.source_agent)
                  : ''
              "
              :streaming="step.index === active"
              @manual-toggle="
                (value) => {
                  if (!grouped) expanded = value;
                }
              "
            />
            <ToolTraceSegment
              v-else
              :segment="step.segment"
              :status="step.status"
              :label="toolLabel(step)"
              :expanded="openTools.has(step.index)"
              @toggle="toggleTool(step.index)"
            />
          </template>
        </div>
      </div>
    </Transition>
  </div>
</template>
<style scoped>
.activity-fold {
  display: contents;
  color: var(--spark-text-muted);
  font-size: 14px;
}
.activity-fold:not(.grouped) > .fold-window,
.activity-fold:not(.grouped) > .fold-window > .fold-lines,
.activity-fold:not(.grouped) > .fold-window > .fold-lines > :deep(.reasoning-bubble),
.activity-fold:not(.grouped) > .fold-window > .fold-lines > :deep(.reasoning-bubble > .reasoning-block),
.activity-fold:not(.grouped) > .fold-window > .fold-lines > :deep(.tool-trace-bubble) {
  display: contents;
}
.fold-trigger,
.activity-fold:not(.grouped)
  > .fold-window
  > .fold-lines
  :deep(.reasoning-bubble > .reasoning-block > .reasoning-toggle),
.activity-fold:not(.grouped)
  > .fold-window
  > .fold-lines
  :deep(.tool-trace-bubble > .tool-trace-list) {
  grid-column: -2 / -1;
  grid-row: 1;
  justify-self: start;
  min-width: 0;
  max-width: 100%;
}
.grouped .fold-window,
.activity-fold:not(.grouped)
  > .fold-window
  > .fold-lines
  :deep(.reasoning-bubble > .reasoning-block > .reasoning-content-wrapper),
.activity-fold:not(.grouped)
  > .fold-window
  > .fold-lines
  :deep(.tool-trace-bubble > .spark-collapse-grid) {
  grid-column: 1 / -1;
  grid-row: 2;
  min-width: 0;
}
.fold-trigger,
.notice {
  display: flex;
  align-items: center;
  gap: 7px;
}
.fold-trigger {
  position: relative;
  min-height: 32px;
  text-align: left;
  max-width: 100%;
  isolation: isolate;
  transition: color 0.22s;
}
.fold-trigger::before {
  content: '';
  position: absolute;
  inset: 3px -8px;
  z-index: -1;
  background: linear-gradient(100deg, var(--soft), transparent);
  clip-path: polygon(1% 15%, 44% 1%, 100% 8%, 98% 88%, 0 100%);
  transform: scaleX(0.3);
  transform-origin: left;
  opacity: 0;
  transition:
    transform 0.42s var(--ease-paper),
    opacity 0.25s;
}
.fold-trigger:is(:hover, [aria-expanded='true'])::before {
  opacity: 1;
  transform: none;
}
.fold-trigger:is(:hover, [aria-expanded='true']),
.is-live .fold-trigger,
.thread {
  color: var(--spark-primary);
}
.thread {
  width: 34px;
  flex: none;
  overflow: visible;
}
.is-live .thread path:first-child {
  stroke-dasharray: 12 5;
  animation: write 1.45s linear infinite;
}
.is-live .thread g {
  animation: glow 1s alternate ease-in-out infinite;
}
.fold-title {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.fold-arrow,
.notice svg {
  flex: none;
}
.fold-arrow {
  transition: transform 0.28s var(--ease-paper);
}
[aria-expanded='true'] .fold-arrow {
  transform: rotate(180deg);
}
.notice {
  flex: none;
  max-width: 70%;
  color: color-mix(in oklab, var(--spark-danger) 72%, var(--spark-text));
  font-size: 13px;
  line-height: 1.4;
}
.grouped .fold-window {
  display: grid;
  grid-template-rows: 1fr;
}
.grouped .fold-lines {
  max-height: min(48dvh, 540px);
  overflow: auto;
  min-height: 0;
  position: relative;
  margin-top: 2px;
  margin-inline: calc(-1 * var(--ink-gutter));
  padding-inline: calc(24px + var(--ink-gutter)) var(--ink-gutter);
  background: linear-gradient(var(--rule), var(--rule)) calc(11px + var(--ink-gutter)) 0/1px 100% no-repeat;
}
.grouped .fold-lines > * {
  position: relative;
}
.grouped .fold-lines > *::before {
  content: '';
  position: absolute;
  top: 13px;
  left: -15px;
  width: 5px;
  height: 5px;
  background: var(--spark-primary);
  transform: rotate(45deg);
  outline: 3px solid var(--paper);
}
.unfurl-enter-active,
.unfurl-leave-active {
  transition:
    grid-template-rows 0.32s var(--ease-paper),
    opacity 0.22s;
}
.grouped .unfurl-enter-from,
.grouped .unfurl-leave-to {
  grid-template-rows: 0fr;
  opacity: 0;
}
.unfurl-enter-active .fold-lines,
.unfurl-leave-active .fold-lines {
  overflow: hidden;
}
@keyframes write {
  to {
    stroke-dashoffset: -34;
  }
}
@keyframes glow {
  from {
    opacity: 0.4;
  }
  to {
    opacity: 1;
  }
}
@media (prefers-reduced-motion: reduce) {
  .is-live .thread * {
    animation: none !important;
  }
  .unfurl-enter-active,
  .unfurl-leave-active,
  .fold-arrow {
    transition: none;
  }
}
</style>
