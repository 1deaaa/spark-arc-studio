<template>
  <div class="copy-locator">
    <button v-if="value" type="button" @click="copy"><Copy :size="16" />{{ t('playtest.copyLocator') }}</button>
    <p v-else role="status">{{ t('playtest.noLocator') }}</p>
    <textarea v-if="manual" :aria-label="t('playtest.copyLocator')" readonly :value="value" rows="3"
      @focus="($event.target as HTMLTextAreaElement).select()" />
    <p v-if="copied" role="status">{{ t('playtest.locatorCopied') }}</p>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Copy } from '@lucide/vue';

const props = defineProps<{ value: string }>();
const { t } = useI18n();
const copied = ref(false);
const manual = ref(false);
watch(() => props.value, () => { copied.value = manual.value = false; });
async function copy() {
  const text = props.value;
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
    if (props.value === text) copied.value = true;
  } catch {
    if (props.value === text) manual.value = true;
  }
}
</script>

<style scoped>
button { cursor:pointer; display:flex; gap:.5rem; align-items:center; padding:.6rem 0; color:var(--accent-secondary); }
textarea { width:100%; box-sizing:border-box; color:inherit; background:transparent; border:1px solid var(--rule); }
</style>
