<script setup lang="ts">
import { useI18n } from 'vue-i18n';
import { ArrowRight, FilePenLine, FolderOpen } from '@lucide/vue';
import FolioHeading from '@/components/share/FolioHeading.vue';

defineProps<{ analyzing: boolean; importing: boolean }>();
defineEmits<{ create: []; import: [] }>();
const { t } = useI18n();
</script>
<template>
  <section class="style-start">
    <FolioHeading scene="style" :title="t('paper.styleTitle')" :hint="t('paper.styleHint')" />
    <button type="button" :disabled="analyzing" @click="$emit('create')">
      <FilePenLine />
      <span
        >{{ analyzing ? t('views.common.analyzing') : t('paper.styleNew') }}
        <small>{{ t('views.style.desktop.uploadSub') }}</small>
      </span>
      <ArrowRight />
    </button>
    <button type="button" :disabled="importing" :aria-busy="importing" @click="$emit('import')">
      <FolderOpen />
      <span
        >{{ t('paper.styleImport') }}
        <small>{{ t('paper.styleImportHint') }}</small>
      </span>
      <ArrowRight />
    </button>
  </section>
</template>
<style scoped>
.style-start {
  animation: paper-in 0.35s var(--ease-paper);
}
button {
  display: grid;
  grid-template-columns: auto 1fr auto;
  align-items: center;
  gap: clamp(14px, 2vw, 26px);
  padding: 20px clamp(4px, 2vw, 24px);
  width: 100%;
  border-bottom: 1px solid var(--spark-border);
  text-align: start;
  font-size: 18px;
  color: var(--ink);
  background: linear-gradient(94deg, transparent, var(--soft) 35%, transparent 68%) no-repeat;
  background-position: 130% 0;
  background-size: 310% 100%;
  transition:
    background-position 0.48s var(--ease-paper),
    scale 0.2s;
}
button:hover:not(:disabled),
button:focus-visible {
  background-position: 28% 0;
}
button:disabled {
  opacity: 0.55;
}
svg {
  color: var(--spark-primary);
  stroke-width: 1.42;
}
svg:last-child {
  width: 19px;
  transition: translate 0.34s var(--ease-paper);
}
button:hover:not(:disabled) svg:last-child {
  translate: 5px;
}
small {
  display: block;
  margin-top: 4px;
  font-size: 14px;
  line-height: 1.6;
  color: var(--spark-text-muted);
}
@media (max-width: 520px) {
  button {
    font-size: 16px;
  }
  small {
    font-size: 13px;
  }
}
</style>
