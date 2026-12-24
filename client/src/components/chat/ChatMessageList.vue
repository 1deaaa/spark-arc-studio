<template>
  <div ref="listRef" class="chat-list" :class="extraClass" @scroll.passive="onListScroll">
    <div class="chat-list-content">
      <div v-if="!loading && (history || []).length === 0 && !lastError" class="chat-empty-state">
        <slot name="empty-state">
          <div class="chat-hint">{{ t('components.chatMessageList.noMessages') }}</div>
        </slot>
      </div>
      <template
        v-for="({ message: m, displayContent, segments, flow, renderable, key }, idx) in renderItems"
        :key="key"
      >
        <div v-if="renderable" class="chat-msg" :class="m.role">
          <div class="chat-bubble-container">
            <!-- 编辑模式 -->
            <div
              v-if="editingMessageId != null && editingMessageId === getMutableMessageId(m)"
              class="chat-bubble"
            >
              <ui-input
                v-model:value="editingContentLocal"
                type="textarea"
                size="small"
                :autosize="{ minRows: 1, maxRows: 5 }"
                @keydown="onEditKeydown($event, getMutableMessageId(m))"
              />
              <div class="edit-actions">
                <ui-button size="tiny" quaternary @click="cancelEdit">{{ t('common.cancel') }}</ui-button>
                <ui-button size="tiny" type="primary" @click="saveEdit(getMutableMessageId(m))">{{
                  t('components.chatMessageList.send')
                }}</ui-button>
              </div>
            </div>
            <!-- 用户消息 -->
            <div v-else-if="m.role === 'user'" class="chat-bubble">
              <MarkdownRenderer
                v-if="typeof displayContent === 'string' && displayContent"
                :content="displayContent"
                :deferred="shouldDeferMarkdown(displayContent)"
                :max-live-nodes="CHAT_MARKDOWN_MAX_LIVE_NODES"
              />
              <pre v-else-if="m.content && typeof m.content === 'object'" class="chat-json">{{
                formatObject(m.content)
              }}</pre>
            </div>
            <!-- 助手消息：按 segments 顺序渲染 -->
            <template v-else-if="m.role === 'assistant'">
              <template v-for="{ segment: seg, index: segIdx, steps, author } in flow.lines" :key="segIdx">
                <div v-if="author || steps.length" class="manuscript-line">
                  <span v-if="author" class="byline">
                    <AgentAvatar as="span" :agent-id="author" :size="23" :active="flow.active === segIdx" />
                    {{ getAgentName(author) }}
                  </span>
                  <ActivityFold v-if="steps.length" :steps="steps" :active="flow.active" :author="author" />
                </div>
                <ContextCompactionSegment
                  v-if="seg.type === 'context_compaction' || seg.type === 'context_compaction_summary'"
                  :segment="seg"
                  :expanded="!!contextSummaryExpanded[getContextSummaryKey(m, idx, segIdx)]"
                  @toggle="toggleContextSummary(getContextSummaryKey(m, idx, segIdx))"
                />
                <div
                  v-else-if="seg.type === 'text' && seg.text"
                  class="chat-bubble manuscript-text"
                  :class="{ 'is-writing': flow.active === segIdx }"
                >
                  <MarkdownRenderer
                    :content="seg.text"
                    :streaming="flow.active === segIdx"
                    :deferred="shouldDeferMarkdown(seg.text, flow.active === segIdx)"
                    :max-live-nodes="CHAT_MARKDOWN_MAX_LIVE_NODES"
                  />
                </div>
                <div v-else-if="seg.type === 'json'" class="chat-bubble manuscript-text">
                  <pre class="chat-json">{{ formatObject(seg.content) }}</pre>
                </div>
              </template>
              <DeliveryReceipt :metadata="m.metadata" @review="openReview" />
            </template>
            <div
              class="message-footer"
              v-if="
                m.role === 'user'
                  ? editingMessageId == null
                  : !sending &&
                    (segments.some(
                      (s) => s.type !== 'context_compaction' && s.type !== 'context_compaction_summary',
                    ) ||
                      getMessageWindowTokenLabel(m))
              "
            >
              <div
                class="message-actions"
                v-if="
                  m.role === 'user'
                    ? editingMessageId == null
                    : !sending &&
                      segments.some(
                        (s) => s.type !== 'context_compaction' && s.type !== 'context_compaction_summary',
                      )
                "
              >
                <button
                  type="button"
                  v-if="displayContent"
                  :aria-label="t('components.chatMessageList.copy')"
                  :title="t('components.chatMessageList.copy')"
                  @click="copyMessageContent(m)"
                >
                  <Copy :size="15" />
                </button>
                <button
                  v-if="m.role === 'user'"
                  type="button"
                  :disabled="!canMutateMessage(m)"
                  :aria-label="t(canMutateMessage(m) ? 'common.edit' : 'components.chatMessageList.syncWaitEdit')"
                  :title="t(canMutateMessage(m) ? 'common.edit' : 'components.chatMessageList.syncWaitEdit')"
                  @click="canMutateMessage(m) && emit('start-edit', m)"
                >
                  <PencilLine :size="15" />
                </button>
                <UiDropdown
                  :options="messageOptions(m, idx)"
                  @select="(action) => onMessageAction(action, m, idx)"
                >
                  <button type="button" :aria-label="t('paper.messageMenu')" :title="t('paper.messageMenu')">
                    <Ellipsis :size="18" />
                  </button>
                </UiDropdown>
              </div>
              <ui-tooltip v-if="m.role === 'assistant' && !sending && getMessageWindowTokenLabel(m)" trigger="hover">
                <template #trigger
                  ><span class="context-window-pill">{{ getMessageWindowTokenLabel(m) }}</span></template
                >
                {{ getMessageWindowTokenHint(m) }}
              </ui-tooltip>
            </div>
          </div>
        </div>
      </template>
      <div v-if="lastError" class="chat-msg assistant chat-error-msg">
        <div class="chat-bubble-container">
          <SparkAlert
            type="error"
            :title="t('components.chatMessageList.errorTitle')"
            :closable="true"
            role="alert"
            class="chat-error-alert"
          >
            <div class="chat-error-detail">{{ lastError }}</div>
            <div class="chat-error-hint">{{ t('components.chatMessageList.errorSubtitle') }}</div>
          </SparkAlert>
        </div>
      </div>

      <!-- 重试状态提示 -->
      <div v-if="retryAttempt != null && sending" class="chat-msg assistant retry-msg">
        <div class="chat-role">
          <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" class="ai-icon">
            <path d="M12 2L14.5 9.5L22 12L14.5 14.5L12 22L9.5 14.5L2 12L9.5 9.5L12 2Z" fill="currentColor" />
          </svg>
        </div>
        <div class="chat-bubble-container">
          <div class="chat-bubble retry-bubble">
            <div class="retry-indicator">
              <svg class="retry-spinner" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                <path
                  d="M1 4v6h6"
                  stroke="currentColor"
                  stroke-width="2"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                />
                <path
                  d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"
                  stroke="currentColor"
                  stroke-width="2"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                />
              </svg>
              <span class="retry-text">
                {{
                  retryMode === 'transport'
                    ? t('components.chatMessageList.reconnecting', { attempt: retryAttempt })
                    : t('components.chatMessageList.retrying', {
                        attempt: retryAttempt,
                        max: retryMaxRetries,
                      })
                }}
              </span>
            </div>
            <div v-if="retryErrorSummary" class="retry-error-summary">{{ retryErrorSummary }}</div>
          </div>
        </div>
      </div>

      <!-- 思考中动画 -->
      <div v-if="showPendingThinking" class="chat-msg assistant thinking-msg">
        <div class="chat-role">
          <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" class="ai-icon">
            <path d="M12 2L14.5 9.5L22 12L14.5 14.5L12 22L9.5 14.5L2 12L9.5 9.5L12 2Z" fill="currentColor" />
          </svg>
        </div>
        <div class="chat-bubble-container">
          <ui-popover
            v-if="!toolCalling"
            trigger="manual"
            :show="thinkingNoticeVisible"
            :show-arrow="true"
            placement="top"
          >
            <template #trigger>
              <div
                class="chat-bubble thinking-bubble notice-enabled"
                @mouseenter="openThinkingNotice"
                @mouseleave="closeThinkingNotice"
                @click="toggleThinkingNotice"
              >
                <div class="thinking-indicator">
                  <svg
                    class="thinking-spinner"
                    viewBox="0 0 24 24"
                    fill="none"
                    xmlns="http://www.w3.org/2000/svg"
                  >
                    <circle
                      cx="12"
                      cy="12"
                      r="10"
                      stroke="currentColor"
                      stroke-width="2"
                      stroke-opacity="0.2"
                    />
                    <path
                      d="M12 2a10 10 0 0 1 10 10"
                      stroke="currentColor"
                      stroke-width="2"
                      stroke-linecap="round"
                    />
                  </svg>
                  <span class="thinking-text">{{ thinkingDisplayText }}</span>
                </div>
              </div>
            </template>
            <div class="thinking-info-popover">{{ thinkingNoticeText }}</div>
          </ui-popover>
          <div v-else class="chat-bubble thinking-bubble tool-calling-bubble">
            <div class="thinking-indicator tool-calling-indicator">
              <svg
                class="tool-calling-spinner"
                viewBox="0 0 24 24"
                fill="none"
                xmlns="http://www.w3.org/2000/svg"
              >
                <circle cx="12" cy="12" r="8.5" class="tool-ring" />
                <path
                  d="M12 5.5L13.9 10.1L18.5 12L13.9 13.9L12 18.5L10.1 13.9L5.5 12L10.1 10.1L12 5.5Z"
                  class="tool-core"
                />
                <circle cx="20.5" cy="12" r="1.5" class="tool-satellite" />
              </svg>
              <span class="thinking-text">{{ thinkingDisplayText }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
    <component v-if="reviewPanel" :is="reviewPanel" ref="reviewRef" dialog-only :project="reviewProject" />
  </div>
</template>

<script setup lang="ts">
/**
 * 聊天消息列表子组件
 * 从 GlobalChatFloat.vue 提取的桌面端/移动端共用消息渲染模板
 * 模板和对应的 scoped CSS 一同搬运，确保样式完整
 */
import { useProjectStore } from '@/components/stores/projectStore';
import { Copy, Ellipsis, PencilLine, RotateCcw, Trash2 } from '@lucide/vue';
import { h, computed, nextTick, shallowRef, ref, type PropType } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiDropdown, UiButton, UiInput, UiPopover, UiTooltip, useMessage } from '@/components/controls';
import MarkdownRenderer from '@/components/share/MarkdownRenderer.vue';
import SparkAlert from '@/components/share/SparkAlert.vue';
import AgentAvatar from '@/components/share/AgentAvatar.vue';
import DeliveryReceipt from './message/DeliveryReceipt.vue';
import ContextCompactionSegment from '@/components/chat/message/ContextCompactionSegment.vue';
import ActivityFold from './message/ActivityFold.vue';
import { buildReadingFlow } from './message/readingFlow';
import { useAgentRegistry } from '@/composables/useAgentRegistry';
import { CHAT_MARKDOWN_MAX_LIVE_NODES } from './chatMarkdownConfig';
import {
  formatTokenCount,
  getDisplayContent,
  getMessageSegments,
  hasRenderableAssistantActivity,
  shouldRenderMessage,
  type ChatMessageItem,
  type MessageId,
} from './message/render';

