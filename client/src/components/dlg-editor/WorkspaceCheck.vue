<template>
  <section>
    <ui-button size="small" :loading="busy" @click="check">{{ t('workspaceCheck.run') }}</ui-button>
    <div v-if="report" aria-live="polite">
      <p v-if="report.service !== 'ready'">{{ t(`workspaceCheck.${report.service}`) }}</p>
      <ul v-else>
        <li>{{ t(`workspaceCheck.storage.${report.storage}`) }}</li>
        <li>{{ t(`workspaceCheck.sample.${report.sample}`) }}</li>
        <li>{{ t(`workspaceCheck.model.${report.model}`) }}</li>
      </ul>
      <ui-button size="small" @click="copy">{{ t(copied ? 'fogHarbor.copied' : 'workspaceCheck.copy') }}</ui-button>
      <textarea v-if="fallback" readonly :value="fallback" :aria-label="t('workspaceCheck.copy')" />
    </div>
  </section>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiButton } from '@/components/controls';
import { diagnose, type Diagnosis } from '@/services/workspaceCheck';

const props = defineProps<{ project: string }>();
const { t } = useI18n();
const report = ref<Diagnosis>();
const copied = ref(false);
const busy = ref(false);
const fallback = ref('');

async function check() {
  if (busy.value) return;
  report.value = undefined;
  busy.value = true;
  copied.value = false;
  fallback.value = '';
  try {
    report.value = await diagnose(props.project);
  } finally {
    busy.value = false;
  }
}

async function copy() {
  const current = report.value;
  const text = JSON.stringify({ schema: 'sparkarc.check.v1', ...current });
  try {
    await navigator.clipboard.writeText(text);
    if (current === report.value) copied.value = true;
  } catch {
    if (current === report.value) fallback.value = text;
  }
}
</script>

<style scoped>
section { margin-top: 12px; }
li { margin-block: 6px; }
textarea { display: block; margin-top: 8px; width: 100%; box-sizing: border-box; }
</style>
