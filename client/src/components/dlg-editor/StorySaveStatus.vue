<template>
  <ui-popover v-if="warnings.length" placement="bottom-end" width="min(340px, 92vw)">
    <template #trigger>
      <button type="button" class="save-status" :title="warningText" :aria-label="warningText">
        <CircleAlert :size="15" />{{ warnings.length }}
      </button>
    </template>
    <div style="white-space: pre-line; max-height: 45dvh; overflow: auto">{{ warningText }}</div>
  </ui-popover>
  <ui-popover v-if="progress" trigger="click" placement="bottom" :width="250">
    <template #trigger>
      <button type="button" class="save-status" :class="phase" :aria-label="label">
        <component :is="icon" :size="14" aria-hidden="true" />
        <span aria-live="polite">{{ label }}</span>
        <i v-if="memory === 'pending'" aria-hidden="true" />
      </button>
    </template>
    <strong class="filename">{{ scene.currentFilePath }}</strong>
    <p>{{ label }}</p>
    <p v-if="memory">{{ memory === 'pending' ? t('storySave.pending') : t('storySave.queued') }}</p>
    <ui-button v-if="phase === 'failed' || phase === 'local' || phase === 'unsaved'"
      size="small" @click="scene.flushStorySave()">{{ t('storySave.saveNow') }}</ui-button>
    <ui-button v-if="memory === 'pending'" size="small" :loading="sending" @click="queueMemory">
      {{ t('components.headerToolbar.absorbStoryMemory') }}
    </ui-button>
  </ui-popover>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { UiButton, UiPopover } from '@/components/controls';
import { CircleAlert, CloudCheck, CloudUpload, FilePenLine } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import { useSceneStore } from '@/components/stores/sceneStore';
import bus from '@/eventBus';

const scene = useSceneStore();
const { t } = useI18n();
const sending = ref(false);
const progress = computed(() => {
  const key = scene._currentStoryIdentity()?.key;
  return key && key !== scene.conflict?.key && key === scene.saveProgress?.key ? scene.saveProgress : null;
});
const warnings = computed(() => scene.arcWarnings && scene.arcWarnings.key === scene._currentStoryIdentity()?.key
  ? scene.arcWarnings.items : []);
const warningText = computed(() => warnings.value.map(issue =>
  t('storyConflict.protected', { line: issue.line, reason: t('storyConflict.' + issue.code) }) + (issue.excerpt ? '  ' + issue.excerpt : '')).join('\n'));
const phase = computed(() => progress.value?.phase || 'unconfirmed');
const memory = computed(() => phase.value === 'saved' ? progress.value?.memory : undefined);
const label = computed(() => {
  switch (phase.value) {
    case 'failed': return progress.value?.cached ? t('storySave.failedLocal') : t('storySave.failed');
    case 'local': return t('storySave.local');
    case 'unsaved': return t('storySave.unsaved');
    case 'saving': return t('storySave.saving');
    case 'saved': return t('storySave.saved');
    default: return t('storySave.unconfirmed');
  }
});
const icon = computed(() => {
  if (phase.value === 'saving') return CloudUpload;
  if (phase.value === 'saved') return CloudCheck;
  return phase.value === 'local' ? FilePenLine : CircleAlert;
});

async function queueMemory() {
  if (!scene.currentFilePath || sending.value) return;
  sending.value = true;
  try {
    await scene.queueCurrentStoryMemory(scene.currentFilePath);
    bus.emit('toast', { type: 'success', message: t('components.headerToolbar.absorbStoryMemoryQueued') });
  } catch (error) {
    bus.emit('toast', { type: 'error', message: error instanceof Error ? error.message :
      t('components.headerToolbar.absorbStoryMemoryFailed') });
  } finally {
    sending.value = false;
  }
}
</script>

<style scoped>
.save-status {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-width: 0;
  padding: 4px 7px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--spark-text-muted);
  font: inherit;
  font-size: 12px;
  cursor: pointer;
}
.save-status:hover { background: color-mix(in srgb, currentColor 8%, transparent); }
.save-status span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.save-status svg, .save-status i { flex: none; }
.save-status.saved svg { color: var(--spark-success); }
.save-status.failed, .save-status.unsaved { color: var(--spark-danger); }
.save-status i { width: 6px; height: 6px; border-radius: 50%; background: var(--spark-warning); }
.filename { overflow-wrap: anywhere; }
</style>