const { t } = useI18n();
type ReviewPanel = (typeof import('@/components/dlg-editor/ChangeReview.vue'))['default'];
const reviewPanel = shallowRef<ReviewPanel>();
const reviewRef = ref<InstanceType<ReviewPanel>>();
const reviewProject = computed(() => useProjectStore().currentProject || '');

async function openReview(id: string) {
  const project = reviewProject.value;
  if (!project) return message.warning(t('reviewDesk.unavailable'));
  try {
    reviewPanel.value ??= (await import('@/components/dlg-editor/ChangeReview.vue')).default;
  } catch {
    message.error(t('reviewDesk.unavailable'));
    return;
  }
  await nextTick();
  if (project === reviewProject.value) reviewRef.value?.openProposal(id);
}

const DEFERRED_MARKDOWN_CHAR_THRESHOLD = 6000;

const props = defineProps({
  /** 消息历史列表 */
  history: { type: Array as PropType<ChatMessageItem[]>, default: () => [] },
  /** 是否正在加载 */
  loading: { type: Boolean, default: false },
  /** 最后一个错误 */
  lastError: { type: String, default: '' },
  /** 是否正在发送 */
  sending: { type: Boolean, default: false },
  /** 思考计时秒数 */
  thinkingSeconds: { type: Number, default: 0 },
  /** 是否处于工具调用中 */
  toolCalling: { type: Boolean, default: false },
  /** 当前工具名 */
  toolName: { type: String, default: '' },
  /** 工具进度文案 */
  toolProgressText: { type: String, default: '' },
  /** 当前正在编辑的消息ID */
  editingMessageId: { type: [String, Number, null], default: null },
  /** 正在编辑的内容 (v-model) */
  editingContent: { type: String, default: '' },
  /** 额外的 CSS class */
  extraClass: { type: String, default: '' },
  /** 当前重试次数（null 表示未在重试） */
  retryAttempt: { type: [Number, null], default: null },
  /** 重试来源 */
  retryMode: { type: [String, null], default: null },
  /** 最大重试次数 */
  retryMaxRetries: { type: Number, default: 3 },
  /** 最近一次重试的错误摘要 */
  retryErrorSummary: { type: String, default: '' },
});

