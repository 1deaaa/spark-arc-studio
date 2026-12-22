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
      <p v-if="!target.steps" role="alert">{{ t(plan.limited ? 'reviewDesk.routeLimit' :
        plan.broken ? 'reviewDesk.routeBroken' : 'reviewDesk.unreachable') }}</p>
      <template v-else-if="run">
        <div class="stage">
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
import { advanceReplay, followReplay, maxReplaySteps, type ReplayStep } from '@/services/arcReplay';
import { planChangeReplay } from '@/services/changeReplay';
import type { ChangeItem, Comparison } from '@/services/changes';

const props = defineProps<{ comparison: Comparison; impact: NonNullable<ChangeItem['impact']> }>();
const { t } = useI18n();
const plan = computed(() => planChangeReplay(props.comparison, props.impact.dialogues));
const selected = ref(0);
const target = computed(() => plan.value?.changes[selected.value]);
const steps = ref<ReplayStep[]>([]);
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
