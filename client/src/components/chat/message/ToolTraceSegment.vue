<template>
  <div class="tool-trace-bubble" :class="{ 'is-expandable': expandable }">
    <div class="tool-trace-list">
      <button
        type="button"
        class="tool-trace-chip"
        :class="[`is-${status}`, { 'is-expandable': expandable, 'is-expanded': expandable && expanded }]"
        :disabled="!expandable"
        :aria-expanded="expandable ? expanded : undefined"
        :aria-label="
          expandable
            ? label +
              ' · ' +
              (expanded
                ? t('components.chatMessageList.toolDetails.collapse')
                : t('components.chatMessageList.toolDetails.expand'))
            : undefined
        "
        @click="expandable && emit('toggle')"
      >
        <ClipboardList v-if="isWorkTracker" class="tool-trace-icon is-worktracker" :size="13" />
        <CircleCheck v-else-if="status === 'finished'" class="tool-trace-icon is-success" :size="13" />
        <CircleX v-else-if="status === 'failed'" class="tool-trace-icon is-failed" :size="13" />
        <CircleStop
          v-else-if="status === 'cancelled' || status === 'unconfirmed'"
          class="tool-trace-icon is-cancelled"
          :size="13"
        />
        <LoaderCircle v-else class="tool-trace-icon is-running" :size="13" />
        <span>{{ label }}</span>
        <ChevronDown
          v-if="expandable"
          class="tool-trace-expand-icon"
          :class="{ 'is-expanded': expanded }"
          :size="13"
        />
      </button>
    </div>
    <SparkCollapseTransition v-if="expandable" :show="expanded" no-opacity duration="0.2s">
      <WorkTrackerBoard v-if="isWorkTracker" class="tool-trace-detail" :result="segment.tool_result" />
      <div v-else class="tool-trace-detail tool-detail-sections">
        <section v-for="section in details.sections" :key="section.key" class="tool-detail-section">
          <h4 class="tool-detail-section-title">{{ t(section.labelKey) }}</h4>
          <div
            v-for="entry in section.entries"
            :key="`${section.key}-${entry.key}`"
            class="tool-detail-entry"
          >
            <div class="tool-detail-field-label">{{ t(entry.labelKey) }}</div>
            <pre class="tool-detail-value">{{ entry.text }}</pre>
          </div>
        </section>
      </div>
    </SparkCollapseTransition>
  </div>
</template>

<script setup lang="ts">
import { computed, type PropType } from 'vue';
import { useI18n } from 'vue-i18n';
import { ChevronDown, CircleCheck, CircleStop, CircleX, ClipboardList, LoaderCircle } from '@lucide/vue';
import SparkCollapseTransition from '@/components/share/SparkCollapseTransition.vue';
import WorkTrackerBoard from './WorkTrackerBoard.vue';
import type { MessageSegment } from './render';
import { adaptToolDetails } from './toolDetails';

const props = defineProps({
  segment: { type: Object as PropType<MessageSegment>, required: true },
  status: { type: String, required: true },
  label: { type: String, required: true },
  expanded: { type: Boolean, default: false },
});

const emit = defineEmits<{ toggle: [] }>();
const { t } = useI18n();
const toolName = computed(() => String(props.segment.tool_name || props.segment.toolName || '').trim());
const details = computed(() => adaptToolDetails(toolName.value, props.segment));
const hasError = computed(() => details.value.sections.some((section) => section.key === 'error'));
const isWorkTracker = computed(
  () =>
    toolName.value === 'work_tracker' &&
    props.status === 'finished' &&
    props.segment.tool_result !== undefined &&
    props.segment.tool_result !== null &&
    props.segment.tool_result !== '' &&
    !hasError.value,
);
const expandable = computed(() => isWorkTracker.value || details.value.expandable);
</script>

<style scoped>
.tool-trace-chip {
  display: flex;
  align-items: center;
  gap: 7px;
  max-width: 100%;
  padding: 4px 0;
  min-height: 32px;
  font-size: 14px;
  text-align: left;
  line-height: 1.55;
  color: var(--spark-text-muted);
  transition: color 0.22s;
  overflow-wrap: anywhere;
}
.tool-trace-chip:disabled {
  cursor: default;
  opacity: 1;
}
.tool-trace-icon {
  flex: none;
  width: 15px;
  height: 15px;
}
.tool-trace-chip.is-expandable:hover,
.tool-trace-chip.is-expanded,
.tool-trace-icon,
.tool-trace-chip.is-running,
.tool-trace-chip.is-started {
  color: var(--spark-primary);
}
.tool-trace-chip.is-failed,
.tool-trace-icon.is-failed {
  color: color-mix(in oklab, var(--spark-danger) 72%, var(--spark-text));
}
.tool-trace-icon.is-running {
  animation: spin 1.2s linear infinite;
}
.tool-trace-expand-icon {
  width: 13px;
  height: 13px;
  flex-shrink: 0;
  transition: transform 0.2s ease;
  opacity: 0.6;
}

.tool-trace-expand-icon.is-expanded {
  transform: rotate(180deg);
  opacity: 1;
}

.tool-trace-detail {
  user-select: text;
  max-height: min(48dvh, 460px);
  overflow: auto;
}

.tool-detail-sections {
  display: grid;
  gap: 10px;
  padding: 8px 10px 4px;
  min-width: 0;
}

.tool-detail-section {
  min-width: 0;
}

.tool-detail-section + .tool-detail-section {
  border-top: 1px solid var(--spark-border);
  padding-top: 8px;
}

.tool-detail-section-title,
.tool-detail-field-label {
  margin: 0 0 4px;
  color: var(--ink);
  font-size: 13px;
  font-weight: 600;
}

.tool-detail-field-label {
  color: var(--spark-primary);
  font-weight: 500;
}

.tool-detail-entry + .tool-detail-entry {
  margin-top: 8px;
}

.tool-detail-value {
  max-width: 100%;
  margin: 0;
  padding: 7px 8px;
  border: 1px solid var(--spark-border);
  border-radius: 6px;
  color: var(--spark-text);
  background: linear-gradient(115deg, var(--soft), transparent);
  font: inherit;
  font-size: 13px;
  line-height: 1.45;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  word-break: break-word;
  overflow-x: auto;
}

@media (prefers-reduced-motion: reduce) {
  .tool-trace-icon.is-running {
    animation: none;
  }
}

@keyframes spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}
</style>
