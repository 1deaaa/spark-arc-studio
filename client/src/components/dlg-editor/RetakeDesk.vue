<template>
  <details class="retakes" @toggle="toggle">
    <summary>{{ t(preview ? 'retakes.preview' : 'retakes.title') }}</summary>
    <template v-if="open">
      <p v-if="loading" role="status">{{ t('excerpt.loading') }}</p>
      <p v-if="error" role="alert">{{ t(error) }}</p>
      <button v-if="!plan && !loading" type="button" :disabled="disabled" @click="inspect">{{ t('retakes.refresh') }}</button>
      <template v-if="plan">
        <p role="status">{{ t('retakes.count', { kept: plan.kept, affected: plan.rows.length, inactive: plan.inactive }) }}</p>
        <small>{{ t('retakes.hint') }}</small>
        <template v-if="plan.rows.length">
          <div class="filters">
            <select v-model="language" :aria-label="t('recording.language')">
              <option value="">{{ t('recording.allLanguages') }}</option>
              <option v-for="[key,count] in languages" :key="key" :value="key">{{ key }} · {{ count }}</option>
            </select>
            <select v-model="part" :aria-label="t('recording.part')">
              <option value="">{{ t('retakes.all') }}</option>
              <option v-for="[key,count] in tracks" :key="key" :value="key">{{ trackTitle(key) }} · {{ count }}</option>
            </select>
            <button type="button" :disabled="disabled || !filtered.length" @click="download">
              <Download :size="14" />{{ t('retakes.export',{ n:filtered.length }) }}
            </button>
          </div>
          <small>{{ t('retakes.scope') }}</small>
          <TranslationReview v-if="!preview && filtered.some(row => row.index !== null)" :item="item" :rows="filtered"
            :disabled="disabled" @accept="emit('accept',$event)" />
          <article v-for="row in filtered.slice(0,limit)" :key="row.key + row.language">
            <strong>{{ row.language }} · {{ trackTitle(row.track) }} ·
              {{ row.index === null ? t('retakes.detached') : t('retakes.line',{ n:row.index+1 }) }}
            </strong>
            <p><del v-if="row.source">{{ row.previousSpeaker }} {{ row.previous }}</del>
              <span v-else>{{ row.previousSpeaker }} {{ row.previous }}</span>
              <ins v-if="row.source"> → {{ row.speaker }} {{ row.source }}</ins>
            </p>
            <p v-if="row.translation">{{ t('recording.translation') }} · {{ row.translation }}</p>
            <small v-if="row.recording">{{ t('retakes.voice') }}</small>
            <button v-if="!preview" type="button" :disabled="disabled" @click="emit('visit',row)">
              {{ t(row.index===null ? 'retakes.reconnect' : 'retakes.locate') }}
            </button>
          </article>
          <button v-if="limit < filtered.length" type="button" @click="limit+=20">{{ t('novelSearch.more') }}</button>
        </template>
      </template>
    </template>
  </details>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Download } from '@lucide/vue';
import { previewRecordings, type SavedExcerpt, type ExcerptScript } from '@/services/excerptDrafts';
import TranslationReview from './TranslationReview.vue';
import { type TranslationRequest, recordingTrackTitle, retakeSheet, retakePlan, type Retake } from '@/services/recordingSheet';
import { downloadBlob } from '@/utils/downloadBlob';

const props = defineProps<{
  project: string; item: SavedExcerpt; script: ExcerptScript; preview: boolean; disabled: boolean;
}>();
const emit = defineEmits<{ visit: [row: Retake]; accept: [request: TranslationRequest] }>();
const { t } = useI18n();
const open = ref(false);
const language = ref('');
const part = ref('');
const limit = ref(20);
const plan = shallowRef<ReturnType<typeof retakePlan>>();
const error = ref('');
const loading = ref(false);
let controller: AbortController | undefined;

function trackTitle(track: string) {
  return recordingTrackTitle(track, t);
}
function counts(rows: Retake[], field: 'language'|'track') {
  const totals = new Map<string, number>();
  for (const row of rows) totals.set(row[field], (totals.get(row[field]) ?? 0) + 1);
  return totals;
}
const languages = computed(() => counts(plan.value?.rows ?? [], 'language'));
const localized = computed(() => plan.value?.rows.filter(row => !language.value || row.language === language.value) ?? []);
const tracks = computed(() => counts(localized.value, 'track'));
const filtered = computed(() => localized.value.filter(row => !part.value || row.track === part.value));
watch(language, () => { part.value = ''; });
watch(filtered, () => { limit.value = 20; });

function reset() {
  controller?.abort();
  plan.value = undefined;
  error.value = language.value = part.value = '';
  loading.value = false;
}
function toggle(event: Event) {
  open.value = (event.target as HTMLDetailsElement).open;
  if (open.value) void inspect();
  else reset();
}
async function inspect() {
  reset();
  if (!props.preview) {
    plan.value = retakePlan(props.item);
    return;
  }
  const request = controller = new AbortController();
  loading.value = true;
  try {
    const cues = await previewRecordings(props.project, props.item, props.script, request.signal);
    if (!request.signal.aborted) plan.value = retakePlan({ ...props.script, version:props.item.version, cues });
  } catch (reason) {
    if (!request.signal.aborted) error.value = reason instanceof Error && reason.message === '409'
      ? 'excerpt.reviewConflict' : 'excerpt.failure';
  } finally {
    if (!request.signal.aborted) loading.value = false;
  }
}
// 编辑时只作废旧结果，作者主动刷新才发送新的草稿。
watch([() => props.project, () => props.item, () => props.script, () => props.preview], reset);
watch(() => props.script.branches, reset, { deep:true });
onBeforeUnmount(reset);
function download() {
  if (!filtered.value.length) return;
  const sheet = retakeSheet(props.item, filtered.value, props.preview, language.value, part.value);
  downloadBlob(new Blob([JSON.stringify(sheet, null, 2)], { type:'application/json' }), 'SparkArc.retakes.json');
}
</script>

<style scoped>
.retakes { flex:none; max-height:34dvh; overflow:auto; padding:7px 12px; overflow-wrap:anywhere;
  background:linear-gradient(110deg,var(--spark-revision-wash),transparent); line-height:1.65; }
summary, button { cursor:pointer; color:var(--spark-revision-mark); }
summary { min-height:32px; }
button { display:inline-flex; gap:6px; align-items:center; min-height:36px; }
.filters { display:flex; flex-wrap:wrap; gap:6px 12px; margin-block:8px; }
select { max-width:100%; background:var(--spark-revision-paper); color:inherit; min-height:36px; }
article { border-top:1px solid var(--spark-revision-rule); padding-block:8px; }
small, del { color:var(--spark-text-muted); }
small { display:block; }
ins { color:var(--spark-revision-mark); text-decoration:none; }
p { margin-block:4px; }
</style>
