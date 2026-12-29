<template>
  <section class="retest">
    <strong v-if="comparison.selected">{{ t('reviewDesk.selectedPreview', { count: comparison.selected.length }) }}</strong>
    <strong v-else>{{ t(comparison.status === 'committed' ? 'reviewDesk.appliedCopy' : 'reviewDesk.proposalCopy') }}</strong>
    <p v-if="comparison.stale" role="alert">{{ t('reviewDesk.changedSince') }}</p>
    <p v-if="!plan || !target" role="alert">{{ t('routeReplay.changed') }}</p>
    <template v-else>
      <p>{{ t('reviewDesk.routeScope') }}</p>
      <select v-model.number="selected" :aria-label="t('reviewDesk.retest')">
        <option v-for="(change, i) in plan.changes" :key="change.entry.line" :value="i">
          {{ change.steps ? '▶' : '—' }} {{ t('reviewDesk.sceneLine', change.entry) }} · {{ change.after.slice(0, 42) }}
        </option>
      </select>
      <p class="diff"><del>{{ target.before }}</del><ins>{{ target.after }}</ins></p>
      <details v-if="groups.length || notes.length" class="links" open>
        <summary>{{ t('reviewDesk.linkedContext') }}</summary>
        <dl>
          <template v-for="group in groups" :key="group.label">
            <dt>{{ t(`reviewDesk.${group.label}`) }}</dt>
            <dd><span v-for="(value, i) in group.values" :key="i">{{ value }}</span></dd>
          </template>
          <template v-if="notes.length">
            <dt>{{ t('reviewDesk.baseNotes') }}</dt>
            <dd><span v-for="note in notes" :key="noteKey(note)">
              {{ t(`routeFacts.${note.perspective ?? 'belief'}`) }} · {{ note.character }} · {{ note.fact }} · {{ t(`routeKnowledge.${note.kind}`) }}
              <small v-if="note.basis">{{ note.basis }}</small>
            </span></dd>
          </template>
        </dl>
      </details>
      <p v-if="!target.steps" role="alert">{{ t(plan.limited ? 'reviewDesk.routeLimit' :
        plan.broken ? 'reviewDesk.routeBroken' : 'reviewDesk.unreachable') }}</p>
      <template v-else-if="run">
        <div v-if="recording" class="recording">
          <button @click="seekRecorded(recording.index)">
            {{ t('reviewDesk.resumeRecording', { step: recording.index + 1 }) }}
          </button>
          <select v-if="visits.length" :value="visits.some(v => v.index === recordedIndex) ? recordedIndex : -1" :aria-label="t('reviewDesk.visitLine')"
            @change="seekRecorded(Number(($event.target as HTMLSelectElement).value))">
            <option disabled value="-1">{{ t('reviewDesk.visitLine') }}</option>
            <option v-for="visit in visits" :key="visit.index" :value="visit.index">
              {{ visit.index + 1 }} · {{ t('fogHarbor.visit', { n: visit.visit }) }}
            </option>
          </select>
          <span v-else>{{ t('reviewDesk.missedLine') }}</span>
        </div>
        <p v-else-if="saved" role="status">{{ t('reviewDesk.unmatchedRecording') }}</p>
        <div class="stage">
          <small v-if="recording && recordedIndex >= 0">{{ t('reviewDesk.onRecording', { step: recordedIndex + 1, total: recording.steps.length + 1 }) }}</small>
          <small v-if="run.choices.length">{{ run.choices.join(' → ') }}</small>
          <template v-if="run.position.kind === 'line'">
            <strong>{{ plan.scenes[run.position.cursor.scene].scene }} · {{ run.position.node.speaker || run.position.node.chr }}</strong>
            <p>{{ run.position.node.txt }}</p>
            <div v-if="steps.length < maxReplaySteps" class="buttons">
              <button v-for="(option, i) in run.position.node.opt" :key="i" @click="advance(i)">{{ option.optn }}</button>
              <button v-if="!run.position.node.opt?.length" @click="advance(null)">{{ t('fogHarbor.next') }} →</button>
            </div>
            <span v-else>{{ t('routeReplay.limit') }}</span>
          </template>
          <p v-else>{{ t('fogHarbor.end') }}</p>
          <span v-if="failure" role="alert">{{ t(`routeReplay.${failure}`) }}</span>
        </div>
        <div class="buttons">
          <button :disabled="previous < 0" @click="seek(steps.slice(0, previous))">{{ t('fogHarbor.previousChoice') }}</button>
          <button @click="seek(target.steps())">{{ t('reviewDesk.returnToEdit') }}</button>
          <button @click="seek([])">{{ t('fogHarbor.restart') }}</button>
        </div>
      </template>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { advanceReplay, followReplay, maxReplaySteps, replayRecordedPath, selectReplayVersion, type StoredWalk, type ReplayStep } from '@/services/arcReplay';
import { planChangeReplay } from '@/services/changeReplay';
import { addressOf, noteKey, readNotes } from '@/services/routeKnowledge';
import { loadCreativeCache, storyPersistKey, storyReplayKey } from '@/utils/creativeLocalCache';
import type { ChangeItem, Comparison } from '@/services/changes';

