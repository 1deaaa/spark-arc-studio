<template>
  <ui-modal :show="!!conflict" :mask-closable="false" :close-on-esc="false">
    <ui-card v-if="conflict" class="compare" role="dialog" aria-modal="true"
      :title="t('storyConflict.title') + ' · ' + conflict.filePath">
      <div v-if="excerpt" class="reading">
        <span>{{ excerpt.same ? t('storySave.sameText') : t('storySave.changesFrom', { line: excerpt.line }) }}</span>
        <label><input type="checkbox" v-model="fullText"> {{ t('storySave.fullText') }}</label>
      </div>
      <div class="columns" :class="{ preview: conflict.preview }">
        <section v-for="column in visibleColumns" :key="column">
          <strong>{{ labels[column] }}</strong>
          <pre>{{ excerpt && !fullText ? excerpt.parts[column] : column === 'current' ? conflict.current?.content ?? t('storyConflict.missing') : conflict[column] }}</pre>
        </section>
      </div>
      <p v-if="conflict.current?.edit_issue">{{ t('storyConflict.protected', { line: conflict.current.edit_issue.line, reason: t('storyConflict.' + conflict.current.edit_issue.code) }) }}</p>
      <p v-if="failed" role="alert">{{ t('storyConflict.failed') }}</p>
      <template #footer>
        <ui-space v-if="conflict.preview">
          <ui-button @click="resolve('later')">{{ t('storySave.later') }}</ui-button>
          <ui-button type="primary" @click="resolve('discard')">{{ t('storySave.loadVersion') }}</ui-button>
        </ui-space>
        <ui-space v-else>
          <ui-button @click="download">{{ t('storyConflict.copy') }}</ui-button>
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
watch(conflict, () => { fullText.value = false; failed.value = false; });
const excerpt = computed(() => {
  const entry = conflict.value;
  if (!entry?.preview || !entry.current) return null;
  const before = entry.base.split('\n');
  const after = entry.current.content.split('\n');
  let first = 0;
  while (first < before.length && before[first] === after[first]) first++;
  let tail = 0;
  while (tail < Math.min(before.length, after.length) - first &&
    before[before.length - 1 - tail] === after[after.length - 1 - tail]) tail++;
  const slice = (lines: string[]) => lines.slice(Math.max(0, first - 2), lines.length - tail + 2).join('\n');
  return { same: entry.base === entry.current.content, line: first + 1,
    parts: { base: slice(before), current: slice(after), draft: '' } };
});
const busy = ref(false);
const failed = ref(false);

async function resolve(action: 'compare' | 'discard' | 'apply' | 'later') {
  busy.value = true;
  failed.value = false;
  try {
    await store.resolveConflict(action);
  } catch {
    failed.value = true;
  } finally {
    busy.value = false;
  }
}

function download() {
  if (!conflict.value) return;
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([conflict.value.draft], { type: 'text/plain;charset=utf-8' }));
  link.download = 'draft-' + conflict.value.filePath.split('/').pop();
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
</script>

<style scoped>
.compare { width: min(94vw, 1160px); max-height: 94dvh; overflow: auto; }
.reading { display:flex; flex-wrap:wrap; gap:.5rem; justify-content:space-between; margin-bottom:1rem; color:var(--accent-color); }
.columns { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; overflow: auto; max-height: 52dvh; font: inherit; }
@media (min-width: 721px) { .columns.preview { grid-template-columns: repeat(2, minmax(0,1fr)); } }
@media (max-width: 720px) {
  .columns { grid-template-columns: minmax(0, 1fr); }
  pre { max-height: 16dvh; }
}
</style>
