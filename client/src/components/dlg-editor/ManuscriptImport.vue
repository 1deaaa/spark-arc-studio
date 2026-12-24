<template>
  <ui-button v-if="!dialogOnly" secondary size="small" :disabled="!project" @click="open">{{ t('manuscript.open') }}</ui-button>
  <ui-modal :show="visible" @update:show="show => { if (!busy) visible = show; }">
    <ui-card class="sheet" role="dialog" aria-modal="true" :title="t('manuscript.open') + ' · ' + project"
      :content-style="{ overflowY: 'auto', minHeight: 0 }">
      <fieldset :disabled="busy">
        <select v-model="mode" :aria-label="t('manuscript.source')" @change="reset">
          <option value="file">{{ t('manuscript.local') }}</option>
          <option value="saved">{{ t('manuscript.saved') }}</option>
          <option value="archive">{{ t('manuscript.archive') }}</option>
        </select>
        <template v-if="mode === 'saved'">
          <small>{{ t('manuscript.keep') }}</small>
          <div v-if="available.size" class="sources">
            <label v-for="[id, path] in available" :key="id">
              <input v-model="units" type="checkbox" :value="id" @change="resetLayout">
              <b>{{ units.includes(id) ? units.indexOf(id) + 1 : '' }}</b>
              <span>{{ path }}</span>
            </label>
          </div>
          <small v-else>{{ t('manuscript.none') }}</small>
          <ui-button v-if="units.length > 1 && !preview?.committed" size="small" :disabled="busy" @click="mergeAll">
            {{ t('manuscript.merge') }}
          </ui-button>
        </template>
        <template v-else-if="mode === 'archive'">
          <small>{{ t('manuscript.archiveHint') }}</small>
          <input type="file" accept=".zip,application/zip" :aria-label="t('manuscript.archive')" @change="selectFile">
        </template>
        <input v-else type="file" accept=".txt,.md" :aria-label="t('manuscript.open')" @change="selectFile">
        <label v-if="mode === 'file'">{{ t('manuscript.encoding') }}
          <select v-model="encoding" @change="starts = order = ''; invalidate()">
            <option value="auto">{{ t('manuscript.auto') }}</option>
            <option v-for="item in encodings" :key="item">{{ item }}</option>
          </select>
        </label>
        <details v-if="mode !== 'archive'" :open="mode === 'file'">
          <summary>{{ t('manuscript.layout') }}</summary>
          <label>{{ t('manuscript.starts') }}
            <input v-model="starts" :placeholder="t('manuscript.auto')" @input="order = ''; invalidate()">
          </label>
          <label>{{ t('manuscript.order') }}
            <input v-model="order" :placeholder="t('manuscript.auto')" @input="invalidate">
          </label>
        </details>
      </fieldset>
      <p v-if="message" role="status">{{ message }}</p>
      <section v-if="restoration" class="restore">
        <strong>{{ restoration.folder }}</strong>
        <p>{{ t('manuscript.archiveCount', { chapters: restoration.chapters, originals: restoration.originals,
          identified: restoration.identified, linked: restoration.linked }) }}</p>
        <p v-if="restoration.identified < restoration.chapters">{{ t('manuscript.legacy') }}</p>
        <details>
          <summary>{{ t('manuscript.archiveTitles') }}</summary>
          <ol><li v-for="(name, i) in restoration.titles" :key="i">{{ name }}</li></ol>
        </details>
        <label>{{ t('manuscript.archiveId') }}
          <input readonly :value="restoration.archive" @focus="($event.target as HTMLInputElement).select()">
        </label>
      </section>
      <template v-if="preview">
        <p>{{ preview.encoding }} · {{ preview.folder }} · {{ t('manuscript.count', { count: preview.chapters.length }) }}</p>
        <small v-if="mode === 'saved' && !preview.committed">{{ t('manuscript.cutHint') }}</small>
        <div class="chapters">
          <div v-for="(chapter, index) in preview.chapters" :key="chapter.start" class="chapter">
            <details>
              <summary>{{ chapter.start }}–{{ chapter.end }} · {{ chapter.title }}</summary>
              <div v-for="span in chapter.sources" :key="span.unit_id" class="origin">
                {{ available.get(span.unit_id) || span.unit_id }} · {{ span.start }}–{{ span.end }}
              </div>
              <div v-if="mode === 'saved' && !preview.committed" class="lines">
                <button v-for="(text, row) in sampleLines(chapter)" :key="row" type="button"
                  :disabled="!row || busy" :title="t('manuscript.split', { line: chapter.start + row })"
                  @click="split(index, chapter.start + row)">
                  <span>{{ chapter.start + row }}</span>{{ text }}
                </button>
              </div>
              <pre v-else>{{ chapter.preview }}</pre>
            </details>
            <template v-if="!preview.committed && !preview.duplicate && preview.chapters.length > 1">
              <button type="button" :disabled="busy || index === 0" :aria-label="t('manuscript.up', { title: chapter.title })"
                @click="move(index, -1)">↑</button>
              <button type="button" :disabled="busy || index === preview.chapters.length - 1"
                :aria-label="t('manuscript.down', { title: chapter.title })" @click="move(index, 1)">↓</button>
            </template>
          </div>
        </div>
      </template>
      <template #footer>
        <ui-space justify="end">
          <ui-button :disabled="busy" @click="visible = false">{{ t('manuscript.close') }}</ui-button>
          <ui-button :disabled="!ready || busy" @click="run(false)">{{ t('manuscript.preview') }}</ui-button>
          <ui-button type="primary" :disabled="busy || !ready || !confirmation?.approval || confirmation.duplicate || confirmation.committed"
            @click="run(true)">{{ t(mode === 'file' ? 'manuscript.import' : 'manuscript.publish') }}</ui-button>
        </ui-space>
      </template>
    </ui-card>
  </ui-modal>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiButton, UiCard, UiModal, UiSpace } from '@/components/controls';
