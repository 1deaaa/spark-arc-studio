<template>
  <ui-modal :show="!!conflict" :mask-closable="false" :close-on-esc="false">
    <ui-card v-if="conflict" class="compare" role="dialog" aria-modal="true"
      :title="t('storyConflict.title') + ' · ' + conflict.filePath">
      <div v-if="excerpt" class="reading">
        <span>{{ excerpt.same ? t('storySave.sameText') : t('storySave.changesFrom', { line: excerpt.line }) }}</span>
        <label><input type="checkbox" v-model="fullText"> {{ t('storySave.fullText') }}</label>
      </div>
      <DialogueMerge v-if="lines" :rows="lines" :busy="busy" @apply="reviewDialogue" @back="lines = undefined" />
      <div v-else class="columns" :class="{ preview: conflict.preview, editing }">
        <section v-for="column in visibleColumns" :key="column">
          <strong>{{ labels[column] }}</strong>
          <pre>{{ excerpt && !fullText && column !== 'draft' ? excerpt.parts[column] : column === 'current' ? conflict.current?.content ?? t('storyConflict.missing') : conflict[column] }}</pre>
        </section>
      </div>
      <label v-if="editing" class="merge">
        <strong>{{ t('storyConflict.mergeTitle') }}</strong>
        <span>{{ t(suggestion === null ? 'storyConflict.manual' : 'storyConflict.suggested') }}</span>
        <textarea v-model="merged" rows="8" :disabled="busy" />
        <span v-if="!validMerge" role="alert">{{ t('storyConflict.invalidMerge') }}</span>
      </label>
      <p v-if="conflict.current?.edit_issue">{{ t('storyConflict.protected', { line: conflict.current.edit_issue.line, reason: t('storyConflict.' + conflict.current.edit_issue.code) }) }}</p>
      <p v-if="mergeError" role="alert">{{ t('storyConflict.' + mergeError) }}</p>
      <p v-if="failed" role="alert">{{ t('storyConflict.failed') }}</p>
      <template #footer>
        <ui-space v-if="conflict.preview">
          <ui-button @click="resolve('later')">{{ t('storySave.later') }}</ui-button>
          <ui-button type="primary" @click="resolve('discard')">{{ t('storySave.loadVersion') }}</ui-button>
        </ui-space>
        <ui-space v-else-if="editing">
          <ui-button :disabled="busy" @click="editing = false">{{ t('storyConflict.back') }}</ui-button>
          <ui-button :disabled="busy" @click="download(merged)">{{ t('storyConflict.exportMerge') }}</ui-button>
          <ui-button type="primary" :disabled="busy || !validMerge" @click="resolve('apply')">{{ t('storyConflict.saveMerge') }}</ui-button>
        </ui-space>
        <ui-space v-else-if="!lines">
          <ui-button v-if="conflict.current && conflict.filePath.endsWith('.md')" type="primary" :disabled="busy"
            @click="startMerge">{{ t('storyConflict.merge') }}</ui-button>
          <ui-button v-else-if="conflict.current" type="primary" :disabled="busy"
            @click="reviewDialogue()">{{ t('storyConflict.dialogueMerge') }}</ui-button>
          <ui-button @click="download(conflict.draft)">{{ t('storyConflict.copy') }}</ui-button>
          <ui-button :disabled="busy" @click="resolve('compare')">{{ t('storyConflict.compare') }}</ui-button>
          <ui-button :disabled="busy" @click="resolve('discard')">{{ t('storyConflict.discard') }}</ui-button>
          <ui-button type="warning" :disabled="busy || !conflict.current" @click="resolve('apply')">{{ t('storyConflict.apply') }}</ui-button>
        </ui-space>
      </template>
    </ui-card>
  </ui-modal>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { UiButton, UiCard, UiModal, UiSpace } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import { compareExcerpt, editableNovel, suggestNovelMerge } from '@/services/storyComparison';
import type { DialogueDecisions, DialogueMergeRow } from '@/services/storyService';
import DialogueMerge from './DialogueMerge.vue';
import { useSceneStore } from '@/components/stores/sceneStore';

const { t } = useI18n();
const store = useSceneStore();
const columns = ['base', 'current', 'draft'] as const;
const conflict = computed(() => store.conflict?.key === store._currentStoryIdentity()?.key ? store.conflict : null);
const visibleColumns = computed(() => conflict.value?.preview ? columns.slice(0, 2) : columns);
const labels = computed(() => ({
  base: t('storyConflict.base'), current: t('storyConflict.current'), draft: t('storyConflict.draft'),
}));
const fullText = ref(false);
const editing = ref(false);
const lines = ref<DialogueMergeRow[]>();
const mergeError = ref('');
async function reviewDialogue(decisions?: DialogueDecisions) {
  if (busy.value) return;
  busy.value = true;
  mergeError.value = '';
  const entry = conflict.value;
  try {
    lines.value = await store.mergeConflictDialogue(decisions);
  } catch (error) {
    if (entry === conflict.value) {
      mergeError.value = error instanceof Error && error.message === 'stale' ? 'mergeStale'
        : error instanceof Error && error.message === 'structure' ? 'mergeStructure' : 'mergeFailed';
    }
  } finally {
    busy.value = false;
  }
}
const merged = ref('');
const validMerge = computed(() => !!merged.value.trim() && editableNovel(merged.value));
const suggestion = computed(() => {
  const entry = conflict.value;
  return entry?.current ? suggestNovelMerge(entry.base, entry.current.content, entry.draft) : null;
});
function startMerge() {
  if (!conflict.value) return;
  if (!merged.value) merged.value = suggestion.value ?? conflict.value.draft;
  editing.value = true;
}
watch([conflict, () => conflict.value?.current?.revision], () => {
  fullText.value = failed.value = editing.value = false;
  merged.value = '';
  lines.value = undefined;
  mergeError.value = '';
});
const excerpt = computed(() => {
  const entry = conflict.value;
  if (!entry?.preview || !entry.current) return null;
  return compareExcerpt(entry.base, entry.current.content);
});
const busy = ref(false);
const failed = ref(false);

async function resolve(action: 'compare' | 'discard' | 'apply' | 'later') {
  busy.value = true;
  failed.value = false;
  try {
    await store.resolveConflict(action, editing.value && action === 'apply' ? merged.value : undefined);
  } catch {
    failed.value = true;
  } finally {
    busy.value = false;
  }
}

function download(text: string) {
  if (!conflict.value) return;
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([text], { type: 'text/plain;charset=utf-8' }));
  link.download = (editing.value ? 'merge-' : 'draft-') + conflict.value.filePath.split('/').pop();
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
</script>

<style scoped>
.compare { width: min(94vw, 1160px); max-height: 94dvh; overflow: auto; }
.reading { display:flex; flex-wrap:wrap; gap:.5rem; justify-content:space-between; margin-bottom:1rem; color:var(--accent-color); }
.merge { display:grid; gap:.5rem; margin-block:1rem; }
.merge textarea { padding:.9rem; border-radius:.6rem; border:1px solid var(--accent-color); font:inherit;
  line-height:1.8; color:inherit; background:color-mix(in srgb,var(--accent-color) 4%,transparent); }
.columns.editing pre { max-height:21dvh; }
.columns { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; overflow: auto; max-height: 52dvh; font: inherit; }
@media (min-width: 721px) { .columns.preview { grid-template-columns: repeat(2, minmax(0,1fr)); } }
@media (max-width: 720px) {
  .columns { grid-template-columns: minmax(0, 1fr); }
  pre { max-height: 16dvh; }
}
</style>