const emit = defineEmits([
  'update:editingContent',
  'start-edit',
  'cancel-edit',
  'save-edit',
  'edit-keydown',
  'delete-msg',
  'retry',
  'reach-top',
]);

function onListScroll(event: Event) {
  const target = event.currentTarget as HTMLElement | null;
  if (target && target.scrollTop <= 80) emit('reach-top');
}

const message = useMessage();

// 双向绑定编辑内容
const editingContentLocal = computed({
  get: () => props.editingContent,
  set: (val) => emit('update:editingContent', val),
});

const listRef = ref<HTMLElement | null>(null);

/**
 * 将单条消息的正文与 segments 在一个计算周期内只派生一次。
 * 长历史尾部消息可能包含大量思考和工具段，模板重复调用会把同一正文反复扫描多次。
 */
const renderItems = computed(() =>
  (props.history || []).map((message, index) => {
    const segments = message?.role === 'assistant' ? getMessageSegments(message) : [];
    return {
      message,
      key: getMessageKey(message, index),
      displayContent: getDisplayContent(message),
      segments,
      flow: buildReadingFlow(segments, props.sending && index === props.history.length - 1),
      renderable: shouldRenderMessage(message, segments),
    };
  }),
);

const showPendingThinking = computed(() => {
  if (!props.sending) return false;
  const lastItem = renderItems.value[renderItems.value.length - 1];
  if (!lastItem || lastItem.message.role !== 'assistant') return true;
  return !hasRenderableAssistantActivity(lastItem.message, lastItem.segments);
});