import { manuscriptRequest, recutChapters, restoreArchive, type ArchiveRestore, type ManuscriptPreview } from '@/services/manuscript';
import { flattenFileTree, useFileStore } from '@/components/stores/fileStore';

const props = defineProps<{ project: string; dialogOnly?: boolean }>();
const { t } = useI18n();
const encodings = ['utf-8', 'utf-8-sig', 'utf-16', 'utf-16-le', 'utf-16-be', 'gb18030', 'big5'];
const visible = ref(false);
const busy = ref(false);
const file = ref<File>();
const preview = ref<ManuscriptPreview>();
const restoration = ref<ArchiveRestore>();
const confirmation = computed(() => restoration.value ?? preview.value);
const encoding = ref('auto');
const starts = ref('');
const order = ref('');
const message = ref('');
const mode = ref<'file' | 'saved' | 'archive'>('file');
const units = ref<string[]>([]);
const available = computed(() => {
  const store = useFileStore();
  const paths = new Map<string, string>();
  if (store.confirmedTree?.project === props.project && store.confirmedTree.format === 'novel') {
    for (const item of flattenFileTree(store.fileTree)) {
      if (item.format === 'novel' && item.unit_id) paths.set(item.unit_id, item.path);
    }
  }
  return paths;
});
const ready = computed(() => mode.value !== 'saved' ? !!file.value
  : units.value.length > 0 && units.value.every(id => available.value.has(id)));

defineExpose({ open });

function open() {
  if (props.project && !busy.value) visible.value = true;
}

function move(index: number, step: -1 | 1) {
  const plan = preview.value;
  if (!plan || busy.value || plan.duplicate || plan.committed) return;
  const rows = plan.chapters;
  const target = index + step;
  if (!rows[index] || !rows[target]) return;
  [rows[index], rows[target]] = [rows[target], rows[index]];
  order.value = rows.map(chapter => chapter.start).join(',');
  plan.approval = '';
  message.value = t('manuscript.recheck');
}

function invalidate() {
  preview.value = undefined;
  restoration.value = undefined;
  message.value = '';
}
function resetLayout() {
  starts.value = order.value = '';
  invalidate();
}
function reset() {
  file.value = undefined;
  units.value = [];
  encoding.value = 'auto';
  resetLayout();
}
watch(() => props.project, () => { visible.value = false; reset(); });
watch(visible, open => { if (!open) reset(); });

