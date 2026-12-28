<template>
  <details>
    <summary>{{ t('routeChecks.title') }} · {{ checks.length }}</summary>
    <ui-space vertical>
      <ui-text depth="3">{{ t('routeChecks.hint') }}</ui-text>
      <ui-select v-model:value="kind" :options="kinds.map(value => ({ label: t(`routeChecks.${value}`), value }))" />
      <ui-text v-if="kind === 'present'" depth="3">{{ t('routeChecks.presence') }}</ui-text>
      <ui-text v-if="kind==='requires_item'" depth="3">{{ t('storyProof.when') }}</ui-text>
      <ui-input v-model:value="target" :maxlength="kind === 'present' ? 120 : 128" :placeholder="kind==='requires_item' ? t('storyProof.phrase') : t('routeChecks.'+kind)" />
      <ui-button text v-if="line && (kind==='contains' || kind==='excludes' || kind==='requires_item')"
        @click="target=[...line.trim()].slice(0,128).join('').trim()">{{ t('stageBag.use') }}</ui-button>
      <ui-input v-if="kind==='requires_item'" v-model:value="item" :maxlength="128" :placeholder="t('storyProof.item')" />
      <ui-input v-if="needsValue" v-model:value="expected" :placeholder="t('routeChecks.value')" />
      <ui-space>
        <ui-button :disabled="!target.trim() || (kind==='requires_item' && !item.trim()) || checks.length >= 32" @click="add">{{ t('routeChecks.add') }}</ui-button>
        <ui-button type="primary" :loading="busy" :disabled="!checks.length" @click="run">{{ t('routeChecks.run') }}</ui-button>
      </ui-space>
      <ui-text v-if="error" type="warning">{{ t(error) }}</ui-text>
      <ui-button v-if="pause != null" @click="emit('seek', pause)">{{ t('sandbox.seek', { n: pause + 1 }) }}</ui-button>
      <ui-space v-if="results.length" align="center">
        <ui-text :type="failed.length ? 'error' : 'success'">
          {{ t('routeChecks.passed') }} {{ results.length - failed.length }} / {{ checks.length }}
        </ui-text>
        <ui-button v-if="first != null" size="small" @click="emit('seek', first)">
          {{ t('routeChecks.first') }} #{{ first + 1 }}
        </ui-button>
      </ui-space>
      <ui-space v-for="(check, i) in checks" :key="i" align="center">
        <ui-text>{{ t(`routeChecks.${check.kind}`) }} · {{ check.key }}
          {{ check.kind==='requires_item' ? ' · '+check.value : check.value === undefined ? '' : '= ' + JSON.stringify(check.value) }}
        </ui-text>
        <ui-button v-if="results[i]" text :type="results[i].passed ? 'success' : 'error'"
          :disabled="results[i].step == null" @click="jump(results[i])">
          {{ results[i].passed ? '✓' : '✗' }} {{ JSON.stringify(results[i].actual) }}
          {{ results[i].step == null ? '' : '#' + (Number(results[i].step) + 1) }}
        </ui-button>
        <ui-button text @click="save(checks.filter((_, j) => j !== i))">{{ t('routeKnowledge.remove') }}</ui-button>
      </ui-space>
      <RouteSurvey :identity="identity" :revision="revision" :values="values" :events="events" :played="played"
        :checks="checks" @preview="(steps, at) => emit('preview', steps, at)" />
    </ui-space>
  </details>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiButton, UiInput, UiSelect, UiSpace, UiText } from '@/components/controls';
import { buildCreativeCacheKey, loadCreativeCache, saveCreativeCache } from '@/utils/creativeLocalCache';
import { requestReplay, sandboxInputs, type RouteCheck, type RouteVerdict } from '@/services/routeKnowledge';
import RouteSurvey from './RouteSurvey.vue';
import type { ReplayStep } from '@/services/arcReplay';

const props = defineProps<{
  identity: { key: string; projectName: string; filePath: string };
  line?:string; revision: string; steps: ReplayStep[]; values: string; events: string; played: string;
}>();
const emit = defineEmits<{ seek: [step: number]; preview: [steps: ReplayStep[], at: number] }>();
const { t } = useI18n();
const kinds: RouteCheck['kind'][] = ['contains', 'excludes', 'requires_item', 'speaker', 'present', 'ending', 'events', 'variable', 'delta'];
const kind = ref<RouteCheck['kind']>('contains');
const target = ref('');
const expected = ref('');
const item = ref('');
const needsValue = computed(() => ['events', 'variable', 'delta'].includes(kind.value));
const cacheKey = buildCreativeCacheKey('route-checks', encodeURIComponent(props.identity.key));
const saved = loadCreativeCache<RouteCheck[]>(cacheKey);
const checks = ref(Array.isArray(saved) ? saved.filter(c => c && kinds.includes(c.kind) && typeof c.key === 'string').slice(0, 32) : []);
const results = ref<RouteVerdict[]>([]);
const failed = computed(() => results.value.filter(v => !v.passed));
const first = computed(() => failed.value.flatMap(v => v.step == null ? [] : [v.step]).sort((a, b) => a - b)[0]);
const pause = ref<number | null>(null);
const error = ref('');
const busy = ref(false);
let controller: AbortController | undefined;

function jump(result: RouteVerdict) {
  if (result.step != null) emit('seek', result.step);
}

function reset() {
  controller?.abort();
  results.value = [];
  pause.value = null;
  busy.value = false;
  error.value = '';
}
watch(() => [props.revision, props.steps, props.values, props.played, props.events], reset, { deep: true });
onBeforeUnmount(reset);

function save(next: RouteCheck[]) {
  reset();
  if (!saveCreativeCache(cacheKey, next)) {
    error.value = 'fogHarbor.unavailable';
    return;
  }
  checks.value = next;
  target.value = expected.value = item.value = '';
}

function add() {
  const check: RouteCheck = { kind: kind.value, key: target.value.trim() };
  if (check.kind==='requires_item') check.value=item.value.trim();
  if (needsValue.value) {
    try {
      const value = JSON.parse(expected.value);
      const validNumber = Number.isInteger(value) && value >= -2147483648 && value <= 2147483647;
      if (!validNumber && !(check.kind === 'variable' && (value === null || typeof value === 'boolean' ||
        (typeof value === 'string' && value.length <= 256)))) throw new Error();
      if (check.kind === 'events' && value < 0) throw new Error();
      check.value = value;
    } catch {
      error.value = 'routeChecks.value';
      return;
    }
  }
  save([...checks.value, check]);
}

async function run() {
  reset();
  controller = new AbortController();
  const { signal } = controller;
  busy.value = true;
  try {
    const report = await requestReplay(props.identity.projectName, props.identity.filePath, {
      format: 'sparkarc.route.v1', revision: props.revision, steps: props.steps, checks: checks.value,
      sandbox: sandboxInputs(props.values, props.events, props.played),
    }, 0, 1, signal);
    if (signal.aborted) return;
    if (report.revision !== props.revision || report.state === 'invalid' || report.state === 'stale') {
      error.value = 'routeKnowledge.mismatch';
    } else if (report.pause) {
      pause.value = report.paused_at ?? null;
      error.value = 'sandbox.' + report.pause.status;
    } else if (report.verdicts?.length === checks.value.length) {
      results.value = report.verdicts;
    } else error.value = 'routeKnowledge.mismatch';
  } catch {
    if (!signal.aborted) error.value = 'sandbox.error';
  } finally {
    if (!signal.aborted) busy.value = false;
  }
}
</script>
