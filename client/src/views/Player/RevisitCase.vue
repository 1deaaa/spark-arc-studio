<template>
  <details class="case" @toggle="clearWhenClosed">
    <summary>{{ t(raw ? 'revisit.save' : 'revisit.open') }}</summary>
    <template v-if="raw">
      <p>{{ t('revisit.privacy') }}</p>
      <p v-if="!canDigest">{{ t('revisit.noVisual') }}</p>
      <label v-if="layout">
        <input type="checkbox" v-model="includeLayout" :disabled="loading" />
        {{ t('revisit.keepLayout', { format: t('imageTrial.' + layout.format), scale: layout.scale }) }}
      </label>
      <button :disabled="loading" @click="save"><Download :size="15" />{{ t('revisit.download') }}</button>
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
      <p>{{ t(result.visuals ? (result.visuals.length ? 'revisit.visualDiff' : 'revisit.visualSame') : 'revisit.noVisual',
        {count:result.visuals?.length ?? 0}) }}</p>
      <p v-if="result.visuals">{{ t(result.compared ? 'revisit.filesCompared' : 'revisit.noFiles',
        {count:result.compared, steps:result.replacements.length}) }}</p>
      <p v-if="result.automatic.length">{{ t('revisit.autoSprites',{count:result.automatic.length}) }}</p>
      <PlaytestTrail :automatic="result.automatic" :replacements="result.replacements" :stories="stories" :history="result.history" :changes="result.changes" :visuals="result.visuals" can-jump @jump="emit('jump', $event)">
        <template #line="{ point, index }">
          <details v-if="snapshot.owner">
            <summary>{{ t('playtest.revisedLine', { n: index + 1 }) }}</summary>
            <p>{{ t('playtest.revisedHint') }}</p>
            <CopyLocator :value="encodeLineLocator(stories, point)" />
          </details>
        </template>
      </PlaytestTrail>
      <p>{{ t('playtest.resume') }}</p>
      <button v-if="result.layout" @click="emit('jump', jumpFromHistory(result.history,result.history.length-1), result.layout)">
        <LocateFixed :size="15" />
        {{ t('playtest.layoutJump', { format: t('imageTrial.' + result.layout.format), scale: result.layout.scale }) }}
      </button>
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
import { jumpFromHistory, type PlaytestLayout, type PlaytestJump, type PlaytestSnapshot } from '@/services/playtestCard';
import type { StoryScene } from '@/utils/scriptProgress';
import { encodeLineLocator } from '@/services/playtestLocator';
import CopyLocator from './CopyLocator.vue';
import PlaytestTrail from './PlaytestTrail.vue';

const props = defineProps<{ snapshot: PlaytestSnapshot; stories: StoryScene[]; raw?: string; layout?: PlaytestLayout }>();
const emit = defineEmits<{ jump: [point: PlaytestJump, layout?: PlaytestLayout] }>();
const { t } = useI18n();
const error = ref('');
const result = shallowRef<Awaited<ReturnType<typeof checkRevisit>>>();
const canDigest = !!globalThis.crypto?.subtle;
const picker = ref<HTMLInputElement>();
const includeLayout = ref(false);
const loading = ref(false);
let generation = 0;
function reset() {
  generation++;
  includeLayout.value = false;
  result.value = undefined;
  error.value = '';
  loading.value = false;
}
function clearWhenClosed(event: Event) {
  if (!(event.currentTarget as HTMLDetailsElement).open) reset();
}
watch(() => [props.raw, props.snapshot.snapshot], reset);
onBeforeUnmount(reset);

async function save() {
  if (loading.value) return;
  const id = generation;
  loading.value = true;
  error.value = '';
  try {
    const blob = await exportRevisit(props.snapshot, props.stories, props.raw || '', includeLayout.value);
    if (id !== generation) return;
    downloadBlob(blob, 'SparkArc.revisit.json');
  } catch {
    if (id === generation) error.value = 'revisit.invalid';
  } finally {
    if (id === generation) loading.value = false;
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
    if (id !== generation) return;
    const checked = await checkRevisit(props.snapshot, props.stories, text);
    if (id === generation) result.value = checked;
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
label { cursor: pointer; accent-color: var(--accent-secondary); }
button, header, label { display: flex; gap: 8px; align-items: center; padding: 10px 0; }
header { justify-content: space-between; }
code { font-size: 12px; }
p { color: var(--muted); }
button { background: none; font: inherit; }
[role=alert] { color: var(--text-color); }
</style>
