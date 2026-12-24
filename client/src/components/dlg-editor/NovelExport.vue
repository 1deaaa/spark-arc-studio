<template>
  <ui-dropdown trigger="click" :options="options" :disabled="!project || busy" @select="download">
    <ui-button :quaternary="compact" :circle="compact" :secondary="!compact" :size="compact ? 'medium' : 'small'"
      :loading="busy" :disabled="!project" :aria-label="t('novelExport.title')">
      <template #icon><ui-icon :component="Download" /></template>
      <template v-if="!compact">{{ t('novelExport.title') }}</template>
    </ui-button>
  </ui-dropdown>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiButton, UiDropdown, UiIcon, type DropdownOption } from '@/components/controls';
import { Download } from '@lucide/vue';
import { useSceneStore } from '../stores/sceneStore';
import { NOVEL_SUBMISSION_PLATFORMS, downloadNovelArchive, downloadNovelSubmissionExport } from '@/services/storyService';
import bus from '@/eventBus';

const props = defineProps<{ project: string | null; compact?: boolean }>();
const { t } = useI18n();
const scene = useSceneStore();
const busy = ref(false);
const options = computed<DropdownOption[]>(() => [
  { key: 'archive', label: t('novelExport.archive') },
  { key: 'divider', type: 'divider' },
  ...NOVEL_SUBMISSION_PLATFORMS.map(key => ({
    key, label: t(`components.novelEditor.submissionExport.platforms.${key}`),
  })),
]);

let controller: AbortController | undefined;
watch(() => props.project, () => controller?.abort());
onBeforeUnmount(() => controller?.abort());

async function download(key: string | number) {
  const project = props.project;
  const platform = NOVEL_SUBMISSION_PLATFORMS.find(value => value === key);
  if (!project || busy.value || (!platform && key !== 'archive')) return;
  controller = new AbortController();
  const { signal } = controller;
  busy.value = true;
  try {
    const saved = !scene.currentFilePath || await scene.flushStorySave();
    if (signal.aborted || props.project !== project) return;
    if (!saved || (scene.currentFilePath && !scene.savedStoryRevision())) {
      bus.emit('toast', { type: 'warning', message: t('novelExport.unsaved') });
      return;
    }
    if (platform) await downloadNovelSubmissionExport(project, platform, signal);
    else await downloadNovelArchive(project, signal);
    if (!signal.aborted) bus.emit('toast', { type: 'success', message: t('novelExport.download') });
  } catch (cause) {
    if (signal.aborted) return;
    const reason = cause instanceof Error ? cause.message : '';
    const message = platform ? t('components.novelEditor.submissionExport.failed') + (reason ? ' · ' + reason : '')
      : t(reason === '409' ? 'novelExport.changed' : reason === '404' ? 'novelExport.empty' : 'novelExport.failed');
    bus.emit('toast', { type: 'error', message });
  } finally {
    busy.value = false;
  }
}
</script>