function selectFile(event: Event) {
  reset();
  file.value = (event.target as HTMLInputElement).files?.[0];
}
function numbers(value: string) {
  return value.trim() ? value.split(/[,，]/).map(Number) : undefined;
}
function mergeAll() {
  starts.value = order.value = '1';
  void run(false);
}
function sampleLines(chapter: ManuscriptPreview['chapters'][number]) {
  return chapter.preview.split('\n').slice(0, chapter.end - chapter.start + 1);
}
function split(index: number, line: number) {
  if (!preview.value || busy.value) return;
  const rows = preview.value.chapters.map(c => c.start);
  rows.splice(index + 1, 0, line);
  order.value = rows.join(',');
  starts.value = rows.sort((a, b) => a - b).join(',');
  void run(false);
}
async function run(commit: boolean) {
  const project = props.project;
  const source = file.value;
  const approval = commit ? confirmation.value?.approval : undefined;
  if (!ready.value || busy.value || (commit && !approval)) return;
  const selected = units.value;
  busy.value = true;
  invalidate();
  try {
    if (mode.value === 'archive' && source) {
      const result = await restoreArchive(project, source, approval);
      if (project !== props.project || source !== file.value) return;
      restoration.value = result;
      if (result.committed) {
        message.value = t('manuscript.savedDone');
        await useFileStore().loadFileTree(project, 'novel');
      } else if (result.duplicate) message.value = t('manuscript.archiveDuplicate');
      return;
    }
    const layout = { starts: numbers(starts.value), order: numbers(order.value) };
    const result = source
      ? await manuscriptRequest(project, source, { encoding: encoding.value, ...layout }, approval)
      : await recutChapters(project, { units: selected, ...layout }, approval);
    if (project !== props.project || source !== file.value || selected !== units.value) return;
    preview.value = result;
    const rows = result.chapters.map(c => c.start);
    order.value = rows.join(',');
    starts.value = rows.sort((a, b) => a - b).join(',');
    if (result.committed) {
      message.value = t(source ? 'manuscript.done' : 'manuscript.savedDone');
      await useFileStore().loadFileTree(project, 'novel');
    } else if (result.duplicate) message.value = t('manuscript.duplicate');
  } catch (error) {
    if (project === props.project && source === file.value && selected === units.value) {
      if (confirmation.value?.committed) message.value = t('manuscript.refresh');
      else if (mode.value === 'archive') message.value = t(error instanceof Error && error.message === '409'
        ? 'manuscript.archiveStale' : 'manuscript.archiveFailed');
      else message.value = t(source ? 'manuscript.failed' : 'manuscript.recutFailed');
    }
  } finally {
    busy.value = false;
  }
}
</script>

<style scoped>
.sheet { width: min(94vw, 680px); max-height: 92dvh; overflow: auto; overflow-wrap: anywhere; }
.restore { margin-top: 16px; }
.restore label { margin-top: 12px; }
.restore input { width: 100%; box-sizing: border-box; font-family: monospace; }
fieldset { display: grid; gap: 12px; padding: 0; border: 0; min-width: 0; }
label { display: grid; gap: 4px; }
input, select { color: inherit; background: transparent; border: 1px solid #8888; padding: 8px; border-radius: 6px; min-width: 0; }
select { color-scheme: light dark; }
.chapters { margin-top: 6px; }
fieldset details label + label { margin-top: 10px; }
.chapter { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; align-items: start; gap: 6px; }
.chapter button { min-width: 40px; min-height: 40px; color: inherit; border: 1px solid #8888; border-radius: 6px; background: transparent; cursor: pointer; }
.chapter button:disabled { opacity: .35; cursor: default; }
.sources { max-height: 22dvh; overflow-y: auto; }
.sources label { grid-template-columns: auto 2em 1fr; align-items: center; padding: 6px; cursor: pointer; }
.sources label:has(:checked), .lines button:hover:not(:disabled) { background: #389c9320; border-radius: 6px; }
.origin { font-size: .9em; opacity: .78; margin-block: 4px; }
.lines button { display: grid; grid-template-columns: 3em 1fr; text-align: start; width: 100%; padding: 6px; border: 0; font: inherit; white-space: pre-wrap; }
.lines button:disabled { opacity: .8; }
.lines button span { opacity: .65; font-variant-numeric: tabular-nums; }
summary { cursor: pointer; padding-block: 6px; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; font: inherit; }
</style>