const thinkingDisplayText = computed(() => {
  if (props.toolCalling) {
    return props.toolProgressText || t('components.chatMessageList.executingTool');
  }
  return t('components.chatMessageList.thinkingSeconds', { seconds: props.thinkingSeconds });
});

const thinkingNoticeText = computed(() => t('components.chatMessageList.thinkingNotice'));
const thinkingNoticeVisible = ref(false);

function formatObject(v) {
  try {
    return JSON.stringify(v, null, 2);
  } catch {
    return String(v);
  }
}

function getMessageContextWindowStats(message: ChatMessageItem) {
  const raw =
    message?.metadata?.context_window_stats ||
    message?.metadata?.contextWindowStats ||
    message?.context_window_stats ||
    message?.contextWindowStats;
  if (!raw || typeof raw !== 'object') return null;
  const input = Number(raw.input_tokens ?? raw.inputTokens ?? 0) || 0;
  const output = Number(raw.output_tokens ?? raw.outputTokens ?? 0) || 0;
  const cached = Number(raw.cached_prompt_tokens ?? raw.cachedPromptTokens ?? 0) || 0;
  const maxContext = Number(raw.max_context_tokens ?? raw.maxContextTokens ?? 0) || 0;
  const usageRatioRaw = raw.usage_ratio ?? raw.usageRatio;
  const usageRatioValue = usageRatioRaw == null ? Number.NaN : Number(usageRatioRaw);
  const fallbackUsageRatio = maxContext > 0 && input > 0 ? input / maxContext : Number.NaN;
  const cacheHitRateRaw = raw.cache_hit_rate ?? raw.cacheHitRate;
  const cacheHitRateValue = cacheHitRateRaw == null ? Number.NaN : Number(cacheHitRateRaw);
  const model = String(raw.model || '').trim();
  if (input <= 0 && output <= 0 && cached <= 0) return null;
  return {
    input,
    output,
    cached,
    maxContext,
    usageRatio: Number.isFinite(usageRatioValue)
      ? Math.max(0, usageRatioValue)
      : Number.isFinite(fallbackUsageRatio)
        ? Math.max(0, fallbackUsageRatio)
        : null,
    cacheHitRate: Number.isFinite(cacheHitRateValue) ? Math.max(0, Math.min(1, cacheHitRateValue)) : null,
    model,
  };
}

function formatPercent(value: number | null | undefined) {
  if (value == null || !Number.isFinite(value)) return '-';
  const percent = Math.max(0, value) * 100;
  return percent >= 10 ? `${Math.round(percent)}%` : `${Math.round(percent * 10) / 10}%`;
}

function getMessageWindowTokenLabel(message: ChatMessageItem) {
  const stats = getMessageContextWindowStats(message);
  if (!stats) return '';
  const baseLabel = t('components.chatMessageList.windowTokenLabel', {
    input: formatTokenCount(stats.input),
    output: formatTokenCount(stats.output),
  });
  const usageLabel =
    stats.usageRatio == null
      ? ''
      : ` · ${t('components.chatMessageList.windowUsageLabel', {
          ratio: formatPercent(stats.usageRatio),
        })}`;
  if (stats.cached <= 0) return `${baseLabel}${usageLabel}`;
  return `${baseLabel}${usageLabel} · ${t('components.chatMessageList.cachedTokenLabel', {
    cached: formatTokenCount(stats.cached),
  })}`;
}

