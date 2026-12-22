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
      <p v-if="inbox?.items.some(item => item.status === 'committed')" role="status">
        <n-button size="small" :disabled="busy || checkingIndex" @click="checkIndex">{{ t('reviewDesk.checkIndex') }}</n-button>
        {{ indexStatus ? t(`components.semanticSearchCard.${indexStatus}`) : t('reviewDesk.unchecked') }}
      </p>
      <p v-if="error" role="alert">{{ error }}</p>
      <p v-else-if="inbox?.total === 0">{{ t('reviewDesk.empty') }}</p>
      <div v-if="summary.length" role="status">
        <p v-for="row in summary" :key="row.request_id">{{ row.request_id }} · {{ t(`reviewDesk.${row.status}`) }}</p>
      </div>
      <n-space v-if="groups.length">
        <n-button v-for="name in groups" :key="name" size="small" :disabled="busy" @click="selectNamed(name)">
          {{ t('reviewDesk.selectNamed', { name }) }}
        </n-button>
      </n-space>
      <article v-for="item in inbox?.items" :key="item.digest + item.request_id">
        <strong>{{ item.proposal.path }}</strong>
        <p>
          {{ item.source === 'reverse' ? t('reviewDesk.undoSource') : item.source.toUpperCase() }}
          · {{ item.request_id }} · {{ t(`reviewDesk.${item.status}`) }}
        </p>
        <p v-if="item.proposal.group">{{ t('reviewDesk.group') }} · {{ item.proposal.group }}</p>
        <p v-if="item.proposal.requires?.length">
          {{ t('reviewDesk.prerequisite') }} · {{ item.proposal.requires.join(' · ') }}
        </p>
        <div v-if="item.impact">
          <strong>{{ t(item.impact.kind === 'arc' ? 'reviewDesk.dialogueLines' : 'reviewDesk.proseLines',
            { count: item.impact.lines }) }}</strong>
          <template v-if="item.impact.kind === 'arc'">
            <div v-for="entry in item.impact.dialogues" :key="entry.line">
              {{ t('reviewDesk.sceneLine', { scene: entry.scene, line: entry.line }) }}
              <span v-if="entry.choices.length"> · {{ entry.choices.join(' → ') }}</span>
            </div>
            <small>{{ t('reviewDesk.preserved', item.impact) }}</small>
          </template>
          <p v-if="item.status === 'committed'">{{ t('reviewDesk.recheck') }}</p>
        </div>
        <n-button v-if="item.impact?.kind === 'arc' && item.impact.dialogues.length" size="small"
          :disabled="busy" @click="compare(item, true)">{{ t('reviewDesk.retest') }}</n-button>
        <n-button size="small" :disabled="busy" @click="compare(item)">
          {{ t(!comparison?.replay && comparison?.id === item.request_id ? 'reviewDesk.again' : 'reviewDesk.compare') }}
        </n-button>
        <template v-if="comparison?.id === item.request_id">
          <ChangeReplay v-if="comparison.replay && item.impact" :comparison="comparison.data" :impact="comparison.data.impact ?? item.impact" />
          <ChangeComparison v-else :comparison="comparison.data" :path="item.proposal.path" />
        </template>
        <n-button v-if="item.has_backup" size="small" :disabled="busy" @click="showOriginal(item)">
          {{ t('reviewDesk.original') }}
        </n-button>
        <textarea v-if="original?.id === item.request_id" readonly rows="8" :value="original.content"
          :aria-label="t('reviewDesk.original')" />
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
          <n-button type="primary" :disabled="busy || !selection[item.request_id]?.length || needsBatch(item)"
            @click="review(item, 'apply')">{{ t('reviewDesk.apply') }}</n-button>
          <n-button :disabled="busy" @click="review(item, 'reject')">{{ t('reviewDesk.reject') }}</n-button>
        </n-space>
        <n-button v-if="item.status === 'committed'" :disabled="busy"
          @click="review(item, 'reverse')">{{ t('reviewDesk.reverse') }}</n-button>
      </article>
      <p v-if="missing.length" role="alert">{{ t('reviewDesk.prerequisite') }} · {{ missing.join(' · ') }}</p>
      <template v-if="chosen.length > 1">
        <p>{{ t('reviewDesk.batchTip') }}</p>
        <n-button type="primary" :disabled="busy || !!missing.length" @click="applyChosen">
          {{ t('reviewDesk.batch', { n: chosen.length }) }}
        </n-button>
      </template>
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
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { NButton, NCard, NModal, NPagination, NSpace } from 'naive-ui';
import { fetchSemanticSearchSingleStatus, semanticIndexStatus } from '@/services/semanticSearchService';
import { useSceneStore } from '@/components/stores/sceneStore';
import ChangeReplay from './ChangeReplay.vue';
import ChangeComparison from './ChangeComparison.vue';
import { compareChange, type Comparison, applyBatch, getOriginal, type BatchRow, decide, getInbox, setAccess, type ChangeItem, type ReviewAction } from '@/services/changes';

const props = defineProps<{ project: string; dialogOnly?: boolean }>();
const { t } = useI18n();
const visible = ref(false);
const busy = ref(false);
const page = ref(1);
const indexStatus = ref<ReturnType<typeof semanticIndexStatus>>();
const checkingIndex = ref(false);
let indexRequest = 0;

function resetIndex() {
  indexRequest++;
  checkingIndex.value = false;
  indexStatus.value = undefined;
}

