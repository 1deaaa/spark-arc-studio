<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { examine, exercise, follow, isExercise, readCopy, revision, scenes, storageKey, traceRoute } from '@/examples/fog-harbor/workshop';
import manifest from '@/examples/fog-harbor/manifest.json';
import routes from '@/examples/fog-harbor/routes.json';

const { t } = useI18n();
const images = import.meta.glob<string>('../../examples/fog-harbor/*.svg', { eager: true, query: '?url', import: 'default' });
const background = images['../../examples/fog-harbor/' + manifest.backgrounds.fog];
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
const run = computed(() => follow(steps.value));
const pos = computed(() => run.value?.position);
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
    <section v-else class="stage">
      <h1>{{ manifest.title }}</h1>
      <div class="sheet">
        <article v-if="pos?.kind === 'line'" aria-live="polite">
          <small>{{ scenes[pos.cursor.scene].scene }}　/　{{ pos.node.speaker }}</small>
          <p>{{ isExercise(pos) ? line : pos.node.txt }}</p>
          <div v-if="pos.node.opt?.length" class="actions">
            <button v-for="(option, i) in pos.node.opt" :key="i" @click="advance(i)">{{ option.optn }}</button>
          </div>
          <button v-else class="primary" @click="advance(null)">{{ t('fogHarbor.next') }} →</button>
        </article>
        <h2 v-else>{{ t(pos?.kind === 'end' ? 'fogHarbor.end' : 'fogHarbor.error') }}</h2>
        <p v-if="run?.choices.length">{{ t('fogHarbor.route') }} · {{ run.choices.join(' → ') }}</p>
        <footer class="actions">
          <button :disabled="!steps.length" @click="steps = steps.slice(0, -1)">{{ t('fogHarbor.back') }}</button>
          <button @click="steps = []">{{ t('fogHarbor.restart') }}</button>
          <button @click="copy">{{ t(copied ? 'fogHarbor.copied' : 'fogHarbor.copy') }}</button>
        </footer>
        <textarea v-if="fallback" readonly :value="fallback" :aria-label="t('fogHarbor.copy')" />
      </div>
    </section>
    <p v-if="notice || !canSave" role="alert">{{ t(canSave ? `fogHarbor.${notice}` : 'fogHarbor.unavailable') }}</p>
  </main>
</template>

<style scoped>
.harbor { display: block; height: 100dvh; overflow: auto; box-sizing: border-box; background: #102537 center / cover; color: #fdf8e8; padding: clamp(14px, 4vw, 48px); }
header, .actions, .report { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
header, .report { justify-content: space-between; }
header { padding: 12px 18px; background: #0c1d30ba; border-radius: 12px; }
a { color: inherit; }
.stage, .sheet { max-width: 840px; margin: 6vh auto 0; }
.stage > h1 { font: 500 clamp(36px, 7vw, 80px) serif; letter-spacing: .16em; text-shadow: 0 3px 16px #122139; margin-bottom: 18vh; }
.sheet { padding: clamp(18px, 4vw, 38px); border: 1px solid #bad7d744; border-radius: 18px; background: #071a2bec; box-shadow: 0 20px 55px #03142545; overflow-wrap: anywhere; }
article p { font: 1.3rem/1.9 serif; }
button, textarea { color: inherit; background: #ffffff0c; border: 1px solid #b8dbdf77; padding: 10px 16px; border-radius: 8px; font: inherit; }
button { cursor: pointer; }
button:disabled { opacity: .52; cursor: default; }
button:enabled:hover, .primary { color: #11283e; background: #f9dc9b; }
textarea { width: 100%; box-sizing: border-box; min-height: 78px; }
.actions { margin: 16px 0; }
.report, footer { border-top: 1px solid #bad7d737; padding-top: 14px; margin-top: 14px; }
small, .valid { color: #97e1d5; }
.conflict { color: #ff9983; }
@media (max-width: 600px) { .stage > h1 { margin-bottom: 12vh; } header span { display: none; } .harbor { background-position: 78% center; } .report { display: grid; grid-template-columns: 1fr 1fr; } }
</style>