function getMessageWindowTokenHint(message: ChatMessageItem) {
  const stats = getMessageContextWindowStats(message);
  if (!stats) return '';
  const modelSuffix = stats.model ? ` · ${stats.model}` : '';
  const cacheSuffix =
    stats.cached > 0
      ? ` · ${t('components.chatMessageList.cachedTokenHint', {
          cached: formatTokenCount(stats.cached),
          rate: stats.cacheHitRate == null ? '-' : `${Math.round(stats.cacheHitRate * 100)}%`,
        })}`
      : '';
  const usageSuffix =
    stats.usageRatio == null
      ? ''
      : ` · ${t('components.chatMessageList.windowUsageHint', {
          ratio: formatPercent(stats.usageRatio),
          max: stats.maxContext > 0 ? formatTokenCount(stats.maxContext) : '-',
        })}`;
  return `${t('components.chatMessageList.windowTokenHint')}${usageSuffix}${cacheSuffix}${modelSuffix}`;
}

function getContextSummaryKey(message: ChatMessageItem, messageIdx: number, segIdx: number) {
  return `summary-${getMessageKey(message, messageIdx)}-${segIdx}`;
}

function toggleContextSummary(key: string) {
  contextSummaryExpanded.value = {
    ...contextSummaryExpanded.value,
    [key]: !contextSummaryExpanded.value[key],
  };
}

function getMessageKey(message, idx) {
  if (message?.id != null) return `db:${message.id}`;
  if (message?.clientId) return `local:${message.clientId}`;
  const role = String(message?.role || 'msg');
  const timestamp = String(message?.timestamp || '0');
  return `${role}:${timestamp}:${idx}`;
}

function shouldDeferMarkdown(content: unknown, streaming = false): boolean {
  return !streaming && typeof content === 'string' && content.length > DEFERRED_MARKDOWN_CHAR_THRESHOLD;
}

function getMutableMessageId(message) {
  if (!message || typeof message !== 'object') return null;
  const id = message.id;
  if (id !== null && id !== undefined && String(id).trim() !== '') return id;
  const clientId = message.clientId;
  if (clientId !== null && clientId !== undefined && String(clientId).trim() !== '') return clientId;
  return null;
}

function canMutateMessage(message) {
  if (props.sending) return false;
  if (!message || typeof message !== 'object') return false;
  const id = message.id;
  const clientId = message.clientId;
  const hasPersistedId = id !== null && id !== undefined && String(id).trim() !== '';
  const hasLocalClientId = clientId !== null && clientId !== undefined && String(clientId).trim() !== '';
  return hasPersistedId || hasLocalClientId;
}

const { getAgentName } = useAgentRegistry();

function openThinkingNotice() {
  thinkingNoticeVisible.value = true;
}

function closeThinkingNotice() {
  thinkingNoticeVisible.value = false;
}

function toggleThinkingNotice() {
  thinkingNoticeVisible.value = !thinkingNoticeVisible.value;
}

const contextSummaryExpanded = ref({});

function messageOptions(m: ChatMessageItem, index: number) {
  const mutable = canMutateMessage(m);
  return [
    {
      key: 'retry',
      label: t('components.chatMessageList.retry'),
      icon: () => h(RotateCcw, { size: 15 }),
      disabled: !canRetry(index),
    },
    {
      key: 'delete',
      label: t(mutable ? 'common.delete' : 'components.chatMessageList.syncWaitDelete'),
      icon: () => h(Trash2, { size: 15 }),
      disabled: !mutable,
    },
  ];
}
function onMessageAction(action: unknown, m: ChatMessageItem, index: number) {
  if (action === 'retry' && canRetry(index)) retryMessage(index);
  if (!canMutateMessage(m)) return;
  if (action === 'delete') emit('delete-msg', getMutableMessageId(m));
}

function cancelEdit() {
  emit('cancel-edit');
}

function saveEdit(id) {
  emit('save-edit', id);
}

function onEditKeydown(e, id) {
  emit('edit-keydown', e, id);
}

/** 复制消息内容到剪贴板 */
async function copyMessageContent(m) {
  const text = getDisplayContent(m);
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
    message.success(t('components.chatMessageList.copySuccess'));
  } catch {
    // 降级方案：使用 execCommand
    const textarea = document.createElement('textarea');
    textarea.value = text;
    textarea.style.position = 'fixed';
    textarea.style.opacity = '0';
    document.body.appendChild(textarea);
    textarea.select();
    document.execCommand('copy');
    document.body.removeChild(textarea);
    message.success(t('components.chatMessageList.copySuccess'));
  }
}

