<template>
  <section>
    <p v-if="comparison.stale" role="alert">{{ t('reviewDesk.changedSince') }}</p>
    <div class="versions">
      <div v-for="column in columns" :key="column">
        <strong>{{ label(column) }}</strong>
        <textarea readonly rows="10" :aria-label="label(column)" :value="comparison[column]" />
      </div>
    </div>
    <ui-button size="small" @click="saveCopy">{{ t('reviewDesk.copyCandidate') }}</ui-button>
  </section>
</template>

<script setup lang="ts">
import { UiButton } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import type { Comparison } from '@/services/changes';
import { downloadBlob } from '@/utils/downloadBlob';

const props = defineProps<{ comparison: Comparison; path: string }>();
const { t } = useI18n();
const columns = ['original', 'current', 'candidate'] as const;

function label(column: typeof columns[number]) {
  if (column === 'original') return t('reviewDesk.baseline');
  if (column === 'current') return t('reviewDesk.current');
  if (props.comparison.status==='pending' && props.comparison.selected?.length)
    return t('reviewDesk.selectedPreview',{count:props.comparison.selected.length});
  return t(props.comparison.status === 'committed' ? 'reviewDesk.appliedCopy' : 'reviewDesk.proposalCopy');
}

function saveCopy() {
  const extension = (props.path === 'setting:worldview' || props.path.startsWith('character:')) ? 'txt' : props.path.toLowerCase().endsWith('.md') ? 'md' : 'arc';
  downloadBlob(new Blob([props.comparison.candidate], { type: 'text/plain;charset=utf-8' }), 'proposal.' + extension);
}
</script>

<style scoped>
section { margin-block: 12px; }
.versions { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 180px), 1fr)); gap: 12px; margin-block: 8px; }
textarea { display: block; width: 100%; box-sizing: border-box; margin-top: 4px; padding: 8px; line-height: 1.6; font: inherit; }
</style>
