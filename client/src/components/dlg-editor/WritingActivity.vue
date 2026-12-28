<template>
  <section v-if="offline || state && state.status !== 'idle'" class="writing">
    <header>
      <strong>{{ t('chatActivity.writing') }}</strong>
      <span v-if="state && !offline">{{ t('chatActivity.' + status) }}</span>
      <button type="button" :disabled="loading || opening" @click="load(true)">{{ t('chatActivity.verify') }}</button>
    </header>
    <p v-if="offline" role="alert">{{ t('chatActivity.offline') }}</p>
    <template v-else-if="state">
      <p v-if="state.status === 'running'">{{ [state.currentChapterTitle, state.currentSceneTitle].filter(Boolean).join(' › ') }}</p>
      <details v-if="receipts.length" :key="state.runId">
        <summary>{{ t('components.directorAutoWrite.receipts', { count: receipts.length, chars }) }}</summary>
        <label v-if="checked">
          <input type="checkbox" v-model="onlyAttention" />
          {{ t('chatActivity.onlyAttention', { n: attention.length }) }}
        </label>
        <p v-if="openFailed" role="alert">{{ t('chatActivity.openFailed') }}</p>
        <p v-if="!displayed.length" role="status">{{ t('chatActivity.allVerified') }}</p>
        <ol v-else>
          <li v-for="row in displayed" :key="key(row)">
            <span>{{ row.chapterIndex + 1 }}.{{ row.sceneIndex + 1 }}</span>
            <span>{{ row.target?.path || row.filename }}</span>
            <small>{{ t('writeRecovery.' + row.recovery) }}</small>
            <button v-if="writer && row.target && state.status !== 'running'" type="button"
              :disabled="opening || loading || disabled" @click="open(row.target)">
              {{ t('chatActivity.openCurrent') }}
            </button>
          </li>
        </ol>
      </details>
      <small v-else>{{ t('chatActivity.noReceipts') }}</small>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef } from 'vue';
import { useI18n } from 'vue-i18n';
import { mergeSavedScenes, type AutoWriteSnapshot } from '@/components/stores/directorAutoWriteStore';
import { readAutoWriteState, type ScenePlanItem } from '@/services/autoWriteStatus';

const props = defineProps<{ project: string; writer?: boolean; disabled?: boolean }>();
const emit = defineEmits<{ opened: [] }>();
const { t } = useI18n();
const state = shallowRef<AutoWriteSnapshot & { sceneFiles?: ScenePlanItem[] }>();
const status = computed(() => state.value?.status === 'complete' ? 'completed' : state.value?.status);
const offline = ref(false);
const loading = ref(false);
const controller = new AbortController();
const key = (item: Pick<ScenePlanItem, 'chapterIndex'|'sceneIndex'>) => item.chapterIndex + '/' + item.sceneIndex;
// 同一位置重复落盘只显示末次回执，与服务端核验位置一致。
const receipts = computed(() => {
  const latest = new Map<string, NonNullable<AutoWriteSnapshot['savedScenes']>[number]>();
  for (const row of state.value?.savedScenes ?? []) {
    if (row) latest.set(key(row), row);
  }
  return mergeSavedScenes([], [...latest.values()]);
});
const checked = ref(false);
const onlyAttention = ref(false);
const opening = ref(false);
const openFailed = ref(false);
const rows = computed(() => {
  const plan = new Map(state.value?.sceneFiles?.map(row => [key(row), row]));
  return receipts.value.map(row => {
    const item = plan.get(key(row));
    const recovery = item?.recovery ?? 'unchecked';
    const target = item?.openTarget;
    const matches = target && (recovery === 'verified' ? target.revision === row.revision
      : recovery === 'changed' && target.unitId === row.unitId);
    return { ...row, recovery, target: matches ? target : undefined };
  });
});
const attention = computed(() => rows.value.filter(row => row.recovery !== 'verified'));
const displayed = computed(() => checked.value && onlyAttention.value ? attention.value : rows.value);

async function open(target: NonNullable<ScenePlanItem['openTarget']>) {
  if (opening.value || loading.value || props.disabled || !props.writer) return;
  opening.value = true;
  openFailed.value = false;
  try {
    const { useFileStore } = await import('@/components/stores/fileStore');
    if (controller.signal.aborted) return;
    if (await useFileStore().openVerifiedManuscript(props.project, target, controller.signal)) emit('opened');
    else openFailed.value = true;
  } catch {
    openFailed.value = true;
  } finally {
    opening.value = false;
  }
}
const chars = computed(() => receipts.value.reduce((sum, row) => sum + row.chars, 0).toLocaleString());
let timer: ReturnType<typeof setTimeout>;

async function load(verify = false) {
  const { signal } = controller;
  if (opening.value || loading.value || signal.aborted || document.hidden) return;
  clearTimeout(timer);
  loading.value = true;
  try {
    const response = await readAutoWriteState(props.project, verify, signal);
    if (signal.aborted) return;
    if (state.value?.runId !== response.runId) onlyAttention.value = false;
    checked.value = verify;
    openFailed.value = false;
    state.value = response;
    offline.value = false;
  } catch {
    if (!signal.aborted) offline.value = true;
  } finally {
    loading.value = false;
    if (!signal.aborted && state.value?.status === 'running') timer = setTimeout(refresh, 10000);
  }
}
function refresh() { void load(); }
refresh();
window.addEventListener('online', refresh);
document.addEventListener('visibilitychange', refresh);
onBeforeUnmount(() => {
  controller.abort();
  clearTimeout(timer);
  window.removeEventListener('online', refresh);
  document.removeEventListener('visibilitychange', refresh);
});
</script>

<style scoped>
.writing { padding:.75rem; margin-top:.5rem; background:linear-gradient(112deg,var(--spark-revision-wash),transparent);
  color:var(--spark-revision-ink); overflow-wrap:anywhere; }
header { display:flex; flex-wrap:wrap; gap:.6rem; align-items:center; }
button,summary { color:var(--spark-revision-mark); cursor:pointer; }
button { margin-inline-start:auto; padding:.4rem; }
label { display:flex; align-items:center; gap:.4rem; margin-top:.5rem; }
li button { grid-column:2 / -1; }
ol { max-height:30dvh; overflow:auto; padding:0; }
li { display:grid; gap:.65rem; grid-template-columns:auto 1fr auto; padding:.55rem 0;
  border-top:1px dashed var(--spark-revision-rule); align-items:center; }
small { color:var(--spark-text-muted); }
</style>
