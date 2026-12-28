<template>
  <button type="button" :aria-label="t('ideaStage.launch')" :title="t('ideaStage.launch')">
    <Clapperboard :size="17" /><span v-if="!compact">{{ t('ideaStage.launch') }}</span>
  </button>
</template>
<script setup lang="ts">
import { Clapperboard } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
defineProps<{compact?:boolean}>();
const {t}=useI18n();
</script>
<style scoped>
button {display:inline-flex;align-items:center;justify-content:center;gap:6px;cursor:pointer;background:none;
  border:none;padding:6px;font:inherit;font-size:13px;color:var(--spark-text);border-radius:var(--spark-radius-sm)}
button:hover,button:focus-visible {outline:1px solid var(--spark-revision-mark);background:var(--spark-revision-wash)}
</style>
