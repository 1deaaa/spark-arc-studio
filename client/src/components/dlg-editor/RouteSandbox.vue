<template>
  <details>
    <summary>{{ t('routeReplay.shelf') }} · {{ variants.length }}</summary>
    <ui-space vertical>
      <ui-text depth="3">{{ t('routeReplay.shelfHint') }}</ui-text>
      <ui-input v-model:value="name" :maxlength="48" :placeholder="t('sandbox.name')" />
      <ui-button :disabled="!name.trim()" @click="save">{{ t('sandbox.save') }}</ui-button>
      <small v-if="shelfMessage" role="status">{{ t(shelfMessage) }}</small>
      <section v-for="variant in variants" :key="variant.name" class="saved-walk">
        <ui-space align="center">
          <ui-button size="small" @click="resume(variant)">{{ variant.name }} · #{{ variant.index + 1 }}</ui-button>
          <ui-button text :aria-expanded="selected===variant" @click="selected=selected===variant?null:variant">{{ t('routeReplay.compare') }}</ui-button>
          <ui-button text @click="remove(variant)">{{ t('routeKnowledge.remove') }}</ui-button>
        </ui-space>
        <div v-if="selected===variant" class="difference">
          <small>{{ t('routeReplay.pathOnly') }}</small>
          <strong>{{ t(diff?'routeReplay.'+diff.kind:'fogHarbor.stale') }}</strong>
          <template v-if="diff && diff.kind!=='same'">
            <span>{{ diff.at+1 }} · {{ diff.scene }}　{{ diff.text }}</span>
            <template v-if="diff.kind==='fork'">
              <div v-for="path in diff.paths" :key="path.key">
                <small>{{ t('routeReplay.'+path.key) }}　↳ {{ path.number }} · {{ path.choice }}</small>
                <span>{{ path.next ?? t('fogHarbor.end') }}</span>
              </div>
              <div v-if="diff.shared">
                <small>{{ t('routeReplay.shared') }} · {{ diff.shared.current+1 }} / {{ diff.shared.saved+1 }}</small>
                {{ diff.shared.text }}
              </div>
            </template>
            <ui-button size="small" @click="emit('preview',[...variant.steps],diff.at)">{{ t('routeReplay.peek') }}</ui-button>
          </template>
        </div>
      </section>
    </ui-space>
  </details>
  <details>
    <summary>{{ t('sandbox.title') }}</summary>
    <ui-space vertical>
      <ui-text depth="3">{{ t('sandbox.tip') }}</ui-text>
      <RouteOutcomes v-if="identity" :identity="identity" :revision="revision" :steps="steps"
        :values="values" :events="events" :played="played" @seek="at=>emit('seek',at)" />
      <RouteBag v-model:values="values" v-model:events="events" :played="played"
        :scenes="Array.isArray(store.scriptData) ? store.scriptData : []" :current="cursors[index]?.scene"/>
      <details>
        <summary>{{ t('stageBag.more') }}</summary>
        <label>{{ t('sandbox.values') }}
          <ui-input v-model:value="values" type="textarea" :rows="2" :maxlength="16384" placeholder='{"score": 1}' />
        </label>
        <label>{{ t('sandbox.events') }}
          <ui-input v-model:value="events" type="textarea" :rows="2" :maxlength="16512" placeholder="bell" />
        </label>
        <label>{{ t('sandbox.initialMarks') }}
          <ui-input v-model:value="played" type="textarea" :rows="1" :maxlength="16512" placeholder="intro.seen" />
        </label>
      </details>
      <ui-button :loading="busy" @click="simulate('preview')">{{ t('sandbox.run') }}</ui-button>
      <ui-text v-if="error" type="error">{{ t(error) }}</ui-text>
      <template v-if="frame">
        <ui-text :type="frame.status === 'ready' ? 'success' : 'warning'">
          {{ t(`sandbox.${frame.status}`) }} {{ frame.key }}
        </ui-text>
        <code v-if="frame.field">{{ frame.field }}</code>
        <ui-text v-if="frame.marked" type="success">{{ t('sandbox.marked') }} · {{ frame.marked }}</ui-text>
        <ui-button v-if="pause != null && pause !== index" size="small" @click="emit('seek', pause)">
          {{ t('sandbox.seek', { n: pause + 1 }) }}
        </ui-button>
        <div>{{ t('sandbox.used', { n: frame.consumed }) }}</div>
        <table v-if="rows.length">
          <thead>
            <tr><th>{{ t('sandbox.variable') }}</th><th>{{ t('sandbox.before') }}</th><th>{{ t('sandbox.after') }}</th></tr>
          </thead>
          <tbody>
            <tr v-for="row in rows" :key="row.key" :class="{ changed: row.changed }">
              <th scope="row">{{ row.key }}</th>
              <td>{{ row.before }}</td>
              <td><ui-text :type="row.changed ? 'success' : 'default'">{{ row.changed ? '→ ' : '' }}{{ row.after }}</ui-text></td>
            </tr>
          </tbody>
        </table>
      </template>
      <ui-text depth="3">{{ t('sandbox.debugHint') }}</ui-text>
      <ui-space>
        <ui-button v-if="currentAddress" size="small" :disabled="busy" @click="togglePoint">
          {{ points.includes(currentAddress) ? t('sandbox.removePoint') : t('sandbox.addPoint') }}
        </ui-button>
        <ui-button size="small" :disabled="busy || index >= steps.length" @click="simulate('step')">
          {{ t('sandbox.step') }}
        </ui-button>
        <ui-button size="small" :disabled="busy || index >= steps.length" @click="simulate('continue')">
          {{ t('sandbox.continue') }}
        </ui-button>
      </ui-space>
      <ui-select v-if="hits.length" :disabled="busy" :placeholder="t('sandbox.points', { n: hits.length })"
        :value="hits.includes(index) ? index : null" :options="hits.map(hit => ({ value: hit, label: '● #' + (hit + 1) }))"
        @update:value="emit('seek', $event)" />
      <RouteChecks v-if="identity" :line="line" :identity="identity" :revision="revision" :steps="steps" :values="values"
        :events="events" :played="played" @preview="(path, at) => emit('preview', path, at)" @seek="emit('seek', $event)" />
    </ui-space>
  </details>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiButton, UiInput, UiSelect, UiSpace, UiText } from '@/components/controls';
