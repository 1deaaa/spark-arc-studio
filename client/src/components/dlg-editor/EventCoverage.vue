<template>
  <details class="signals">
    <summary>{{ t('gameRecovery.paired', { paired: coverage.paired, total: coverage.total }) }}</summary>
    <small>{{ t('gameRecovery.simulated') }}</small>
    <div v-for="gap in gaps" :key="gap.line" class="gap">
      <small>{{ t('gameExport.arcLine', { n: gap.line }) }} · {{ t('gameRecovery.' + gap.missing) }}</small>
      <span>{{ gap.text }}</span>
    </div>
    <template v-if="coverage.paired < coverage.total">
      <textarea readonly :value="brief" rows="4" :aria-label="t('handoffDesk.preview')" @focus="selectText"/>
      <button type="button" @click="copy">
        <Copy :size="15"/>{{ t(copied ? 'components.mcpConnectCard.copied' : 'gameRecovery.supplement') }}
      </button>
      <small v-if="manual" role="alert">{{ t('handoffDesk.manual') }}</small>
    </template>
  </details>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
import { Copy } from '@lucide/vue';
import { useBriefCopy } from '@/composables/useBriefCopy';
import type { GameReport } from '@/services/gameReport';

const props = defineProps<{
  coverage: NonNullable<GameReport['event_coverage']>;
  arc: string;
  baseline: string;
}>();
const { t } = useI18n();
const gaps = computed(() => {
  const lines = props.arc.split(/\r\n?|\n/);
  return props.coverage.examples.flatMap(gap => {
    const text = lines[gap.line - 1]?.trim();
    return text ? [{ ...gap, text }] : [];
  });
});
const brief = computed(() => t('gameRecovery.eventTask', { baseline: props.baseline }));
const { copy, copied, manual, selectText } = useBriefCopy(brief);
</script>

<style scoped>
.signals { min-width:0; margin-block: .6em; line-height:1.7; }
summary { color:var(--spark-revision-mark); cursor:pointer; padding-block:.35em; }
small { display:block; color:var(--spark-text-muted); }
.gap { padding-inline-start:.8em; margin-block:.55em; border-inline-start:2px solid var(--spark-revision-mark); }
.gap span { display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
textarea { display:block; width:100%; resize:vertical; margin-block:.6em; padding:.6em; font:inherit;
  font-size:.9em; background:transparent; border:1px solid color-mix(in srgb,currentColor 18%, transparent); border-radius:8px; }
button { display:inline-flex; gap:.45em; align-items:center; color:var(--spark-revision-mark); cursor:pointer; }
</style>
