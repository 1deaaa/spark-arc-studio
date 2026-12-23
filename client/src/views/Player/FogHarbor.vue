<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { examine, exercise, isExercise, readCopy, revision, storageKey, traceRoute } from '@/examples/fog-harbor/workshop';
import { background, follow } from '@/examples/fog-harbor/playback';
import FogHarborEditions from './FogHarborEditions.vue';
import FogHarborTrace from './FogHarborTrace.vue';
import FogHarborStage from './FogHarborStage.vue';
import routes from '@/examples/fog-harbor/routes.json';

const { t, locale } = useI18n();
const canSave = ref(true);
function load() {
  try { return readCopy(localStorage.getItem(storageKey)); }
  catch { canSave.value = false; return readCopy(null); }
}
const saved = load();
const steps = ref(saved.steps);
const line = ref(saved.line);
const draft = ref(saved.line);
const props = defineProps<{ startEditing?: boolean }>();
const editing = ref(!!props.startEditing);
watch(() => props.startEditing, value => { editing.value = !!value; });
const copied = ref(false);
const fallback = ref('');
const notice = ref(saved.stale ? 'stale' : '');
const visits = routes.flatMap(route => Array.from({ length: route.visits }, (_, index) => ({ ...route, visit: index + 1 })));
const reports = computed(() => visits.map(route => {
  const prefix = traceRoute(route.choices, route.visit);
  const walked = prefix && follow(prefix);
  const check = examine(walked?.choices ?? [], draft.value.trim());
  const observedChoices = walked?.choices ?? [];
  return { ...route, ...check, prefix, observedChoices, result: walked ? check.result : 'unknown' };
}));
// 公开报告只组装样例路线与判定，不序列化编辑器副本、个人台词或浏览器环境。
const reportText = computed(() => {
  const text = draft.value.trim();
  const original = text === exercise.original;
  const preset = text === exercise.replacement;
  const variant = original ? t('fogHarbor.restore') : preset ? t('fogHarbor.exercise') : t('fogHarbor.privateLine');
  const rows = reports.value.map(row => {
    const expected = original ? 'valid' : !preset ? 'unknown' : row.expected.nanxing ? 'valid' : 'conflict';
    const actual = row.prefix ? t(`fogHarbor.${row.result}`) : t('fogHarbor.error');
    return [
      [exercise.rule, row.id, row.visit].join('/'),
      row.observedChoices.join(' → ') || '—',
      t(`fogHarbor.${expected}`), actual,
    ].map(value => value.replaceAll('|', '\\|')).join(' | ');
  });
  return [
    '# SparkArc · ' + revision + ' · ' + locale.value,
    '', t('fogHarbor.edit') + ' → ' + variant,
    '', '| ID | ' + t('fogHarbor.route') + ' | ' + t('fogHarbor.expected') + ' | ' + t('fogHarbor.observed') + ' |',
    '| --- | --- | --- | --- |', ...rows.map(row => '| ' + row + ' |'),
    '', t('fogHarbor.reportNotes'), '',
    '- `client/src/views/Player/__tests__/FogHarbor.spec.ts`',
    '- `server/test/commands/test_bench.py`',
    '- `cd client` → `npm test -- FogHarbor arcReplay`',
  ].join('\n');
});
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
function jump(prefix: (number | null)[] | null) {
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
      <FogHarborEditions :draft="draft" />
      <div aria-live="polite">
        <div v-for="report in reports" :key="report.id + report.visit" class="report">
          <strong>{{ report.id }} · {{ report.ending }}</strong>
          <span>{{ t('fogHarbor.evidence') }} · {{ report.evidence }} {{ report.basis }} · {{ exercise.rule }}/{{ report.id }}/{{ report.visit }}</span>
          <strong :class="report.result">{{ t(`fogHarbor.${report.result}`) }}</strong>
          <button :disabled="!report.prefix || draft.trim() !== line" @click="jump(report.prefix)">{{ t('fogHarbor.replay') }}</button>
        </div>
      </div>
      <div class="actions">
        <button class="primary" :disabled="!draft.trim() || draft.trim() === line" @click="line = draft.trim()">{{ t('fogHarbor.save') }}</button>
        <button @click="reset">{{ t('fogHarbor.reset') }}</button>
      </div>
      <small>{{ t(canSave ? 'fogHarbor.local' : 'fogHarbor.unavailable') }}</small>
      <details class="feedback">
        <summary>{{ t('fogHarbor.feedback') }}</summary>
        <p>{{ t('fogHarbor.reportPrivacy') }}</p>
        <pre>{{ reportText }}</pre>
        <a download="fog-harbor-report.md" :href="'data:text/markdown;charset=utf-8,' + encodeURIComponent(reportText)">
          {{ t('fogHarbor.downloadReport') }}
        </a>
      </details>
    </section>
    <FogHarborStage v-else v-model:steps="steps" @advance="advance">
      <template #default="{ position }">{{ isExercise(position) ? line : position.node.txt }}</template>
      <template #actions>
        <button @click="copy">{{ t(copied ? 'fogHarbor.copied' : 'fogHarbor.copy') }}</button>
      </template>
      <template #extra>
        <FogHarborTrace :steps="steps" :line="line" @replay="jump" />
        <textarea v-if="fallback" readonly :value="fallback" :aria-label="t('fogHarbor.copy')" />
      </template>
    </FogHarborStage>
    <p v-if="notice || !canSave" role="alert">{{ t(canSave ? `fogHarbor.${notice}` : 'fogHarbor.unavailable') }}</p>
  </main>
</template>

<style scoped src="./fogHarbor.css"></style>