import RouteBag from './RouteBag.vue';
import RouteOutcomes from './RouteOutcomes.vue';
import RouteChecks from './RouteChecks.vue';
import { useSceneStore } from '../stores/sceneStore';
import { addressOf, requestReplay, sandboxInputs, type SandboxFrame } from '@/services/routeKnowledge';
import { buildCreativeCacheKey, loadCreativeCache, saveCreativeCache } from '@/utils/creativeLocalCache';
import { restoreReplay, type ReplayRecord, type ReplayCursor, type ReplayStep } from '@/services/arcReplay';
import {compareWalks} from '@/services/routeComparison';

const props = defineProps<{ line?:string; revision: string; steps: ReplayStep[]; index: number; cursors: ReplayCursor[] }>();
const emit = defineEmits<{ seek: [step: number]; preview: [steps: ReplayStep[], at: number]; resume: [steps: ReplayStep[], index: number] }>();
const { t } = useI18n();
const store = useSceneStore();
const values = ref('');
const events = ref('');
const played = ref('');
const busy = ref(false);
const error = ref('');
const frame = ref<SandboxFrame | null>(null);
const pause = ref<number | null>(null);
let controller: AbortController | undefined;

const rows = computed(() => {
  if (!frame.value) return [];
  const { before, after, key, status } = frame.value;
  const keys = new Set([...Object.keys(before), ...Object.keys(after)]);
  if (status === 'missing') keys.add(key);
  function display(values: SandboxFrame['before'], k: string) {
    return Object.prototype.hasOwnProperty.call(values, k) ? JSON.stringify(values[k]) : t('sandbox.unset');
  }
  return [...keys].map(k => {
    const left = display(before, k);
    const right = display(after, k);
    return { key: k, before: left, after: right, changed: left !== right };
  });
});

const points = ref<string[]>([]);
const addresses = computed(() => props.cursors.map(cursor => addressOf(cursor).join('.')));
const currentAddress = computed(() => addresses.value[props.index]);
const hits = computed(() => {
  const marked = new Set(points.value);
  return addresses.value.flatMap((address, index) => marked.has(address) ? [index] : []);
});

function togglePoint() {
  const address = currentAddress.value;
  if (!address) return;
  points.value = points.value.includes(address) ? points.value.filter(item => item !== address) : [...points.value, address];
}

type Variant = ReplayRecord & { name: string; index: number; values: string; events: string; played?: string; points?: string[] };
const name = ref('');
const shelfMessage = ref('');
watch(name,()=>{shelfMessage.value='';},{flush:'sync'});
const identity = store._currentStoryIdentity()!;
const key = buildCreativeCacheKey('route-sandbox', encodeURIComponent(identity.key), props.revision);
function readVariants() {
  const saved = loadCreativeCache<Variant[]>(key);
  return Array.isArray(saved) ? saved.filter(v => v && typeof v.name === 'string' &&
    typeof v.values === 'string' && typeof v.events === 'string' &&
    v.revision === props.revision && Array.isArray(v.steps) && Number.isSafeInteger(v.index) &&
    v.index >= 0 && v.index <= v.steps.length) : [];
}
const variants = ref(readVariants());
const selected=ref<Variant|null>(null);
const diff=computed(()=>selected.value && Array.isArray(store.scriptData)
  ? compareWalks(store.scriptData,props.steps,selected.value.steps):null);