/** 检查是否可以重试（用户消息直接基于自身重试，助手消息查找对应的上一条用户消息） */
function canRetry(idx) {
  const history = props.history || [];
  const current = history[idx];
  if (current?.role === 'user') {
    return canMutateMessage(current) && Boolean(getDisplayContent(current)?.trim());
  }
  if (idx <= 0) return false;
  const prevMsg = history[idx - 1];
  return prevMsg?.role === 'user' && canMutateMessage(prevMsg);
}

/** 重试：用对应的用户消息原内容重新发送 */
function retryMessage(idx) {
  const history = props.history || [];
  const current = history[idx];
  const userMsg = current?.role === 'user' ? current : idx > 0 ? history[idx - 1] : null;
  if (userMsg?.role !== 'user') return;
  const userId = getMutableMessageId(userMsg);
  if (userId == null) return;
  const content = getDisplayContent(userMsg);
  if (!content?.trim()) return;
  // 通过 editMessage 触发重新生成（保持原内容）
  emit('retry', userId, content);
}

/** 暴露 listRef 供父组件调用 scrollTop */
defineExpose({ listRef });
</script>

<style scoped>
.chat-list {
  flex: 1;
  min-height: 0;
  min-width: 0;
  overflow-y: auto;
  overflow-x: hidden;
  padding: 14px clamp(10px, 2.6%, 40px);
  scrollbar-gutter: stable;
  contain: layout paint style;
  container: correspondence / inline-size;
}
.chat-list-content {
  min-height: 100%;
  min-width: 0;
}
.chat-list:not(:has(.chat-welcome)) .chat-list-content {
  max-width: var(--letter-width, 960px);
  margin-inline: auto;
}
.manuscript-line {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  align-items: start;
  column-gap: 14px;
  row-gap: 0;
  width: 100%;
  min-height: 32px;
  color: var(--ink);
}
.manuscript-line:has(> .byline) {
  grid-template-columns: fit-content(42%) minmax(0, 1fr);
}
.byline {
  grid-column: 1;
  grid-row: 1;
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 7px;
  min-height: 32px;
  max-width: 100%;
  font-size: 15px;
  color: var(--ink);
  font-weight: 600;
  overflow-wrap: anywhere;
}
.byline::after {
  content: '';
  position: absolute;
  inset: 50% -6px 1px 21px;
  background: linear-gradient(110deg, var(--wash), transparent);
  z-index: -1;
  opacity: 0.75;
  clip-path: polygon(2% 25%, 96% 4%, 100% 80%, 0 100%);
}
.manuscript-text {
  width: 100%;
  overflow-wrap: anywhere;
  user-select: text;
}
.manuscript-text :deep(.markdown-content) {
  font-size: clamp(15px, 1.8cqw, 17px);
  line-height: 1.86;
  --ms-leading-body: 1.86;
  --ms-text-body: clamp(15px, 1.8cqw, 17px);
  --ms-flow-paragraph-y: 0.55em;
}
.manuscript-text :deep(blockquote) {
  position: relative;
  color: var(--ink);
  border: 0;
  padding: 0.48em 1.2em;
  background: linear-gradient(100deg, var(--soft), transparent 85%);
}
.manuscript-text :deep(blockquote)::before {
  content: '';
  position: absolute;
  inset: 0 auto 0 0;
  width: 4px;
  clip-path: polygon(0 0, 70% 4%, 100% 53%, 35% 100%, 0 98%, 20% 30%);
  background: var(--spark-primary);
  opacity: 0.68;
}
.manuscript-text :deep(:is(h1, h2, h3)) {
  color: var(--ink);
  letter-spacing: 0.02em;
}
.manuscript-text.is-writing::after {
  content: '';
  position: absolute;
  top: 6px;
  bottom: 5px;
  left: -9px;
  width: 2px;
  background: linear-gradient(transparent, var(--spark-primary), transparent);
  animation: inking 1.65s ease-in-out infinite alternate;
}
@keyframes inking {
  from {
    opacity: 0.22;
    transform: scaleY(0.67);
  }
  to {
    opacity: 0.8;
  }
}
@container correspondence (max-width:430px) {
  .manuscript-line {
    column-gap: 8px;
  }
  .byline {
    font-size: 14px;
  }
}
@media (prefers-reduced-motion: reduce) {
  .manuscript-text.is-writing::after {
    animation: none;
  }
}
.chat-hint {
  color: var(--spark-text-muted);
  font-size: var(--spark-fs-xs);
  padding: 8px 2px;
}

.chat-empty-state {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow-y: auto;
}

