<template>
  <ui-space vertical>
    <strong>{{ t('survey.title') }}</strong>
    <ui-text depth="3">{{ t('survey.hint') }}</ui-text>
    <ui-select v-model:value="mode" :options="modes.map(value => ({ value, label: value==='players' ? t('paperPlay.title') : t('survey.'+value) }))" />
    <small v-if="mode==='players'">{{ t('paperPlay.hint') }}</small>
    <label v-if="needsSeed">{{ t('survey.seed') }}
      <ui-input-number v-model:value="seed" :min="0" :max="2147483647" :precision="0" />
    </label>
    <ui-button v-if="mode!=='players' || !survey" secondary type="primary" :loading="busy" :disabled="seed == null && needsSeed" @click="run">
      {{ t(mode==='players' ? 'paperPlay.start' : 'survey.run') }}
    </ui-button>
    <ui-text v-if="error" type="error">{{ t(error) }}</ui-text>
    <RoutePlayers v-if="mode==='players' && survey?.junctions?.length" :survey="survey" v-model="signals"
      :busy="busy" :dirty="dirty" @run="run" />
    <template v-if="survey && !dirty">
      <section v-if="survey.evidence" class="evidence">
        <strong>{{ t(survey.evidence.witnesses.length ? 'storyProof.found' : 'storyProof.clear') }}</strong>
        <small>{{ t(survey.evidence.complete ? 'storyProof.full' : 'storyProof.partial') }}</small>
        <article v-for="hit in survey.evidence.witnesses" :key="hit.check">
          <small>{{ hit.scene }}
            <template v-if="checks[hit.check].kind==='requires_item'">
              · {{ hit.quantity==null ? t('storyProof.unknown',{item:checks[hit.check].value})
                : checks[hit.check].value+' × '+hit.quantity }}
            </template>
          </small>
          <p><template v-for="(part,i) in hit.excerpt.split(checks[hit.check].key)" :key="i"><mark v-if="i">{{ checks[hit.check].key }}</mark>{{ part }}</template></p>
          <ui-button text @click="emit('preview',survey.trials[hit.trial].steps.slice(0,hit.step+1),hit.step)">
            {{ t('storyProof.jump',{n:hit.step+1}) }} ↗
          </ui-button>
        </article>
      </section>
      <ui-space>
        <ui-tag v-for="(counts, area) in survey.coverage" :key="area" :bordered="false"
          :type="counts[0] < counts[1] ? 'warning' : counts[1] ? 'success' : 'default'">
          {{ t(`survey.${area}`) }} {{ counts.join(' / ') }}
        </ui-tag>
      </ui-space>
      <ui-text v-if="survey.limited" type="warning">{{ t('survey.budget') }}</ui-text>
      <ui-text v-if="survey.unvisited.length" depth="3">
        {{ t('survey.missed') }} · {{ survey.unvisited.join(' / ') }}
      </ui-text>
      <div v-for="(trial, i) in survey.trials" :key="i" :class="{ player: trial.profile }">
        <ui-space align="center">
        <ui-button size="small" :disabled="trial.reason === 'invalid' && !trial.steps.length"
          @click="emit('preview', trial.steps, trial.focus)">
          {{ trial.profile ? t('paperPlay.'+trial.profile) : t('survey.play')+' '+(i+1) }} · #{{ trial.focus + 1 }}
        </ui-button>
        <ui-text :type="trial.failed.length ? 'error' : trial.reason === 'end' ? 'success' : 'warning'">
          {{ trial.scene }} · {{ reason(trial.reason) }} {{ trial.detail }}
        </ui-text>
        <ui-text v-for="id in trial.failed" :key="id" type="error">
          ✗ {{ t(`routeChecks.${checks[id].kind}`) }} · {{ checks[id].key }}
        </ui-text>
        </ui-space>
        <p v-if="trial.last_text">{{ trial.last_text }}</p>
        <details v-if="trial.profile && trial.decisions?.length && survey.junctions">
          <summary>{{ t('paperPlay.'+trial.profile+'Rule') }}</summary>
          <button class="decision" v-for="choice in trial.decisions" :key="choice.step"
            @click="emit('preview',trial.steps,choice.step)">
            <small>#{{ choice.step+1 }}　{{ survey.junctions[choice.point].prompt }}</small>
            <span>↳ {{ survey.junctions[choice.point].options[choice.option] }}</span>
            <small v-if="choice.tied">{{ t('paperPlay.tied') }}</small>
          </button>
        </details>
      </div>
    </template>
  </ui-space>
</template>

<script setup lang="ts">
import { computed, ref, watch, onBeforeUnmount } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiButton, UiInputNumber, UiSelect, UiSpace, UiTag, UiText } from '@/components/controls';
import RoutePlayers from './RoutePlayers.vue';
import { requestReplay, sandboxInputs, type ChoiceSignal, type Exploration, type RouteCheck, type Survey } from '@/services/routeKnowledge';
import type { ReplayStep } from '@/services/arcReplay';

const props = defineProps<{
  identity: { projectName: string; filePath: string };
  revision: string; checks: RouteCheck[]; values: string; events: string; played: string;
}>();
const emit = defineEmits<{ preview: [steps: ReplayStep[], at: number] }>();
const { t } = useI18n();
const modes: Exploration['mode'][] = ['unseen', 'players', 'search', 'sample'];
const mode = ref<Exploration['mode']>('unseen');
const seed = ref<number | null>(1);
const needsSeed = computed(()=>mode.value==='unseen' || mode.value==='sample');
const signals = ref<ChoiceSignal[]>([]);
const dirty = computed(()=>mode.value==='players' && JSON.stringify(signals.value)!==JSON.stringify(survey.value?.config.signals ?? []));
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
watch([()=>props.identity.projectName,()=>props.identity.filePath,()=>props.revision],()=>{ signals.value=[]; });
onBeforeUnmount(reset);

async function run() {
  if (busy.value) return;
  if (mode.value!=='players') reset();
  else error.value='';
  controller = new AbortController();
  const { signal } = controller;
  busy.value = true;
  try {
    const report = await requestReplay(props.identity.projectName, props.identity.filePath, {
      format: 'sparkarc.route.v1', revision: props.revision, steps: [], checks: props.checks,
      explore: mode.value==='players' ? {mode:'players',seed:1,signals:signals.value} : { mode: mode.value, seed: seed.value ?? 1 },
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

<style scoped>
.evidence {padding:12px 14px;line-height:1.7;overflow-wrap:anywhere;background:linear-gradient(104deg,var(--spark-revision-wash),transparent)}
.evidence small {display:block;color:var(--spark-text-muted)}
.evidence article {border-top:1px solid var(--spark-revision-rule);padding-block:7px;margin-top:8px}
.evidence p {margin:3px 0}
.evidence mark {color:var(--spark-revision-mark);background:linear-gradient(transparent 57%,var(--spark-revision-wash) 57%);font-weight:600}
.player { border-top:1px solid var(--spark-revision-rule); padding:10px 0; overflow-wrap:anywhere; }
.player p { margin:6px 0; line-height:1.7; }
summary,small { color:var(--spark-text-muted); }
summary { cursor:pointer; padding:6px 0; }
.decision { display:grid; gap:4px; width:100%; margin:6px 0; font:inherit; text-align:start; padding:8px; border:0; color:inherit; background:linear-gradient(110deg,var(--spark-revision-wash),transparent); cursor:pointer; }
.decision:hover,.decision:focus-visible { color:var(--spark-revision-mark); }
</style>
