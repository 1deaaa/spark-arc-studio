<template>
  <ui-modal :show="!!protectedArc" @update:show="open => { if (!open) store.protectedArc = null; }">
    <ui-card v-if="protectedArc" class="compare" role="dialog" aria-modal="true" :title="protectedArc.filePath">
      <p>{{ t('storyConflict.protected', { line: protectedArc.issue.line }) }}</p>
      <pre>{{ protectedArc.content }}</pre>
      <ui-button @click="store.protectedArc = null">{{ t('manuscript.close') }}</ui-button>
    </ui-card>
  </ui-modal>
  <ui-modal :show="!!conflict" :mask-closable="false" :close-on-esc="false">
    <ui-card v-if="conflict" class="compare" role="dialog" aria-modal="true"
      :title="t('storyConflict.title') + ' · ' + conflict.filePath">
      <div class="columns">
        <section v-for="column in columns" :key="column">
          <strong>{{ labels[column] }}</strong>
          <pre>{{ column === 'current' ? conflict.current?.content ?? t('storyConflict.missing') : conflict[column] }}</pre>
        </section>
      </div>
      <p v-if="conflict.current?.edit_issue">{{ t('storyConflict.protected', { line: conflict.current.edit_issue.line }) }}</p>
      <p v-if="failed" role="alert">{{ t('storyConflict.failed') }}</p>
      <template #footer>
        <ui-space>
          <ui-button @click="download">{{ t('storyConflict.copy') }}</ui-button>
          <ui-button :disabled="busy" @click="resolve('compare')">{{ t('storyConflict.compare') }}</ui-button>
          <ui-button :disabled="busy" @click="resolve('discard')">{{ t('storyConflict.discard') }}</ui-button>
          <ui-button type="warning" :disabled="busy || !conflict.current || !!conflict.current.edit_issue" @click="resolve('apply')">{{ t('storyConflict.apply') }}</ui-button>
        </ui-space>
      </template>
    </ui-card>
  </ui-modal>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { UiButton, UiCard, UiModal, UiSpace } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import { useSceneStore } from '@/components/stores/sceneStore';

const { t } = useI18n();
const store = useSceneStore();
const protectedArc = computed(() => store.visibleProtectedArc());
const columns = ['base', 'current', 'draft'] as const;
const conflict = computed(() => store.conflict?.key === store._currentStoryIdentity()?.key ? store.conflict : null);
const labels = computed(() => ({
  base: t('storyConflict.base'), current: t('storyConflict.current'), draft: t('storyConflict.draft'),
}));
const busy = ref(false);
const failed = ref(false);

async function resolve(action: 'compare' | 'discard' | 'apply') {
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
.columns { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; overflow: auto; max-height: 52dvh; font: inherit; }
@media (max-width: 720px) {
  .columns { grid-template-columns: minmax(0, 1fr); }
  pre { max-height: 16dvh; }
}
</style>