.chat-error-msg {
  display: block;
  padding-left: 8px;
}

.chat-error-alert {
  width: min(100%, 720px);
}

.chat-error-detail {
  white-space: pre-wrap;
  word-break: break-word;
}

.chat-error-hint {
  margin-top: 4px;
  font-size: var(--spark-fs-xs);
  opacity: 0.7;
}

.chat-msg {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
  position: relative;
  content-visibility: auto;
  contain-intrinsic-size: auto 160px;
}

.chat-msg.assistant {
  display: block;
}
.chat-msg:is(.thinking-msg, .retry-msg) {
  padding-inline-start: 32px;
}
.chat-role {
  position: absolute;
  top: -12px;
  left: 0;
  width: 24px;
  height: 24px;
  z-index: 10;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--soft);
  border-radius: 50%;
  color: var(--spark-primary);
}

/* 等待态仍受 chat-msg 的绘制包含约束，必须在盒内为悬浮图标预留空间。 */
.thinking-msg,
.retry-msg {
  padding-top: 12px;
}

.thinking-msg .chat-role,
.retry-msg .chat-role {
  top: 0;
}

.ai-icon {
  width: 14px;
  height: 14px;
}

.chat-bubble-container {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
}

/* 用户侧样式 (气泡靠右，操作统一置于气泡底部) */
.chat-msg.user {
  flex-direction: row-reverse;
}

.chat-msg.user .chat-bubble-container {
  flex-direction: column;
  align-items: flex-end;
  gap: 3px;
}

.chat-bubble {
  position: relative;
  max-width: 100%;
  user-select: text;
}
.chat-msg.user .chat-bubble {
  min-width: 0;
  max-width: 90%;
  padding: 10px 23px 10px 17px;
  overflow-wrap: anywhere;
  border-radius: 16px 5px 16px 16px;
  background:
    radial-gradient(
      circle at 100% 0%,
      color-mix(in oklab, var(--spark-primary) 12%, transparent) 0%,
      transparent 54%
    ),
    linear-gradient(125deg, var(--soft), color-mix(in oklab, var(--wash) 72%, var(--paper)));
  color: var(--ink);
}
.chat-msg.user .chat-bubble::after {
  content: '';
  position: absolute;
  top: 2px;
  right: 2px;
  width: 20px;
  height: 20px;
  pointer-events: none;
  background: var(--spark-primary);
  opacity: 0.48;
  transition: opacity 0.28s var(--ease-paper);
  -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M5 2.7C11.6 2.5 16.3 2.7 18.6 4.1C20.4 5.2 21.2 7.5 21.3 13.4C21.3 15.8 21.1 17.5 20.6 18.8' fill='none' stroke='%23000' stroke-width='1.15' stroke-linecap='round'/%3E%3Cpath d='M14.2 5.4Q14.55 8.45 17.4 8.8Q14.55 9.15 14.2 12.2Q13.85 9.15 11 8.8Q13.85 8.45 14.2 5.4Z' fill='%23000'/%3E%3Ccircle cx='18.1' cy='5.3' r='0.95' fill='%23000'/%3E%3Ccircle cx='8.9' cy='6.1' r='0.72' fill='%23000'/%3E%3C/svg%3E")
    center / contain no-repeat;
  mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath d='M5 2.7C11.6 2.5 16.3 2.7 18.6 4.1C20.4 5.2 21.2 7.5 21.3 13.4C21.3 15.8 21.1 17.5 20.6 18.8' fill='none' stroke='%23000' stroke-width='1.15' stroke-linecap='round'/%3E%3Cpath d='M14.2 5.4Q14.55 8.45 17.4 8.8Q14.55 9.15 14.2 12.2Q13.85 9.15 11 8.8Q13.85 8.45 14.2 5.4Z' fill='%23000'/%3E%3Ccircle cx='18.1' cy='5.3' r='0.95' fill='%23000'/%3E%3Ccircle cx='8.9' cy='6.1' r='0.72' fill='%23000'/%3E%3C/svg%3E")
    center / contain no-repeat;
}
.chat-msg.user:hover .chat-bubble::after {
  opacity: 0.72;
}
.message-footer {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px 10px;
  max-width: 100%;
  margin-top: 2px;
}
.chat-msg.user .message-footer {
  justify-content: flex-end;
}
.message-actions {
  display: flex;
  align-items: center;
  gap: 2px;
  flex: none;
  color: var(--spark-text-muted);
}
.message-actions button {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  border-radius: 7px;
  transition:
    background 0.22s,
    color 0.22s;
}
.message-actions button:disabled {
  opacity: 0.4;
  cursor: default;
}
.message-actions button:not(:disabled):is(:hover, :focus-visible, [aria-expanded='true']) {
  color: var(--spark-primary);
  background: var(--soft);
}
@media (hover: hover) {
  .message-actions {
    transition: opacity 0.24s;
  }
  .chat-msg:not(:hover, :focus-within, :last-child) .message-actions {
    opacity: 0.5;
  }
}
.context-window-pill {
  font-size: 12px;
  color: var(--spark-text-muted);
  overflow-wrap: anywhere;
}
@container correspondence (max-width:450px) {
  .chat-msg.user .chat-bubble-container {
    gap: 3px;
  }
  .chat-msg.user .chat-bubble {
    padding: 9px 19px 9px 12px;
  }
  .manuscript-line:has(.notice) :deep(.fold-trigger) {
    grid-column: 1 / -1;
    grid-row: 2;
  }
  .manuscript-line:has(.notice) :deep(.fold-window) {
    grid-row: 3;
  }
}
.edit-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 8px;
}

