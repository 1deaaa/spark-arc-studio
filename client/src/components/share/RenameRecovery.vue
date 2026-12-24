<template>
  <ui-modal :show="!!pending" :mask-closable="false" :close-on-esc="false">
    <ui-card v-if="pending" class="recovery" role="dialog" aria-modal="true"
      :title="t('renameRecovery.title') + ' · ' + pending.project">
      <p v-if="pending.receipt">{{ t('renameRecovery.detail', { count: pending.receipt.count }) }}</p>
      <p v-if="failed || !pending.receipt" role="alert">{{ t('renameRecovery.failed') }}</p>
      <template #footer>
        <ui-space justify="end">
          <ui-button :disabled="busy" @click="files.recovery = null">{{ t('manuscript.close') }}</ui-button>
          <ui-button :disabled="busy" @click="check(false)">{{ t('reviewDesk.refresh') }}</ui-button>
          <ui-button v-if="pending.receipt" type="primary" :loading="busy" @click="check(true)">
            {{ t('renameRecovery.recover') }}
          </ui-button>
        </ui-space>
      </template>
    </ui-card>
  </ui-modal>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiButton, UiCard, UiModal, UiSpace } from '@/components/controls';
import { useProjectStore } from '../stores/projectStore';
import { useFileStore } from '../stores/fileStore';
import { getUserId } from '@/services/apiClient';
import { recoverStoryPaths } from '@/services/storyService';
import bus from '@/eventBus';

const { t } = useI18n();
const files = useFileStore();
const projects = useProjectStore();
const pending = computed(() => files.recovery?.project === projects.currentProject &&
  files.recovery?.owner === getUserId() ? files.recovery : null);
const busy = ref(false);
const failed = ref(false);
watch(pending, () => { failed.value = false; });

async function check(apply: boolean) {
  const task = pending.value;
  if (!task || task.owner !== getUserId() || busy.value) return;
  busy.value = true;
  failed.value = false;
  try {
    if (apply && task.receipt) {
      const result = await recoverStoryPaths(task.project, task.receipt.id);
      if (task !== pending.value || task.owner !== getUserId()) return;
      bus.emit('toast', { type: 'success', message: t(result === 'restored'
        ? 'renameRecovery.restored' : 'renameRecovery.committed') });
    }
    await files.loadFileTree(task.project);
    if (pending.value === task) failed.value = true;
  } catch {
    if (task === pending.value) failed.value = true;
  } finally {
    busy.value = false;
  }
}
</script>

<style scoped>
.recovery { width: min(94vw, 540px); max-height: 90dvh; overflow: auto; overflow-wrap: anywhere; }
</style>
