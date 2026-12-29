<template>
  <details @toggle="opened = ($event.currentTarget as HTMLDetailsElement).open">
    <summary>{{ t('voiceMap.title') }}</summary>
    <template v-if="opened">
      <small>{{ t('voiceMap.scope') }}</small>
      <label v-if="draft.routes.length > 1">{{ t('voiceMap.route') }}
        <select v-model="index">
          <option :value="-1">{{ t('voiceMap.all') }}</option>
          <option v-for="(route, i) in draft.routes" :key="route.id" :value="i">{{ route.choices.join(' → ') }}</option>
        </select>
      </label>
      <button type="button" :disabled="loading || !request" @click="inspect">
        {{ t(loading ? 'excerpt.loading' : 'voiceMap.inspect') }}
      </button>
      <p v-if="failed" role="alert">{{ t('voiceMap.error') }}</p>
      <template v-if="reports && request">
        <section v-for="(report,i) in reports" :key="i">
          <strong v-if="reports.length > 1">{{ request[i].path.choices.join(' → ') }}</strong>
        <p role="status">{{ t('voiceMap.result', { count: report.slots.filter(row => row.status === 'candidate').length, total: report.slots.length }) }}
          · {{ report.revision.slice(0,10) }}</p>
        <ol>
          <li v-for="slot in report.slots" :key="slot.step">
            <strong>{{ t('voiceMap.' + slot.status) }}</strong>
            {{ request[i].rows[slot.step].source }}
          </li>
        </ol>
        </section>
        <button type="button" @click="save">{{ t('voiceMap.save') }}</button>
        <small>{{ t('voiceMap.use') }}</small>
      </template>
    </template>
  </details>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { downloadBlob } from '@/utils/downloadBlob';
import { bindVoices, voiceRequest, type VoiceMap, type VoiceSource } from '@/services/gameVoice';
import type { SavedExcerpt } from '@/services/excerptDrafts';
import type { LocalClip } from '@/services/recordingSheet';

const props = defineProps<{ draft: VoiceSource; item: SavedExcerpt; language: string; clips: Map<string, LocalClip> }>();
const { t } = useI18n();
const index = ref(0);
const opened = ref(false);
const loading = ref(false);
const failed = ref(false);
const reports = shallowRef<VoiceMap[]>();
const request = computed(() => {
  const routes = props.draft.routes.filter((_, i) => index.value === -1 || i === index.value);
  if (!opened.value || !routes.length) return null;
  return routes.map(route => voiceRequest(props.draft.arc, route, props.item, props.language, props.clips));
});
let active: AbortController | undefined;
function reset() {
  active?.abort();
  reports.value = undefined;
  failed.value = loading.value = false;
}
watch(request, reset, { flush: 'sync' });
onBeforeUnmount(reset);
async function inspect() {
  if (!request.value || loading.value) return;
  reset();
  const controller = active = new AbortController();
  loading.value = true;
  try {
    const result = await Promise.all(request.value.map(row => bindVoices(row, controller.signal)));
    if (!controller.signal.aborted) reports.value = result;
  } catch {
    if (!controller.signal.aborted) failed.value = true;
  } finally {
    if (!controller.signal.aborted) loading.value = false;
  }
}
function save() {
  const entries = reports.value;
  if (!entries?.length) return;
  const map = entries.length === 1 ? entries[0] : entries;
  const suffix = entries.length === 1 ? String(index.value + 1) : 'all';
  const name = 'SparkArc.' + props.language + '.' + suffix + '.voice-map.json';
  downloadBlob(new Blob([JSON.stringify(map, null, 2)], { type: 'application/json' }), name);
}
</script>

<style scoped>
summary { color:var(--spark-revision-mark); cursor:pointer; padding-block:8px; }
small, label { display:block; line-height:1.65; margin-block:6px; }
ol { max-height:24dvh; overflow:auto; line-height:1.7; overflow-wrap:anywhere; }
strong { color:var(--spark-revision-mark); margin-inline-end:6px; }
button, select { min-height:38px; color:var(--spark-revision-mark); max-width:100%; }
</style>