watch([variants,()=>props.steps],()=>{selected.value=null;});

function update(next: Variant[]) {
  if (!saveCreativeCache(key, next)) {
    shelfMessage.value = 'fogHarbor.unavailable';
    return false;
  }
  variants.value = next;
  shelfMessage.value = '';
  return true;
}

function save() {
  if (!name.value.trim()) return;
  const saved = readVariants();
  if (saved.length >= 12 || saved.some(v => v.name === name.value.trim())) {
    shelfMessage.value = 'sandbox.duplicate';
    return;
  }
  if (update([...saved, {
    format: 'sparkarc.route.v1', name: name.value.trim(), revision: props.revision, steps: [...props.steps],
    index: props.index, values: values.value, events: events.value, played: played.value,
    points: [...points.value],
  }])) {
    name.value = '';
    shelfMessage.value = 'routeReplay.saved';
  }
}

function remove(variant: Variant) {
  update(readVariants().filter(v => JSON.stringify(v) !== JSON.stringify(variant)));
}

function resume(variant: Variant) {
  if (!Array.isArray(store.scriptData)) return;
  const steps = restoreReplay(store.scriptData, props.revision, variant);
  if (!steps) {
    shelfMessage.value = 'fogHarbor.stale';
    return;
  }
  shelfMessage.value = '';
  invalidate();
  values.value = variant.values;
  events.value = variant.events;
  played.value = typeof variant.played === 'string' ? variant.played : '';
  points.value = Array.isArray(variant.points) ? variant.points.filter(item => typeof item === 'string') : [];
  emit('resume', steps, variant.index);
}

function invalidate() {
  controller?.abort();
  busy.value = false;
  error.value = '';
  frame.value = null;
  pause.value = null;
}

watch([values, events, played, () => props.steps, () => props.revision], invalidate);
let simulatedIndex: number | null = null;
watch(() => props.index, index => {
  if (index !== simulatedIndex) invalidate();
  simulatedIndex = null;
});
onBeforeUnmount(invalidate);

async function simulate(mode: 'preview' | 'step' | 'continue') {
  invalidate();
  // 断点停在台词出口之前，不提前提交该台词的离场效果。
  const target = mode === 'step' ? props.index + 1 :
    mode === 'continue' ? hits.value.find(hit => hit > props.index) ?? props.steps.length : props.index;
  const at = Math.min(target, props.cursors.length - 1);
  if (!identity || at < 0) return;
  controller = new AbortController();
  const { signal } = controller;
  busy.value = true;
  try {
    const sandbox = sandboxInputs(values.value, events.value, played.value);
    const result = await requestReplay(identity.projectName, identity.filePath, {
      format: 'sparkarc.route.v1', revision: props.revision,
      steps: props.steps.slice(0, mode === 'preview' ? at + 1 : target), sandbox,
    }, at, 1, signal);
    if (signal.aborted) return;
    const stop = result.stops[0];
    if (result.revision !== props.revision || result.state === 'invalid' || result.state === 'stale' ||
      (result.pause && (result.paused_at == null || !Number.isInteger(result.paused_at) ||
        result.paused_at < 0 || result.paused_at > at)) ||
      (!result.pause && (!stop?.sandbox || stop.step !== at ||
        JSON.stringify(stop.address) !== JSON.stringify(addressOf(props.cursors[at]))))) {
      error.value = 'routeKnowledge.mismatch';
      return;
    }
    pause.value = result.paused_at ?? null;
    frame.value = result.pause ?? stop.sandbox ?? null;
    const destination = pause.value ?? target;
    if (mode !== 'preview' && destination !== props.index) {
      simulatedIndex = destination;
      emit('seek', destination);
    }
  } catch {
    if (!signal.aborted) error.value = 'sandbox.error';
  } finally {
    if (!signal.aborted) busy.value = false;
  }
}
</script>

<style scoped>
.saved-walk {border-top:1px dashed var(--spark-revision-rule);padding-top:6px}
.difference {display:grid;gap:8px;padding:12px;background:linear-gradient(110deg,var(--spark-revision-wash),transparent)}
.difference small {display:block;color:var(--spark-text-muted)}
.difference strong {color:var(--action-ink)}
summary { cursor: pointer; padding-block: 8px; }
table { width: 100%; table-layout: fixed; border-collapse: collapse; text-align: left; }
th, td { padding: 5px 6px; overflow-wrap: anywhere; border-bottom: 1px solid #8883; }
td, code { font-family: ui-monospace, monospace; font-variant-numeric: tabular-nums; }
.changed { background: var(--spark-revision-wash); }
</style>
