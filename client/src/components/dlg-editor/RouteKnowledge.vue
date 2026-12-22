<template>
  <details>
    <summary>{{ t('routeKnowledge.title') }} · {{ notes.length }}</summary>
    <n-space vertical>
      <n-text depth="3">{{ t('routeKnowledge.local') }}</n-text>
      <n-text v-if="!stored" type="warning">{{ t('fogHarbor.unavailable') }}</n-text>
      <template v-if="cursor">
        <n-input v-model:value="character" :placeholder="t('routeKnowledge.character')" :maxlength="64" />
        <n-input v-model:value="fact" :placeholder="t('routeKnowledge.fact')" :maxlength="128" />
        <n-select v-model:value="kind" :options="options" />
        <n-input v-model:value="basis" :placeholder="t('routeKnowledge.basis')" :maxlength="512" />
        <n-button :disabled="!character.trim() || !fact.trim() || (kind === 'exception' && !basis.trim())"
          @click="add">{{ t('routeKnowledge.add') }}</n-button>
        <div v-for="note in here" :key="noteKey(note)">
          {{ note.character }} · {{ note.fact }} · {{ t(`routeKnowledge.${note.kind}`) }} {{ note.basis }}
          <n-button size="tiny" @click="change(notes.filter(item => item !== note))">{{ t('routeKnowledge.remove') }}</n-button>
        </div>
      </template>
      <n-button :loading="busy" :disabled="!notes.length" @click="check(0)">{{ t('routeKnowledge.run') }}</n-button>
      <n-text v-if="error" type="error">{{ t(error) }}</n-text>
      <template v-if="page">
        <n-text>{{ t('routeKnowledge.summary', { conflicts: page.conflicts, unknowns: page.unknowns }) }}</n-text>
        <n-text v-if="!findings.length" depth="3">{{ t('routeKnowledge.none') }}</n-text>
        <div v-for="{ step, item } in findings" :key="JSON.stringify([step, item.character, item.fact])">
          <n-button text @click="emit('seek', step)">#{{ step + 1 }} · {{ item.character }} · {{ item.fact }}</n-button>
          <n-text :type="item.result === 'conflict' ? 'error' : 'default'">
            {{ t(`routeKnowledge.result_${item.result}`) }} {{ item.exception }}
          </n-text>
          <div v-if="item.evidence_step !== null">
            <n-button size="tiny" @click="emit('seek', item.evidence_step)">
              {{ t('routeKnowledge.source') }} #{{ item.evidence_step + 1 }}
            </n-button> {{ item.basis }}
          </div>
          <p v-if="item.result === 'conflict'">{{ t('routeKnowledge.fix') }}</p>
        </div>
        <n-button v-if="page.next_offset !== null" :loading="busy" @click="check(page.next_offset)">
          {{ t('routeKnowledge.next') }}
        </n-button>
      </template>
    </n-space>
  </details>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { NButton, NInput, NSelect, NSpace, NText } from 'naive-ui';
import { useSceneStore } from '../stores/sceneStore';
import type { ReplayCursor, ReplayStep } from '@/services/arcReplay';
import { addressOf, diagnoseKnowledge, kinds, noteKey, type KnowledgeNote, type KnowledgePage } from '@/services/routeKnowledge';
import { buildCreativeCacheKey, loadCreativeCache, saveCreativeCache } from '@/utils/creativeLocalCache';

const props = defineProps<{ revision: string; steps: ReplayStep[]; index: number; cursors: ReplayCursor[] }>();
const emit = defineEmits<{ seek: [step: number] }>();
const { t } = useI18n();
const store = useSceneStore();
const identity = store._currentStoryIdentity()!;
const key = buildCreativeCacheKey('route-notes', encodeURIComponent(identity.key), props.revision);
const stored = ref(true);
const saved = loadCreativeCache<KnowledgeNote[]>(key);
const notes = ref<KnowledgeNote[]>(Array.isArray(saved) ? saved.filter(note =>
  note && kinds.includes(note.kind) && Array.isArray(note.address) && typeof note.character === 'string' &&
  typeof note.fact === 'string' && typeof note.basis === 'string') : []);
const character = ref('');
const fact = ref('');
const basis = ref('');
const kind = ref<KnowledgeNote['kind']>('requires');
const options = computed(() => kinds.map(value => ({ value, label: t(`routeKnowledge.${value}`) })));
const cursor = computed(() => props.cursors[props.index]);
const here = computed(() => {
  if (!cursor.value) return [];
  const address = JSON.stringify(addressOf(cursor.value));
  return notes.value.filter(note => JSON.stringify(note.address) === address &&
    (!note.prefix || JSON.stringify(note.prefix) === JSON.stringify(props.steps.slice(0, props.index))));
});
const error = ref('');
const busy = ref(false);
const page = ref<KnowledgePage | null>(null);
const findings = computed(() => page.value?.stops.flatMap(stop =>
  stop.observations.map(item => ({ step: stop.step, item }))) ?? []);
let controller: AbortController | undefined;

function invalidate() {
  controller?.abort();
  page.value = null;
  error.value = '';
  busy.value = false;
}
watch(() => props.steps, invalidate);
watch(() => props.index, () => { basis.value = ''; });
onBeforeUnmount(invalidate);

function change(next: KnowledgeNote[]) {
  invalidate();
  if (next.length > 128) {
    error.value = 'routeKnowledge.limit';
    return;
  }
  notes.value = next;
  stored.value = saveCreativeCache(key, next);
}

function add() {
  if (!cursor.value) return;
  const note: KnowledgeNote = {
    character: character.value.trim(), fact: fact.value.trim(), basis: basis.value.trim(),
    kind: kind.value, address: addressOf(cursor.value),
  };
  if (note.kind === 'exception') note.prefix = props.steps.slice(0, props.index);
  const retained = notes.value.filter(item => noteKey(item) !== noteKey(note));
  if (note.address.length > 128 || (note.kind === 'requires' && retained.filter(item =>
    item.kind === 'requires' && JSON.stringify(item.address) === JSON.stringify(note.address)).length >= 8)) {
    error.value = 'routeKnowledge.limit';
    return;
  }
  change([...retained, note]);
}

async function check(offset: number) {
  invalidate();
  controller = new AbortController();
  const { signal } = controller;
  busy.value = true;
  try {
    const report = await diagnoseKnowledge(identity.projectName, identity.filePath, {
      format: 'sparkarc.route.v1', revision: props.revision, steps: props.steps,
    }, notes.value, offset, signal);
    if (signal.aborted) return;
    if (report.revision !== props.revision || report.state === 'invalid' || report.state === 'stale' ||
        report.stops.some(stop => !props.cursors[stop.step] ||
          JSON.stringify(stop.address) !== JSON.stringify(addressOf(props.cursors[stop.step])))) {
      error.value = 'routeKnowledge.mismatch';
    } else {
      page.value = report;
    }
  } catch {
    if (!signal.aborted) error.value = 'routeKnowledge.error';
  } finally {
    if (!signal.aborted) busy.value = false;
  }
}
</script>

<style scoped>
summary { cursor: pointer; padding-block: 8px; }
p { margin: 4px 0; }
</style>