async function checkIndex() {
  const project = props.project;
  const id = ++indexRequest;
  checkingIndex.value = true;
  indexStatus.value = undefined;
  try {
    const result = await fetchSemanticSearchSingleStatus(project);
    if (id === indexRequest && result.projectName === project) indexStatus.value = semanticIndexStatus(result);
  } catch {
    if (id === indexRequest) indexStatus.value = 'statusError';
  } finally {
    if (id === indexRequest) checkingIndex.value = false;
  }
}
const error = ref('');
const inbox = ref<Awaited<ReturnType<typeof getInbox>>>();
const selection = ref<Record<string, number[]>>(Object.create(null));
const comparison = ref<{ id: string; data: Comparison; replay: boolean }>();
const original = ref<{ id: string; content: string }>();
const summary = ref<BatchRow[]>([]);
const pending = computed(() => inbox.value?.items.filter(item => item.status === 'pending') ?? []);
const groups = computed(() => [...new Set(pending.value.flatMap(item => item.proposal.group ? [item.proposal.group] : []))]);
const chosen = computed(() => pending.value.filter(item => selection.value[item.request_id]?.length));
const missing = computed(() => [...new Set(chosen.value.flatMap(item => item.proposal.requires ?? []))]
  .filter(key => pending.value.some(item => item.request_id === key &&
    selection.value[key]?.length !== item.proposal.edits.length)));
// 改变勾选范围后收起旧复测，避免把前一次的路线当成当前选择。
watch(() => comparison.value?.replay ? selection.value[comparison.value.id]?.join(',') : undefined,
  (next, before) => {
    if (before !== undefined && next !== before && comparison.value?.replay) comparison.value = undefined;
  });

function needsBatch(item: ChangeItem) {
  return item.proposal.requires?.some(key => pending.value.some(parent => parent.request_id === key));
}
let generation = 0;

watch(() => props.project, () => {
  comparison.value = undefined;
  resetIndex();
  generation++;
  original.value = undefined;
  summary.value = [];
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

async function run(operation?: (project: string) => Promise<unknown>, target = page.value, onConflict?: ChangeItem) {
  if (busy.value) return;
  const id = ++generation;
  const project = props.project;
  busy.value = true;
  comparison.value = undefined;
  resetIndex();
  error.value = '';
  summary.value = [];
  original.value = undefined;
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
    if (id !== generation) return;
    const stale = cause instanceof Error && cause.message === '409';
    error.value = t(stale ? 'reviewDesk.stale' : 'reviewDesk.failed');
    if (stale && onConflict) await loadComparison(onConflict, id);
  } finally {
    if (id === generation) busy.value = false;
  }
}

function selectNamed(name: string) {
  for (const item of pending.value) {
    selection.value[item.request_id] = item.proposal.group === name ? item.proposal.edits.map((_, index) => index) : [];
  }
}

async function compare(item: ChangeItem, replay = false) {
  if (busy.value) return;
  const id = ++generation;
  busy.value = true;
  comparison.value = undefined;
  error.value = '';
  try {
    await loadComparison(item, id, replay);
  } finally {
    if (id === generation) busy.value = false;
  }
}

async function loadComparison(item: ChangeItem, id: number, replay = false) {
  try {
    const selected = replay && item.status === 'pending' ? selection.value[item.request_id] : undefined;
    const data = await compareChange(props.project, item, selected?.length ? selected : undefined);
    if (selected?.length && (!data.impact || data.selected?.length !== selected.length ||
        !selected.every(index => data.selected?.includes(index)))) throw new Error('selection');
    if (id === generation) comparison.value = { id: item.request_id, data, replay };
  } catch {
    if (id === generation) error.value = t('reviewDesk.compareFailed');
  }
}

async function showOriginal(item: ChangeItem) {
  if (busy.value) return;
  if (original.value?.id === item.request_id) {
    original.value = undefined;
    return;
  }
  const id = ++generation;
  busy.value = true;
  try {
    const result = await getOriginal(props.project, item.request_id);
    if (generation === id) original.value = { id: item.request_id, content: result.content };
  } catch {
    if (generation === id) error.value = t('reviewDesk.failed');
  } finally {
    if (generation === id) busy.value = false;
  }
}

function applyChosen() {
  const items = chosen.value;
  void run(async project => {
    const id = generation;
    const result = await applyBatch(project, items, selection.value);
    if (id !== generation) return;
    summary.value = result.items;
    if (result.items.some(row => row.status === 'committed')) void checkIndex();
    const store = useSceneStore();
    for (const row of result.items) {
      if (id !== generation) return;
      const item = items.find(i => i.request_id === row.request_id);
      if (item && row.status === 'committed') await store.refreshReviewedStory(item.proposal.base);
    }
  }, 1);
}

function selectGroup(item: ChangeItem, event: Event) {
  selection.value[item.request_id] = (event.target as HTMLInputElement).checked
    ? item.proposal.edits.map((_, index) => index) : [];
}

function review(item: ChangeItem, action: ReviewAction) {
  void run(async project => {
    const id = generation;
    const store = useSceneStore();
    const selected = action === 'apply' ? selection.value[item.request_id] : [];
    const result = await decide(project, item, action, selected);
    if (id === generation && result.status === 'committed') {
      void checkIndex();
      await store.refreshReviewedStory(item.proposal.base);
    }
  }, 1, item);
}
</script>

<style scoped>
.sheet { width: min(94vw, 720px); max-height: 92dvh; overflow: auto; overflow-wrap: anywhere; }
textarea { display: block; width: 100%; box-sizing: border-box; }
article { margin-top: 20px; border-top: 1px solid var(--spark-border); padding-top: 16px; }
label { display: flex; align-items: start; gap: 10px; margin-bottom: 12px; }
del, ins { display: block; white-space: pre-wrap; padding: 5px 10px; }
del { background: #e957571c; }
ins { background: #20ad6e20; text-decoration: none; }
</style>