const props = defineProps<{ project: string; base: string; revision?: string; comparison: Comparison; impact: NonNullable<ChangeItem['impact']> }>();
const { t } = useI18n();
const plan = computed(() => planChangeReplay(props.comparison, props.impact.dialogues));
const selected = ref(0);
const target = computed(() => plan.value?.changes[selected.value]);
const identity = computed(() => props.comparison.display_path && storyPersistKey(props.project, props.comparison.display_path));
const baseline = computed(() => identity.value && props.base ? readNotes(identity.value, props.base) : []);
const saved = computed(() => identity.value ? loadCreativeCache<StoredWalk>(storyReplayKey(identity.value)) : null);
const recording = computed(() => {
  const record = selectReplayVersion(saved.value,props.base).saved;
  if (!record || !plan.value || (record.revision !== props.base &&
      !(props.comparison.status === 'committed' && record.revision === props.revision))) return null;
  return replayRecordedPath(plan.value.scenes, record);
});
const visits = computed(() => {
  const cursor = target.value?.cursor;
  if (!cursor || !recording.value) return [];
  const address = JSON.stringify(addressOf(cursor));
  return recording.value.history.flatMap(({ position, visit }, index) =>
    JSON.stringify(addressOf(position.cursor)) === address ? [{ index, visit }] : []);
});
const notes = computed(() => {
  const cursor = target.value?.cursor;
  if (!cursor) return [];
  const address = JSON.stringify(addressOf(cursor));
  return baseline.value.filter(note => note.kind !== 'exception' && !note.prefix && JSON.stringify(note.address) === address);
});
function describe(entries: [string, unknown][]) {
  return entries.map(([key, value]) => key + ' · ' + (typeof value === 'string' ? value : JSON.stringify(value)));
}
const groups = computed(() => {
  const line = target.value;
  if (!line) return [];
  return [
    { label: 'branch', values: line.entry.choices.length ? [line.entry.choices.join(' → ')] : [] },
    { label: 'outgoing', values: [...line.options, ...(line.next ? ['→ ' + line.next] : [])] },
    { label: 'lineCues', values: describe(line.cues) },
    { label: 'lineActions', values: describe(line.actions) },
    { label: 'sceneRules', values: describe(line.rules) },
  ].filter(group => group.values.length);
});
const steps = ref<ReplayStep[]>([]);
const recordedIndex = computed(() => {
  const path = recording.value?.steps;
  return path && steps.value.length <= path.length && steps.value.every((step, i) => step === path[i])
    ? steps.value.length : -1;
});
function seekRecorded(index: number) {
  if (recording.value) seek(recording.value.steps.slice(0, index));
}
const failure = ref('');
const run = computed(() => plan.value && target.value?.steps ? followReplay(plan.value.scenes, steps.value) : null);
const previous = computed(() => {
  for (let i = steps.value.length - 1; i >= 0; i--) if (steps.value[i] !== null) return i;
  return -1;
});

function seek(path: ReplayStep[]) {
  steps.value = path;
  failure.value = '';
}
watch(target, change => seek(change?.steps?.() ?? []), { immediate: true });

function advance(choice: ReplayStep) {
  if (!plan.value || run.value?.position.kind !== 'line') return;
  const next = advanceReplay(plan.value.scenes, run.value.position, choice ?? undefined);
  if (next.kind === 'invalid') failure.value = next.reason;
  else seek([...steps.value, choice]);
}
</script>

<style scoped>
.retest { margin-block: 12px; }
.links { margin-block: 12px; padding: 10px 12px; border: 1px solid var(--spark-border); border-radius: 8px; }
.links summary { cursor: pointer; font-weight: 600; }
.links dl { display: grid; grid-template-columns: minmax(0, 30%) 1fr; gap: 8px 12px; margin: 12px 0 0; overflow-wrap: anywhere; }
.links dt, .links small { opacity: .78; }
.links dd { min-width: 0; margin: 0; }
.links span, .links small { display: block; }
.recording { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 12px; }
select, button { max-width: 100%; color: inherit; font: inherit; background: var(--spark-panel-bg); border: 1px solid var(--spark-border); padding: 7px 10px; border-radius: 6px; }
select { width: 100%; }
button { cursor: pointer; overflow-wrap: anywhere; }
button:disabled { opacity: .45; cursor: default; }
.diff > * { display: block; padding: 6px 12px; }
del { background: #e957571c; }
ins { background: #20ad6e20; text-decoration: none; }
.stage { padding: 20px; background: #132e42; color: #f4fbff; border-radius: 8px; text-align: center; }
.stage p { font: 19px/1.7 Georgia, 'Songti SC', serif; }
.stage small { display: block; margin-bottom: 12px; color: #a6e6df; }
.stage button { background: transparent; border-color: #91b4c8; }
.buttons { display: flex; gap: 8px; justify-content: center; flex-wrap: wrap; margin-top: 10px; }
</style>
