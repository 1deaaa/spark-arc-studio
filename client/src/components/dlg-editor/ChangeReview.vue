<template>
  <n-button v-if="!dialogOnly" size="small" secondary :disabled="!project" @click="open">{{ t('reviewDesk.title') }}</n-button>
  <n-modal v-model:show="visible" :mask-closable="!busy" :close-on-esc="!busy">
    <n-card class="sheet" role="dialog" aria-modal="true" :title="t('reviewDesk.title') + ' · ' + project">
      <p>{{ t('reviewDesk.scope') }}</p>
      <n-space>
        <n-button :disabled="busy || !inbox" :type="inbox?.enabled ? 'warning' : 'default'"
          @click="run(project => setAccess(project, !inbox?.enabled, 'cli'))">
          CLI · {{ t(inbox?.enabled ? 'reviewDesk.disable' : 'reviewDesk.enable') }}
        </n-button>
        <n-button :disabled="busy || !inbox" :type="inbox?.mcp_enabled ? 'warning' : 'default'"
          @click="run(project => setAccess(project, !inbox?.mcp_enabled, 'mcp'))">
          MCP · {{ t(inbox?.mcp_enabled ? 'reviewDesk.disable' : 'reviewDesk.enable') }}
        </n-button>
        <n-button :loading="busy" @click="run()">{{ t('reviewDesk.refresh') }}</n-button>
      </n-space>
      <p v-if="error" role="alert">{{ error }}</p>
      <p v-else-if="inbox?.total === 0">{{ t('reviewDesk.empty') }}</p>
      <article v-for="item in inbox?.items" :key="item.digest + item.request_id">
        <strong>{{ item.proposal.path }}</strong>
        <p>
          {{ item.source === 'reverse' ? t('reviewDesk.undoSource') : item.source.toUpperCase() }}
          · {{ item.request_id }} · {{ t(`reviewDesk.${item.status}`) }}
        </p>
        <p v-if="item.status === 'committed'">
          {{ t('reviewDesk.written', { count: item.selected?.length ?? 0, total: item.proposal.edits.length }) }}
        </p>
        <label v-if="item.status === 'pending' && item.proposal.edits.length > 1">
          <input type="checkbox" :disabled="busy" :checked="selection[item.request_id]?.length === item.proposal.edits.length"
            :indeterminate="!!selection[item.request_id]?.length && selection[item.request_id].length < item.proposal.edits.length"
            @change="selectGroup(item, $event)">
          {{ t('reviewDesk.selectGroup') }}
        </label>
        <label v-for="(edit, i) in item.proposal.edits" :key="i">
          <input v-if="item.status === 'pending'" v-model="selection[item.request_id]" type="checkbox"
            :value="i" :disabled="busy">
          <span v-else>{{ item.selected?.includes(i) ? '✓' : '–' }}</span>
          <span>
            <small v-if="item.locations?.[i]">{{ t('reviewDesk.location', item.locations[i]) }}</small>
            <del>{{ edit.search }}</del><ins>{{ edit.replacement }}</ins>
          </span>
        </label>
        <n-space v-if="item.status === 'pending'">
          <n-button type="primary" :disabled="busy || !selection[item.request_id]?.length"
            @click="review(item, 'apply')">{{ t('reviewDesk.apply') }}</n-button>
          <n-button :disabled="busy" @click="review(item, 'reject')">{{ t('reviewDesk.reject') }}</n-button>
        </n-space>
        <n-button v-if="item.status === 'committed'" :disabled="busy"
          @click="review(item, 'reverse')">{{ t('reviewDesk.reverse') }}</n-button>
      </article>
      <template #footer>
        <n-space justify="space-between">
          <n-pagination v-if="inbox && inbox.total > 10" :page="page" :page-count="Math.ceil(inbox.total / 10)"
            :disabled="busy" simple @update:page="next => run(undefined, next)" />
          <n-button :disabled="busy" @click="visible = false">{{ t('manuscript.close') }}</n-button>
        </n-space>
      </template>
    </n-card>
  </n-modal>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { NButton, NCard, NModal, NPagination, NSpace } from 'naive-ui';
import { useSceneStore } from '@/components/stores/sceneStore';
import { decide, getInbox, setAccess, type ChangeItem, type ReviewAction } from '@/services/changes';

const props = defineProps<{ project: string; dialogOnly?: boolean }>();
const { t } = useI18n();
const visible = ref(false);
const busy = ref(false);
const page = ref(1);
const error = ref('');
const inbox = ref<Awaited<ReturnType<typeof getInbox>>>();
const selection = ref<Record<string, number[]>>(Object.create(null));
let generation = 0;

watch(() => props.project, () => {
  generation++;
  visible.value = busy.value = false;
  inbox.value = undefined;
});

defineExpose({ open });

function open() {
  if (!props.project || busy.value) return;
  visible.value = true;
  inbox.value = undefined;
  void run(undefined, 1);
}

async function run(operation?: (project: string) => Promise<unknown>, target = page.value) {
  if (busy.value) return;
  const id = ++generation;
  const project = props.project;
  busy.value = true;
  error.value = '';
  try {
    if (operation) await operation(project);
    if (id !== generation) return;
    const data = await getInbox(project, target);
    if (id !== generation) return;
    page.value = target;
    const checked: Record<string, number[]> = Object.create(null);
    for (const item of data.items) checked[item.request_id] = [];
    selection.value = checked;
    inbox.value = data;
  } catch (cause) {
    if (id === generation) error.value = t(cause instanceof Error && cause.message === '409'
      ? 'reviewDesk.stale' : 'reviewDesk.failed');
  } finally {
    if (id === generation) busy.value = false;
  }
}

function selectGroup(item: ChangeItem, event: Event) {
  selection.value[item.request_id] = (event.target as HTMLInputElement).checked
    ? item.proposal.edits.map((_, index) => index) : [];
}

function review(item: ChangeItem, action: ReviewAction) {
  void run(async project => {
    const store = useSceneStore();
    const selected = action === 'apply' ? selection.value[item.request_id] : [];
    const result = await decide(project, item, action, selected);
    if (props.project === project && result.status === 'committed') {
      await store.refreshReviewedStory(item.proposal.base);
    }
  }, 1);
}
</script>

<style scoped>
.sheet { width: min(94vw, 720px); max-height: 92dvh; overflow: auto; overflow-wrap: anywhere; }
article { margin-top: 20px; border-top: 1px solid var(--spark-border); padding-top: 16px; }
label { display: flex; align-items: start; gap: 10px; margin-bottom: 12px; }
del, ins { display: block; white-space: pre-wrap; padding: 5px 10px; }
del { background: #e957571c; }
ins { background: #20ad6e20; text-decoration: none; }
</style>
