<template>
  <details class="case" @toggle="clearWhenClosed">
    <summary>{{ t(raw ? 'revisit.save' : 'revisit.open') }}</summary>
    <template v-if="raw">
      <p>{{ t('revisit.privacy') }}</p>
      <button @click="save"><Download :size="15" />{{ t('revisit.download') }}</button>
    </template>
    <template v-else>
      <p>{{ t('revisit.check') }}</p>
      <input type="file" hidden ref="picker" accept=".json,application/json" @change="read" />
      <button :disabled="loading" @click="picker?.click()"><FolderOpen :size="15" />{{ t('revisit.select') }}</button>
    </template>
    <p v-if="error" role="alert">{{ t(error) }}</p>
    <template v-if="result">
      <header>
        <strong>{{ t('playtest.' + result.kind) }}</strong>
        <code>{{ result.previous.slice(0, 8) }} → {{ snapshot.snapshot.slice(0, 8) }}</code>
      </header>
      <p>{{ t(result.changes.length ? 'revisit.diff' : 'revisit.equal', { count: result.changes.length }) }}</p>
      <PlaytestTrail :stories="stories" :history="result.history" :changes="result.changes" can-jump @jump="emit('jump', $event)" />
      <p>{{ t('playtest.resume') }}</p>
      <button @click="emit('jump', jumpFromHistory(result.history,result.history.length-1))">
        <LocateFixed :size="15" />{{ t('revisit.end') }}
      </button>
    </template>
  </details>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { Download, FolderOpen, LocateFixed } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import { downloadBlob } from '@/utils/downloadBlob';
import { caseLimit, checkRevisit, exportRevisit } from '@/services/playtestRevisit';
import { jumpFromHistory, type PlaytestJump, type PlaytestSnapshot } from '@/services/playtestCard';
import type { StoryScene } from '@/utils/scriptProgress';
import PlaytestTrail from './PlaytestTrail.vue';

const props = defineProps<{ snapshot: PlaytestSnapshot; stories: StoryScene[]; raw?: string }>();
const emit = defineEmits<{ jump: [point: PlaytestJump] }>();
const { t } = useI18n();
const error = ref('');
const result = shallowRef<ReturnType<typeof checkRevisit>>();
const picker = ref<HTMLInputElement>();
const loading = ref(false);
let generation = 0;
function reset() {
  generation++;
  result.value = undefined;
  error.value = '';
  loading.value = false;
}
function clearWhenClosed(event: Event) {
  if (!(event.currentTarget as HTMLDetailsElement).open) reset();
}
watch(() => [props.raw, props.snapshot.snapshot], reset);
onBeforeUnmount(reset);

function save() {
  error.value = '';
  try {
    const blob = exportRevisit(props.snapshot, props.stories, props.raw || '');
    downloadBlob(blob, 'SparkArc.revisit.json');
  } catch {
    error.value = 'revisit.invalid';
  }
}

async function read() {
  const file = picker.value?.files?.[0];
  if (!file) return;
  picker.value!.value = '';
  reset();
  const id = generation;
  loading.value = true;
  try {
    if (file.size > caseLimit) throw new Error('size');
    const text = await file.text();
    if (id === generation) result.value = checkRevisit(props.snapshot, props.stories, text);
  } catch (e) {
    if (id !== generation) return;
    const code = e instanceof Error ? e.message : '';
    error.value = code === 'route' ? 'revisit.route' : code === 'same' ? 'revisit.same' : 'revisit.invalid';
  } finally {
    if (id === generation) loading.value = false;
  }
}
</script>

<style scoped>
.case { margin-top: 14px; padding-top: 10px; border-top: 1px solid var(--rule); }
summary, button { cursor: pointer; color: var(--accent-secondary); }
button, header { display: flex; gap: 8px; align-items: center; padding: 10px 0; }
header { justify-content: space-between; }
code { font-size: 12px; }
p { color: var(--muted); }
button { background: none; font: inherit; }
[role=alert] { color: var(--text-color); }
</style>
