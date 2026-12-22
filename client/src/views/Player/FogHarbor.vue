<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { examine, exercise, isExercise, readCopy, revision, storageKey, traceRoute } from '@/examples/fog-harbor/workshop';
import { background, follow } from '@/examples/fog-harbor/playback';
import FogHarborStage from './FogHarborStage.vue';
import routes from '@/examples/fog-harbor/routes.json';

const { t } = useI18n();
const canSave = ref(true);
function load() {
  try { return readCopy(localStorage.getItem(storageKey)); }
  catch { canSave.value = false; return readCopy(null); }
}
const saved = load();
const steps = ref(saved.steps);
const line = ref(saved.line);
const draft = ref(saved.line);
const editing = ref(false);
const copied = ref(false);
const fallback = ref('');
const notice = ref(saved.stale ? 'stale' : '');
const reports = computed(() => routes.map(route => {
  const prefix = traceRoute(route.choices);
  const walked = prefix && follow(prefix);
  return { ...route, ...examine(walked?.choices ?? [], draft.value.trim()) };
}));
watch([steps, line], () => {
  copied.value = false;
  fallback.value = '';
  notice.value = '';
  try {
    localStorage.setItem(storageKey, JSON.stringify({ revision, steps: steps.value, line: line.value }));
    canSave.value = true;
  } catch { canSave.value = false; }
});
function advance(choice: number | null) {
  if (steps.value.length >= 4096) { notice.value = 'error'; return; }
  steps.value = [...steps.value, choice];
}
function jump(choices: string[]) {
  const prefix = traceRoute(choices);
  if (!prefix) { notice.value = 'error'; return; }
  steps.value = prefix;
  editing.value = false;
}
function reset() {
  steps.value = [];
  draft.value = line.value = exercise.original;
  editing.value = false;
}
async function copy() {
  const data = JSON.stringify({ revision, steps: steps.value, line: line.value });
  try { await navigator.clipboard.writeText(data); copied.value = true; }
  catch { fallback.value = data; }
}
</script>

<template>
  <main class="harbor" :style="background ? { backgroundImage: `url('${background}')` } : undefined">
    <header>
      <slot name="navigation">
        <router-link to="/index">← {{ t('fogHarbor.home') }}</router-link>
      </slot>
      <span>{{ t('fogHarbor.title') }}</span>
      <button @click="editing = !editing">{{ t(editing ? 'fogHarbor.close' : 'fogHarbor.edit') }}</button>
    </header>
    <section v-if="editing" class="sheet">
      <h1>{{ t('fogHarbor.draft') }}</h1>
      <p>{{ exercise.original }}</p>
      <textarea v-model="draft" maxlength="300" :aria-label="t('fogHarbor.draft')" />
      <div class="actions">
        <button @click="draft = exercise.replacement">{{ t('fogHarbor.exercise') }}</button>
        <button @click="draft = exercise.original">{{ t('fogHarbor.restore') }}</button>
      </div>
      <div aria-live="polite">
        <div v-for="report in reports" :key="report.id" class="report">
          <strong>{{ report.id }} · {{ report.ending }}</strong>
          <span>{{ t('fogHarbor.evidence') }} · {{ report.evidence }} {{ report.basis }} · {{ exercise.rule }}/{{ report.id }}/1</span>
          <strong :class="report.result">{{ t(`fogHarbor.${report.result}`) }}</strong>
          <button :disabled="draft.trim() !== line" @click="jump(report.choices)">{{ t('fogHarbor.replay') }}</button>
        </div>
      </div>
      <div class="actions">
        <button class="primary" :disabled="!draft.trim() || draft.trim() === line" @click="line = draft.trim()">{{ t('fogHarbor.save') }}</button>
        <button @click="reset">{{ t('fogHarbor.reset') }}</button>
      </div>
      <small>{{ t(canSave ? 'fogHarbor.local' : 'fogHarbor.unavailable') }}</small>
    </section>
    <FogHarborStage v-else v-model:steps="steps" @advance="advance">
      <template #default="{ position }">{{ isExercise(position) ? line : position.node.txt }}</template>
      <template #actions>
        <button @click="copy">{{ t(copied ? 'fogHarbor.copied' : 'fogHarbor.copy') }}</button>
      </template>
      <template #extra>
        <textarea v-if="fallback" readonly :value="fallback" :aria-label="t('fogHarbor.copy')" />
      </template>
    </FogHarborStage>
    <p v-if="notice || !canSave" role="alert">{{ t(canSave ? `fogHarbor.${notice}` : 'fogHarbor.unavailable') }}</p>
  </main>
</template>

<style scoped src="./fogHarbor.css"></style>
