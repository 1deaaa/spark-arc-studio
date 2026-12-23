<template>
  <n-space vertical>
    <strong>{{ t('survey.title') }}</strong>
    <n-text depth="3">{{ t('survey.hint') }}</n-text>
    <n-select v-model:value="mode" :options="modes.map(value => ({ value, label: t(`survey.${value}`) }))" />
    <label v-if="mode !== 'search'">{{ t('survey.seed') }}
      <n-input-number v-model:value="seed" :min="0" :max="2147483647" :precision="0" />
    </label>
    <n-button secondary type="primary" :loading="busy" :disabled="seed == null && mode !== 'search'" @click="run">
      {{ t('survey.run') }}
    </n-button>
    <n-text v-if="error" type="error">{{ t(error) }}</n-text>
    <template v-if="survey">
      <n-space>
        <n-tag v-for="(counts, area) in survey.coverage" :key="area" :bordered="false"
          :type="counts[0] < counts[1] ? 'warning' : counts[1] ? 'success' : 'default'">
          {{ t(`survey.${area}`) }} {{ counts.join(' / ') }}
        </n-tag>
      </n-space>
      <n-text v-if="survey.limited" type="warning">{{ t('survey.budget') }}</n-text>
      <n-text v-if="survey.unvisited.length" depth="3">
        {{ t('survey.missed') }} · {{ survey.unvisited.join(' / ') }}
      </n-text>
      <n-space v-for="(trial, i) in survey.trials" :key="i" align="center">
        <n-button size="small" :disabled="trial.reason === 'invalid' && !trial.steps.length"
          @click="emit('preview', trial.steps, trial.focus)">
          {{ t('survey.play') }} {{ i + 1 }} · #{{ trial.focus + 1 }}
        </n-button>
        <n-text :type="trial.failed.length ? 'error' : trial.reason === 'end' ? 'success' : 'warning'">
          {{ trial.scene }} · {{ reason(trial.reason) }} {{ trial.detail }}
        </n-text>
        <n-text v-for="id in trial.failed" :key="id" type="error">
          ✗ {{ t(`routeChecks.${checks[id].kind}`) }} · {{ checks[id].key }}
        </n-text>
      </n-space>
    </template>
  </n-space>
</template>

<script setup lang="ts">
import { ref, watch, onBeforeUnmount } from 'vue';
import { useI18n } from 'vue-i18n';
import { NButton, NInputNumber, NSelect, NSpace, NTag, NText } from 'naive-ui';
import { requestReplay, sandboxInputs, type Exploration, type RouteCheck, type Survey } from '@/services/routeKnowledge';
import type { ReplayStep } from '@/services/arcReplay';

const props = defineProps<{
  identity: { projectName: string; filePath: string };
  revision: string; checks: RouteCheck[]; values: string; events: string; played: string;
}>();
const emit = defineEmits<{ preview: [steps: ReplayStep[], at: number] }>();
const { t } = useI18n();
const modes: Exploration['mode'][] = ['unseen', 'search', 'sample'];
const mode = ref<Exploration['mode']>('unseen');
const seed = ref<number | null>(1);
const busy = ref(false);
const error = ref('');
const survey = ref<Survey | null>(null);
let controller: AbortController | undefined;

function reason(code: string) {
  return ['missing', 'event', 'unsupported', 'played', 'blocked'].includes(code)
    ? t(`sandbox.${code}`) : t(`survey.${code}`);
}

function reset() {
  controller?.abort();
  busy.value = false;
  survey.value = null;
  error.value = '';
}

watch([props, mode, seed], reset, { deep: true });
onBeforeUnmount(reset);

async function run() {
  reset();
  controller = new AbortController();
  const { signal } = controller;
  busy.value = true;
  try {
    const report = await requestReplay(props.identity.projectName, props.identity.filePath, {
      format: 'sparkarc.route.v1', revision: props.revision, steps: [], checks: props.checks,
      explore: { mode: mode.value, seed: seed.value ?? 1 },
      sandbox: sandboxInputs(props.values, props.events, props.played),
    }, 0, 1, signal);
    if (signal.aborted) return;
    if (report.revision !== props.revision || !report.survey) error.value = 'routeKnowledge.mismatch';
    else survey.value = report.survey;
  } catch {
    if (!signal.aborted) error.value = 'sandbox.error';
  } finally {
    if (!signal.aborted) busy.value = false;
  }
}
</script>
