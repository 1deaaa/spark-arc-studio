<template>
  <section class="activity" :aria-label="t('chatActivity.title')">
    <div class="heading">
      <span>{{ t('chatActivity.scope') }}</span>
      <button v-if="offline" type="button" :disabled="loading" @click="refresh">{{ t('reviewDesk.refresh') }}</button>
    </div>
    <p v-if="offline" role="alert">{{ t('chatActivity.offline') }}</p>
    <p v-else-if="!rows.length">{{ t(loading ? 'ideaShelf.busy' : 'chatActivity.empty') }}</p>
    <p v-if="message" role="status">{{ t(message) }}</p>
    <div v-for="item in rows" :key="item.taskId" class="task">
      <AgentAvatar as="span" :agent-id="item.agentId" :size="27" :active="!offline && item.status === 'running'" />
      <span class="who">
        <strong>{{ getAgentName(item.agentId) }}</strong>
        <small>{{ time(item.startedAt) }} · {{ item.taskId.slice(0, 6) }}</small>
      </span>
      <span>{{ t('chatActivity.' + item.status) }}</span>
      <button type="button" v-if="item.status === 'running'" :disabled="!!stopping || offline"
        :aria-expanded="confirming === item.taskId" @click="confirming = confirming === item.taskId ? '' : item.taskId">
        {{ t('chatActivity.stop') }}
      </button>
      <div class="confirm" v-if="item.status === 'running' && confirming === item.taskId">
        <span>{{ t('chatActivity.warn') }}</span>
        <button type="button" :disabled="!!stopping" @click="confirming = ''">{{ t('chatActivity.keep') }}</button>
        <button type="button" :disabled="!!stopping || offline" @click="stop(item.taskId)">{{ t('chatActivity.confirm') }}</button>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref, shallowRef } from 'vue';
import { useI18n } from 'vue-i18n';
import { getChatActivity, stopChatActivity, type ChatActivity } from '@/services/chatService';
import { useAgentRegistry } from '@/composables/useAgentRegistry';
import AgentAvatar from '@/components/share/AgentAvatar.vue';

const { t, locale } = useI18n();
const { getAgentName } = useAgentRegistry();
const props = defineProps<{ project: string }>();
const rows = shallowRef<ChatActivity[]>([]);
const loading = ref(false);
const offline = ref(false);
const stopping = ref('');
const confirming = ref('');
const message = ref('');
const controller = new AbortController();
const { signal } = controller;

function time(seconds: number) {
  return new Date(seconds * 1000).toLocaleTimeString(locale.value);
}

let generation = 0;
async function refresh() {
  if (document.hidden || signal.aborted || loading.value || stopping.value) return;
  const id = ++generation;
  loading.value = true;
  try {
    const data = await getChatActivity(props.project, signal);
    if (signal.aborted || id !== generation) return;
    offline.value = false;
    rows.value = data;
    if (!data.some(task => task.taskId === confirming.value && task.status === 'running')) confirming.value = '';
  } catch {
    if (!signal.aborted && id === generation) offline.value = true;
  } finally {
    if (id === generation) loading.value = false;
  }
}

async function stop(taskId: string) {
  if (stopping.value || taskId !== confirming.value || offline.value) return;
  // 停止前发出的查询可能较晚抵达，不能把“正在停止”重新显示为“执行中”。
  generation++;
  loading.value = false;
  stopping.value = taskId;
  message.value = '';
  try {
    const result = await stopChatActivity(props.project, taskId);
    if (!result.success) message.value = 'chatActivity.gone';
  } catch {
    message.value = 'chatActivity.unconfirmed';
  } finally {
    stopping.value = confirming.value = '';
    void refresh();
  }
}

void refresh();
const timer = window.setInterval(refresh, 6000);
window.addEventListener('online', refresh);
document.addEventListener('visibilitychange', refresh);
onBeforeUnmount(() => {
  controller.abort();
  window.clearInterval(timer);
  window.removeEventListener('online', refresh);
  document.removeEventListener('visibilitychange', refresh);
});
</script>

<style scoped>
.activity {
  margin: 8px 0 14px;
  padding: 10px 12px;
  font-size: 14px;
  color: var(--spark-revision-ink);
  background: linear-gradient(113deg, var(--spark-revision-wash), transparent);
  overflow-wrap: anywhere;
}
.heading, .confirm, .task { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
.heading, small { font-size: 13px; color: var(--spark-text-muted); }
.heading span, .confirm span { flex: 1 1 150px; }
.task { border-top: 1px solid var(--spark-revision-rule); padding: 9px 0; }
.who { display: grid; flex: 1 1 100px; }
small { font-variant-numeric: tabular-nums; }
.confirm { flex-basis: 100%; }
button { color: var(--spark-revision-mark); padding: 8px 6px; font: inherit; cursor: pointer; }
button:disabled { cursor: default; opacity: .55; }
.confirm button:last-child, [role=alert] { color: var(--spark-danger); }
</style>
