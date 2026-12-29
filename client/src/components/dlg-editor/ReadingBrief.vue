<template>
  <pre v-if="text" tabindex="0">{{ text }}</pre>
  <UiButton size="small" :disabled="disabled || !text" @click="copyBrief">{{ t('readUntil.copy') }}</UiButton>
</template>

<script setup lang="ts">
import { useI18n } from 'vue-i18n';
import { UiButton } from '@/components/controls';
import bus from '@/eventBus';

const props = defineProps<{ text:string; disabled:boolean }>();
const { t } = useI18n();
async function copyBrief() {
  const text = props.text;
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
    bus.emit('toast', { type:'success', message:t('readUntil.copied') });
  } catch {
    bus.emit('toast', { type:'warning', message:t('readUntil.manual') });
  }
}
</script>

<style scoped>
pre { max-height:26dvh; overflow:auto; white-space:pre-wrap; overflow-wrap:anywhere; font:inherit; line-height:1.6; }
</style>