.chat-json {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  color: var(--spark-text);
  font-size: var(--spark-fs-xs);
}

.tool-live-text {
  font-size: var(--spark-fs-xs);
  color: var(--spark-text-muted);
  opacity: 0.95;
}

/* 思考动画样式 */
.thinking-msg {
  animation: fadeIn 0.3s ease-out;
}

.thinking-bubble.notice-enabled {
  cursor: help;
}

.thinking-indicator {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 0;
}

.tool-calling-indicator {
  gap: 10px;
}

.thinking-spinner {
  width: 18px;
  height: 18px;
  color: var(--spark-primary);
  animation: spin 1s linear infinite;
  will-change: transform;
}

.retry-indicator {
  display: flex;
  align-items: center;
  gap: 10px;
}

.retry-spinner {
  width: 18px;
  height: 18px;
  color: var(--spark-primary);
  animation: spin 1s linear infinite;
  will-change: transform;
}

.retry-text {
  font-size: var(--spark-fs-sm);
  color: var(--spark-primary);
  font-weight: 500;
}

.retry-error-summary {
  margin-top: 6px;
  font-size: var(--spark-fs-xs);
  color: var(--spark-text-muted);
  opacity: 0.8;
  word-break: break-word;
}

.tool-calling-spinner {
  width: 18px;
  height: 18px;
  color: var(--spark-primary);
  animation: spin 1.8s linear infinite;
  will-change: transform;
}

.tool-calling-spinner .tool-ring {
  stroke: currentColor;
  stroke-width: 1.5;
  opacity: 0.3;
}

.tool-calling-spinner .tool-core {
  fill: currentColor;
  opacity: 0.95;
  animation: toolCorePulse 1.25s ease-in-out infinite;
}

.tool-calling-spinner .tool-satellite {
  fill: currentColor;
  opacity: 0.8;
}

.thinking-text {
  font-size: var(--spark-fs-sm);
  color: var(--spark-text-muted);
  font-weight: 500;
}

.thinking-info-trigger {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 15px;
  height: 15px;
  border-radius: 999px;
  border: 1px solid currentColor;
  font-size: var(--spark-fs-3xs);
  font-weight: 700;
  line-height: 1;
  opacity: 0.78;
  cursor: help;
  user-select: none;
  flex: 0 0 auto;
}

.thinking-info-trigger:hover {
  opacity: 1;
}

.thinking-info-popover {
  max-width: 240px;
  font-size: var(--spark-fs-xs);
  line-height: 1.5;
  white-space: normal;
}

.tool-calling-bubble .thinking-text {
  color: var(--spark-primary);
}

@keyframes toolCorePulse {
  0%,
  100% {
    opacity: 0.7;
    transform: scale(0.9);
    transform-origin: center;
  }
  50% {
    opacity: 1;
    transform: scale(1.08);
    transform-origin: center;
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

@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(8px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* 移动端聊天列表布局 */
.mobile-chat-list {
  flex: 1;
  min-height: 200px;
  max-height: 100%;
  overflow-y: auto;
  overscroll-behavior: contain;
  -webkit-overflow-scrolling: touch;
  padding: 12px;
  background: var(--spark-bg);
  border-radius: var(--spark-radius-sm);
}

@media (max-width: 640px) {
  .chat-list {
    padding-left: 18px;
    padding-right: 8px;
  }
}

.chat-list:has(.chat-welcome) {
  padding: 0;
  border: none;
  border-radius: 0;
  overflow: hidden;
  scrollbar-gutter: auto;
}
.chat-list:has(.chat-welcome) .chat-list-content,
.chat-list:has(.chat-welcome) .chat-empty-state {
  height: 100%;
  min-height: 0;
  overflow: hidden;
}
</style>
