<template>
  <details>
    <summary>{{ t('sandbox.title') }}</summary>
    <n-space vertical>
      <n-text depth="3">{{ t('sandbox.tip') }}</n-text>
      <n-space v-for="variant in variants" :key="variant.name" align="center">
        <n-button size="small" @click="resume(variant)">{{ variant.name }} · #{{ variant.index + 1 }}</n-button>
        <n-button text @click="remove(variant)">{{ t('routeKnowledge.remove') }}</n-button>
      </n-space>
      <label>{{ t('sandbox.values') }}
        <n-input v-model:value="values" type="textarea" :rows="2" :maxlength="16384" placeholder='{"score": 1}' />
      </label>
      <label>{{ t('sandbox.events') }}
        <n-input v-model:value="events" type="textarea" :rows="2" :maxlength="16512" placeholder="bell" />
      </label>
      <n-button :loading="busy" @click="simulate">{{ t('sandbox.run') }}</n-button>
      <n-text v-if="error" type="error">{{ t(error) }}</n-text>
      <template v-if="frame">
        <n-text :type="frame.status === 'ready' ? 'success' : 'warning'">
          {{ t(`sandbox.${frame.status}`) }} {{ frame.key }}
        </n-text>
        <n-button v-if="pause != null && pause !== index" size="small" @click="emit('seek', pause)">
          {{ t('sandbox.seek', { n: pause + 1 }) }}
        </n-button>
        <div>{{ t('sandbox.used', { n: frame.consumed }) }}</div>
        <pre>{{ JSON.stringify(frame.before) }} → {{ JSON.stringify(frame.after) }}</pre>
        <n-input v-model:value="name" :maxlength="48" :placeholder="t('sandbox.name')" />
        <n-button :disabled="!name.trim()" @click="save">{{ t('sandbox.save') }}</n-button>
      </template>
    </n-space>
  </details>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { NButton, NInput, NSpace, NText } from 'naive-ui';
import { useSceneStore } from '../stores/sceneStore';
import { addressOf, requestReplay, type SandboxFrame } from '@/services/routeKnowledge';
import { buildCreativeCacheKey, loadCreativeCache, saveCreativeCache } from '@/utils/creativeLocalCache';
import { restoreReplay, type ReplayRecord, type ReplayCursor, type ReplayStep } from '@/services/arcReplay';

const props = defineProps<{ revision: string; steps: ReplayStep[]; index: number; cursors: ReplayCursor[] }>();
const emit = defineEmits<{ seek: [step: number]; resume: [steps: ReplayStep[], index: number] }>();
const { t } = useI18n();
const store = useSceneStore();
const values = ref('');
const events = ref('');
const busy = ref(false);
const error = ref('');
const frame = ref<SandboxFrame | null>(null);
const pause = ref<number | null>(null);
let controller: AbortController | undefined;

type Variant = ReplayRecord & { name: string; index: number; values: string; events: string };
const name = ref('');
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

function update(next: Variant[]) {
  if (!saveCreativeCache(key, next)) {
    error.value = 'fogHarbor.unavailable';
    return;
  }
  variants.value = next;
  error.value = name.value = '';
}

function save() {
  if (!frame.value || !name.value.trim()) return;
  const saved = readVariants();
  if (saved.length >= 12 || saved.some(v => v.name === name.value.trim())) {
    error.value = 'sandbox.duplicate';
    return;
  }
  update([...saved, {
    format: 'sparkarc.route.v1', name: name.value.trim(), revision: props.revision, steps: [...props.steps],
    index: props.index, values: values.value, events: events.value,
  }]);
}

function remove(variant: Variant) {
  update(readVariants().filter(v => JSON.stringify(v) !== JSON.stringify(variant)));
}

function resume(variant: Variant) {
  if (!Array.isArray(store.scriptData)) return;
  const steps = restoreReplay(store.scriptData, props.revision, variant);
  if (!steps) {
    error.value = 'fogHarbor.stale';
    return;
  }
  invalidate();
  values.value = variant.values;
  events.value = variant.events;
  emit('resume', steps, variant.index);
}

function invalidate() {
  controller?.abort();
  busy.value = false;
  error.value = '';
  frame.value = null;
  pause.value = null;
}

watch([values, events, () => props.index, () => props.steps, () => props.revision], invalidate);
onBeforeUnmount(invalidate);

async function simulate() {
  invalidate();
  const at = Math.min(props.index, props.cursors.length - 1);
  if (!identity || at < 0) return;
  controller = new AbortController();
  const { signal } = controller;
  busy.value = true;
  try {
    const sandbox = {
      variables: JSON.parse(values.value.trim() || '{}'),
      events: events.value.split('\n').map(item => item.trim()).filter(Boolean),
    };
    const result = await requestReplay(identity.projectName, identity.filePath, {
      format: 'sparkarc.route.v1', revision: props.revision, steps: props.steps.slice(0, at + 1), sandbox,
    }, at, 1, signal);
    if (signal.aborted) return;
    const stop = result.stops[0];
    if (result.revision !== props.revision || result.state === 'invalid' || result.state === 'stale' ||
      (!result.pause && (!stop?.sandbox || stop.step !== at ||
        JSON.stringify(stop.address) !== JSON.stringify(addressOf(props.cursors[at]))))) {
      error.value = 'routeKnowledge.mismatch';
      return;
    }
    pause.value = result.paused_at ?? null;
    frame.value = result.pause ?? stop.sandbox ?? null;
  } catch {
    if (!signal.aborted) error.value = 'sandbox.error';
  } finally {
    if (!signal.aborted) busy.value = false;
  }
}
</script>

<style scoped>
summary { cursor: pointer; padding-block: 8px; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; }
</style>
