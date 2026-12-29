<template>
  <details @toggle="opened = ($event.currentTarget as HTMLDetailsElement).open">
    <summary>{{ t('voiceMap.title') }}</summary>
    <template v-if="opened">
      <small>{{ t('voiceMap.scope') }}</small>
      <label v-if="draft.routes.length > 1">{{ t('voiceMap.route') }}
        <select v-model="index">
          <option v-for="(route, i) in draft.routes" :key="route.id" :value="i">{{ route.choices.join(' → ') }}</option>
        </select>
      </label>
      <button type="button" :disabled="loading || !request" @click="inspect">
        {{ t(loading ? 'excerpt.loading' : 'voiceMap.inspect') }}
      </button>
      <p v-if="failed" role="alert">{{ t('voiceMap.error') }}</p>
      <template v-if="report && request">
        <p role="status">{{ t('voiceMap.result', { count: candidates, total: report.slots.length }) }}
          · {{ report.revision.slice(0,10) }}</p>
        <ol>
          <li v-for="slot in report.slots" :key="slot.step">
            <strong>{{ t('voiceMap.' + slot.status) }}</strong>
            {{ request.rows[slot.step].source }}
          </li>
        </ol>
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
const report = shallowRef<VoiceMap>();
const request = computed(() => {
  const route = props.draft.routes[index.value];
  return opened.value && route ? voiceRequest(props.draft.arc, route, props.item, props.language, props.clips) : null;
});
const candidates = computed(() => report.value?.slots.filter(row => row.status === 'candidate').length ?? 0);
let active: AbortController | undefined;
function reset() {
  active?.abort();
  report.value = undefined;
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
    const result = await bindVoices(request.value, controller.signal);
    if (!controller.signal.aborted) report.value = result;
  } catch {
    if (!controller.signal.aborted) failed.value = true;
  } finally {
    if (!controller.signal.aborted) loading.value = false;
  }
}
function save() {
  const map = report.value;
  if (!map) return;
  const name = 'SparkArc.' + map.language + '.' + (index.value + 1) + '.voice-map.json';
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
