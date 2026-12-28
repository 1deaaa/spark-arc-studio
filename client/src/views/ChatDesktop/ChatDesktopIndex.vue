<template>
  <div class="chat-desktop-view">
    <ChatIdeaDesk ref="ideaDesk" v-model:draft="draft" @recipient="onAgentChanged" />
    <div class="chat-container">
      <ChatPanel
        ref="desktopListRef"
        :agent-id="chat.currentAgentId"
        :agent-options="agentOptions"
        :allow-agent-switch-while-sending="true"
        :history="chat.history"
        :loading="chat.loading"
        :last-error="chat.lastError"
        :sending="chat.sending"
        :thinking-seconds="thinkingSeconds"
        :tool-calling="chat.toolCalling"
        :tool-name="chat.toolName"
        :tool-progress-text="chat.toolProgressText"
        :editing-message-id="editingMessageId"
        :editing-content="editingContent"
        :draft="draft"
        :context-token-count="chat.contextTokenCount"
        :context-token-usage="chat.contextTokenUsage"
        :context-window-stats="chat.contextWindowStats"
        loading-target="chat-primary"
        input-wrapper-class="is-comfort"
        :hide-header-when-empty="chat.currentAgentId === 'agent_director'"
        :hide-input-when-empty="chat.currentAgentId === 'agent_director'"
        @update:agent-id="onAgentChanged"
        @update:draft="draft = $event"
        @update:editing-content="editingContent = $event"
        @clear="clear"
        @compact-context="compactContext"
        @send="send"
        @stop="stop"
        @draft-keydown="onDraftKeydown"
        @start-edit="startEdit"
        @cancel-edit="cancelEdit"
        @save-edit="saveEdit"
        @edit-keydown="onEditKeydown"
        @delete-msg="deleteMsg"
        class="desktop-chat-panel"
      >
        <template #header-actions>
          <OnboardingHelpButton scene-id="page-chat" />
        </template>
        <template #empty-state>
          <ChatWelcomeScreen
            v-if="chat.currentAgentId === 'agent_director'"
            v-model:draft="draft"
            @open-stage="ideaDesk?.open($event)"
            @send="onWelcomeSend"
          />
        </template>
        <template #input-prefix>
          <IdeaStageButton compact @click="ideaDesk?.open()" />
          <ChatFileImportButton :session-id="primarySessionId" :agent-id="chat.currentAgentId" />
        </template>
        <template #input-model>
          <AiSettingsPanel :visible="true" :compact="true" :agent-name="chat.currentAgentId" placement="top-end" trigger="pill" />
        </template>
      </ChatPanel>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onActivated, nextTick, watch } from 'vue';
import ChatPanel from '@/components/chat/ChatPanel.vue';
import ChatIdeaDesk from '@/components/chat/ChatIdeaDesk.vue';
import IdeaStageButton from '@/components/chat/IdeaStageButton.vue';
import ChatWelcomeScreen from '@/components/chat/ChatWelcomeScreen.vue';
import ChatFileImportButton from '@/components/chat/ChatFileImportButton.vue';
import AiSettingsPanel from '@/components/lorebook/AiSettingsPanel.vue';
import OnboardingHelpButton from '@/onboarding/components/OnboardingHelpButton.vue';

import { useChatStore } from '@/components/stores/chatStore';
import { useProjectStore } from '@/components/stores/projectStore';
import { useViewStore } from '@/components/stores/viewStore';
import { useChatActions } from '@/composables/useChatActions';
import { useAgentRegistry } from '@/composables/useAgentRegistry';

const chat = useChatStore();
const projectStore = useProjectStore();
const viewStore = useViewStore();

const desktopListRef = ref(null);
const ideaDesk = ref<InstanceType<typeof ChatIdeaDesk>>();

const chatActions = useChatActions({
  getSending: () => chat.sending,
  getHistory: () => chat.history,
  send: (msg) => chat.send(msg),
  stop: () => chat.cancel(),
  clear: () => chat.clear(),
  editMessage: (id, content) => chat.editMessage(id, content),
  deleteMessage: (id) => chat.deleteMessage(id),
}, {
  listRef: desktopListRef,
  getEditScopeKey: () => `${chat.currentAgentId || ''}::${chat.contextKey || ''}`,
});

const { draft, editingMessageId, editingContent, thinkingSeconds,
        scrollToBottom, onDraftKeydown, send, stop, startEdit, cancelEdit,
        onEditKeydown, saveEdit, deleteMsg } = chatActions;

async function clear() {
  await chatActions.clear();
}

async function compactContext() {
  if (chat.sending) return;
  await chat.compactContext();
}

const { registry: agentRegistry, load: loadAgentRegistry } = useAgentRegistry();
const agentOptions = computed(() => (agentRegistry.value || [])
  .filter(a => a.visibleInChat !== false)
  .map(a => ({
    label: a.name,
    value: a.key,
    running: chat.runningAgentIds.has(a.key),
  })));
const primarySessionId = computed(() => chat.primarySession?.id ?? null);

async function loadRegistry() {
  await loadAgentRegistry();
}

function onAgentChanged(agentId) {
  if (chat.currentAgentId === agentId) return;
  chat.setAgent(agentId);
  ensureVisibleSessionReady();
}

async function refresh() {
  await chat.refreshHistory(80);
  await nextTick();
  scrollToBottom(true);
}

async function ensureVisibleSessionReady() {
  if ((chat.history || []).length > 0 || chat.loading || chat.sending) {
    await nextTick();
    scrollToBottom(true);
    return;
  }
  await refresh();
}

async function applyInitialChatAgent() {
  const nextAgentId = viewStore.consumePendingChatAgentId();
  const targetAgentId = nextAgentId || 'agent_director';
  if (chat.currentAgentId !== targetAgentId) {
    chat.setAgent(targetAgentId);
  }
}

async function initializeChatView() {
  await applyInitialChatAgent();
  // 检查是否有后台聊天任务在跑（多设备/刷新恢复场景）
  const hasRunning = await chat.checkBackgroundTasks();
  if (!hasRunning) {
    await refresh();
  }
}

// 项目切换时重新加载聊天历史（resetAllSessions 已清空 history，但 onMounted/onActivated 不会再次触发）
watch(
  () => projectStore.currentProject,
  async (newVal, oldVal) => {
    if (newVal && newVal !== oldVal) {
      await refresh();
    }
  }
);

// 流式输出期间，history 变化时自动下滑（受 autoScrollEnabled 控制）
watch(
  () => chat.history,
  async () => {
    await nextTick();
    scrollToBottom();
  }
);

async function onWelcomeSend(text: string) {
  const cleanText = String(text || '').trim();
  if (!cleanText || chat.sending) return;
  draft.value = cleanText;
  await send();
}

onMounted(async () => {
  await loadRegistry();
  await initializeChatView();
});

onActivated(async () => {
  await initializeChatView();
});
</script>

<style scoped>
.chat-desktop-view {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  background-color: var(--n-color);
  padding: 0;
  overflow: hidden;
}

.chat-container {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  background-color: var(--spark-bg);
  /* 移除居中对齐，让其充满容器 */
}

.desktop-chat-panel {
  background: var(--paper);
  --letter-width:clamp(840px,62vw,1120px);
}
.desktop-chat-panel :deep(.chat-panel-header) {
  padding:10px clamp(16px,2.6vw,44px);
  background:linear-gradient(122deg,var(--soft),transparent 55%);
}
</style>
