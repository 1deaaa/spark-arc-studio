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
      <p>{{ t('revisit.check',{limit:revisitLimit}) }}</p>
      <input type="file" multiple hidden ref="picker" accept=".json,application/json" @change="read" />
      <button :disabled="loading" @click="picker?.click()"><FolderOpen :size="15" />{{ t('revisit.select') }}</button>
    </template>
    <p v-if="total>1" role="status">{{ t('revisit.progress',{done:rows.length,total,issues}) }}</p>
    <div v-if="total>1" class="routes">
      <button type="button" v-for="(row,index) in rows" :key="index" :aria-pressed="index===selected"
        @click="selected=index">
        <bdi>{{ index+1 }} · {{ row.name }}</bdi>
        <small>{{ 'error' in row ? t('revisit.batch_'+row.error)
          : t(row.changedSteps ? 'revisit.changedSteps' : 'revisit.noChangeFound',{count:row.changedSteps}) }}</small>
      </button>
    </div>
    <p v-if="current && 'error' in current" role="alert">{{ t('revisit.'+current.error) }}</p>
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
      <PlaytestTrail :key="selected" :automatic="result.automatic" :replacements="result.replacements" :stories="stories" :history="result.history" :changes="result.changes" :visuals="result.visuals" can-jump @jump="emit('jump', $event)">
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
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { Download, FolderOpen, LocateFixed } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import { downloadBlob } from '@/utils/downloadBlob';
import { revisitBatch, revisitLimit, exportRevisit, type RevisitRow } from '@/services/playtestRevisit';
import { jumpFromHistory, type PlaytestLayout, type PlaytestJump, type PlaytestSnapshot } from '@/services/playtestCard';
import type { StoryScene } from '@/utils/scriptProgress';
import { encodeLineLocator } from '@/services/playtestLocator';
import CopyLocator from './CopyLocator.vue';
import PlaytestTrail from './PlaytestTrail.vue';

const props = defineProps<{ snapshot: PlaytestSnapshot; stories: StoryScene[]; raw?: string; layout?: PlaytestLayout }>();
const emit = defineEmits<{ jump: [point: PlaytestJump, layout?: PlaytestLayout] }>();
const { t } = useI18n();
const error = ref('');
const rows = shallowRef<RevisitRow[]>([]);
const selected = ref(0);
const total = ref(0);
const current = computed(()=>rows.value[selected.value]);
const result = computed(()=>current.value && 'result' in current.value ? current.value.result : undefined);
const issues = computed(()=>rows.value.filter(row=>'error' in row || row.changedSteps>0).length);
const canDigest = !!globalThis.crypto?.subtle;
const picker = ref<HTMLInputElement>();
const includeLayout = ref(false);
const loading = ref(false);
let generation = 0;
function reset() {
  generation++;
  includeLayout.value = false;
  selected.value = total.value = 0;
  rows.value = [];
  error.value = '';
  loading.value = false;
}
function clearWhenClosed(event: Event) {
  if (!(event.currentTarget as HTMLDetailsElement).open) reset();
}
watch(() => [props.raw, props.snapshot.snapshot, props.snapshot.owner, props.stories], reset);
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
  const files = Array.from(picker.value?.files ?? []);
  if (!files.length || loading.value) return;
  picker.value!.value = '';
  reset();
  if (files.length>revisitLimit) {
    error.value='revisit.tooMany';
    return;
  }
  total.value=files.length;
  const id = generation;
  loading.value = true;
  try {
    for await (const row of revisitBatch(props.snapshot,props.stories,files)) {
      if (id !== generation) return;
      rows.value=[...rows.value,row];
    }
  } catch {
    if (id===generation) error.value='revisit.invalid';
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
.routes { max-height:28dvh; overflow:auto; overscroll-behavior:contain; }
.routes button { width:100%; justify-content:space-between; text-align:start; padding:.45em; border-radius:6px; }
.routes button[aria-pressed=true] { background:var(--spark-revision-wash); box-shadow:inset 2px 0 var(--accent-secondary); }
.routes bdi { min-width:0; overflow-wrap:anywhere; }
.routes small { flex:none; max-width:50%; }
[role=alert] { color: var(--text-color); }
</style>
