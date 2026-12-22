<template>
  <details>
    <summary>{{ t('sandbox.title') }}</summary>
    <n-space vertical>
      <n-text depth="3">{{ t('sandbox.tip') }}</n-text>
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
import type { ReplayCursor, ReplayStep } from '@/services/arcReplay';

const props = defineProps<{ revision: string; steps: ReplayStep[]; index: number; cursors: ReplayCursor[] }>();
const emit = defineEmits<{ seek: [step: number] }>();
const { t } = useI18n();
const store = useSceneStore();
const values = ref('');
const events = ref('');
const busy = ref(false);
const error = ref('');
const frame = ref<SandboxFrame | null>(null);
const pause = ref<number | null>(null);
let controller: AbortController | undefined;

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
  const identity = store._currentStoryIdentity();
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
