<template>
  <ui-button v-if="scenes.length" size="small" secondary @click="open">{{ t('routeReplay.title') }}</ui-button>
  <ui-modal v-model:show="visible" :auto-focus="false">
    <ui-card v-if="run" class="replay" role="dialog" aria-modal="true" :title="t('routeReplay.title')" closable @close="visible = false">
      <ui-text v-if="notice" type="warning">{{ t(notice) }}</ui-text>
      <ui-button v-if="prior && !editing && !original" size="small" @click="retest">{{ t('routeReplay.retest') }}</ui-button>
      <ui-text v-if="refreshing" role="status">{{ t('routeReplay.refreshing') }}</ui-text>
      <template v-else-if="editing && current && identity">
        <ui-text depth="3">{{ current.node.speaker || current.node.chr }}</ui-text>
        <p>{{ current.node.txt }}</p>
        <RouteLineEdit :project="identity.projectName" :path="identity.filePath" :revision="revision"
          :suggestion="exerciseSuggestion(scenes[current.cursor.scene].scene, current)"
          :steps="steps.slice(0, index)" :current="current" @close="editing = false" @committed="replayCommit" />
      </template>
      <ui-space v-else vertical>
        <ui-button v-if="original" secondary @click="returnToRecording">{{ t('survey.back') }}</ui-button>
        <ui-select v-if="options.length" :value="index" :options="options" @update:value="seek" />
        <ui-space v-if="branchStack.length" align="center">
          <ui-text depth="3">{{ t('sandbox.path') }}</ui-text>
          <ui-button v-for="branch in branchStack" :key="branch.step" size="tiny" secondary @click="seek(branch.step)">
            #{{ branch.step + 1 }} · {{ branch.label }}
          </ui-button>
        </ui-space>
        <template v-if="current">
          <ui-text depth="3">{{ current.node.speaker || current.node.chr }}</ui-text>
          <p>{{ current.node.txt }}</p>
          <ui-text v-if="current.node.next">→ {{ current.node.next }}</ui-text>
          <div v-if="pending">{{ t('fogHarbor.wait') }} · {{ pending }}</div>
          <div v-if="details">{{ t('fogHarbor.simulated') }} · {{ details }}</div>
          <ui-text v-if="failure" type="error">{{ t(`routeReplay.${failure}`) }}</ui-text>
          <ui-space v-if="index < maxReplaySteps">
            <template v-if="current.node.opt?.length">
              <ui-button v-for="(option, i) in current.node.opt" :key="i" :type="steps[index] === i ? 'primary' : 'default'"
                @click="advance(i)">{{ option.optn }}</ui-button>
            </template>
            <ui-button v-else type="primary" @click="advance(null)">{{ t('fogHarbor.next') }}</ui-button>
          </ui-space>
          <ui-text v-else type="warning">{{ t('routeReplay.limit') }}</ui-text>
        </template>
        <ui-text v-else>{{ t('fogHarbor.end') }}</ui-text>
        <ui-space>
          <ui-button :disabled="previous < 0" @click="seek(previous)">{{ t('fogHarbor.previousChoice') }}</ui-button>
          <ui-button v-if="current && revision && identity && !prior && !original" @click="editing = true">{{ t('routeReplay.edit') }}</ui-button>
          <ui-button :disabled="!current" @click="visible = false">{{ t('routeReplay.locate') }}</ui-button>
          <ui-button @click="reset">{{ t('fogHarbor.restart') }}</ui-button>
        </ui-space>
        <template v-if="revision">
          <RouteSandbox :key="revision" @preview="preview" @resume="replace" :revision="revision" :steps="steps" :index="index" :cursors="run.history.map(h => h.position.cursor)" @seek="seek" />
          <RouteKnowledge :key="revision" :previous-version="previousVersion" :retested-from="retestedFrom" :trace="trace"
            :revision="revision" :steps="steps" :index="index" :cursors="run.history.map(h => h.position.cursor)" @seek="seek" />
          <ui-space>
            <ui-button @click="copy">{{ t('fogHarbor.copy') }}</ui-button>
            <ui-button @click="importing = !importing">{{ t('routeReplay.import') }}</ui-button>
          </ui-space>
          <template v-if="importing">
            <ui-input v-model:value="raw" type="textarea" :maxlength="65536" />
            <ui-button @click="restore(raw)">{{ t('fogHarbor.replay') }}</ui-button>
          </template>
        </template>
        <ui-text v-else depth="3">{{ t('routeReplay.local') }}</ui-text>
      </ui-space>
    </ui-card>
  </ui-modal>
</template>

<script setup lang="ts">
import { exerciseSuggestion } from '@/examples/fog-harbor/exercise';
import RouteLineEdit from './RouteLineEdit.vue';
import type { ChangeItem } from '@/services/changes';
import RouteSandbox from './RouteSandbox.vue';
import RouteKnowledge from './RouteKnowledge.vue';
import { computed, nextTick, onDeactivated, ref, watch } from 'vue';
import { UiButton, UiCard, UiInput, UiModal, UiSelect, UiSpace, UiText } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import { useSceneStore } from '../stores/sceneStore';
import { storyReplayKey, loadCreativeCache, saveCreativeCache } from '@/utils/creativeLocalCache';
import { advanceReplay, inspectReplay, maxReplaySteps, replayIndex, replayTrace, restoreReplay, retestReplay, type LocalReplay, type ReplayStep, type ReplayRecord } from '@/services/arcReplay';

const emit = defineEmits<{ focus: [sceneIndex: number] }>();
const { t } = useI18n();
const store = useSceneStore();
const scenes = computed(() => Array.isArray(store.scriptData) ? store.scriptData : []);
const visible = ref(false);
const revision = ref('');
const prior = ref<LocalReplay | null>(null);
const previousVersion = ref('');
const retestedFrom = ref('');
const steps = ref<ReplayStep[]>([]);
const index = ref(0);
const notice = ref('');
const failure = ref('');
const raw = ref('');
const importing = ref(false);
const editing = ref(false);
const refreshing = ref(false);
const identity = computed(() => store._currentStoryIdentity());
const key = computed(() => storyReplayKey(identity.value?.key ?? ''));
const run = computed(() => visible.value ? inspectReplay(scenes.value, steps.value) : null);
const trace = computed(() => run.value && revision.value ? replayTrace(scenes.value, run.value) : '');
const current = computed(() => run.value?.history[index.value]?.position);
const branchStack = computed(() => {
  const stack: { step: number; label: string }[] = [];
  const history = run.value?.history;
  if (!current.value || !history) return stack;
  // 只回溯尚未退出的选项层级。跳转和回到父序列都会缩短游标栈。
  let depth = current.value.cursor.frames.length;
  for (let step = index.value - 1; depth > 1 && step >= 0; step--) {
    const item = history[step];
    if (item.position.cursor.frames.length !== depth - 1 || item.choice === undefined) continue;
    stack.unshift({ step, label: item.choice });
    depth--;
  }
  return stack;
});
const options = computed(() => run.value?.history.map(({ position, visit, choice }, value) => ({
  value, label: [value + 1, scenes.value[position.cursor.scene].scene, t('fogHarbor.visit', { n: visit }), choice].filter(Boolean).join(' · '),
})) ?? []);
const previous = computed(() => {
  for (let i = index.value - 1; i >= 0; i--) if (steps.value[i] !== null) return i;
  return -1;
});
const details = computed(() => {
  const node = current.value?.node;
  return [node?.act, node?.presentation ?? node?.show].filter(Boolean).map(data => JSON.stringify(data)).join(' · ');
});
const pending = computed(() => {
  if (!current.value) return '';
  const { conditions, trigger_event, effects, once_key } = scenes.value[current.value.cursor.scene];
  return [once_key, trigger_event, conditions, effects].filter(Boolean).map(item => JSON.stringify(item)).join(' · ');
});

watch(key, () => { visible.value = false; });
watch(() => visible.value ? scenes.value : null, (value, old) => {
  if (value && old && !refreshing.value) visible.value = false;
}, { deep: true });
onDeactivated(() => { visible.value = false; });

function seek(at: number) {
  focusStep(at);
  if (!prior.value) persist();
}

function focusStep(at: number) {
  index.value = at;
  failure.value = '';
  const pos = current.value;
  if (!pos) return;
  const scene = scenes.value[pos.cursor.scene];
  store.selectScene(scene);
  store.selectDialogue(pos.node, pos.parent ?? null);
  emit('focus', pos.cursor.scene);
}

function record(): ReplayRecord {
  return { format: 'sparkarc.route.v1', revision: revision.value, steps: steps.value };
}

const original = ref<{ steps: ReplayStep[]; index: number } | null>(null);

function preview(path: ReplayStep[], at: number) {
  const result = inspectReplay(scenes.value, path);
  if (!result?.history[at]) {
    notice.value = 'routeKnowledge.mismatch';
    return;
  }
  original.value ??= { steps: steps.value, index: index.value };
  steps.value = path;
  focusStep(at);
}

function returnToRecording() {
  if (!original.value) return;
  steps.value = original.value.steps;
  focusStep(original.value.index);
  original.value = null;
}

function persist() {
  if (original.value) return;
  if (!revision.value || !run.value) return;
  const local: LocalReplay = { ...record(), index: index.value, trace: trace.value,
    retestedFrom: retestedFrom.value || undefined };
  if (!saveCreativeCache(key.value, local)) notice.value = 'fogHarbor.unavailable';
}

function replace(next: ReplayStep[], at = next.length, message = '', from = '') {
  if (!original.value) {
    prior.value = null;
    retestedFrom.value = from;
  }
  steps.value = next;
  notice.value = message;
  focusStep(at);
  persist();
}

function retest() {
  if (!prior.value) return;
  const result = retestReplay(scenes.value, revision.value, prior.value);
  if (!result) {
    notice.value = 'routeReplay.changed';
    return;
  }
  replace(result.steps, result.index, 'routeReplay.retested', prior.value.revision);
}

function reset() { replace([]); }

async function replayCommit(item: ChangeItem) {
  const originalKey = key.value;
  const saved: LocalReplay = { ...record(), index: index.value, trace: trace.value };
  refreshing.value = true;
  editing.value = false;
  try {
    await store.refreshReviewedStory(item.proposal.base);
    await nextTick();
    if (key.value !== originalKey || !visible.value) return;
    const updated = store.replayRevision();
    const replay = updated === item.revision && retestReplay(scenes.value, updated, saved);
    if (replay) {
      revision.value = updated;
      replace(replay.steps, replay.index, 'routeReplay.retested', saved.revision);
    } else {
      revision.value = '';
      notice.value = 'routeReplay.refreshFailed';
    }
  } finally {
    refreshing.value = false;
  }
}

function open() {
  if (refreshing.value) return;
  editing.value = false;
  original.value = null;
  revision.value = store.replayRevision();
  raw.value = notice.value = '';
  importing.value = false;
  visible.value = true;
  const saved = revision.value ? loadCreativeCache<LocalReplay>(key.value) : null;
  const loaded = restoreReplay(scenes.value, revision.value, saved);
  if (saved && !loaded) notice.value = 'fogHarbor.stale';
  prior.value = !loaded && saved?.trace && saved.revision !== revision.value ? saved : null;
  previousVersion.value = prior.value?.revision ?? '';
  steps.value = loaded ?? [];
  retestedFrom.value = loaded && saved?.trace === trace.value && typeof saved.retestedFrom === 'string'
    ? saved.retestedFrom : '';
  focusStep(loaded && saved ? replayIndex(saved, loaded.length) : 0);
}

function advance(step: ReplayStep) {
  if (!current.value || index.value >= maxReplaySteps) return;
  const result = advanceReplay(scenes.value, current.value, step ?? undefined);
  if (result.kind === 'invalid') {
    failure.value = result.reason;
    return;
  }
  replace([...steps.value.slice(0, index.value), step]);
}

async function copy() {
  const text = JSON.stringify(record());
  try {
    await navigator.clipboard.writeText(text);
    notice.value = 'fogHarbor.copied';
  } catch {
    raw.value = text;
    importing.value = true;
  }
}

function restore(text: string) {
  let data: unknown;
  try { data = JSON.parse(text); } catch { data = null; }
  const restored = restoreReplay(scenes.value, revision.value, data);
  if (!restored) {
    notice.value = 'fogHarbor.error';
    return;
  }
  replace(restored);
  importing.value = false;
}
</script>

<style scoped>
.replay { width: min(94vw, 600px); max-height: 88dvh; overflow: auto; overflow-wrap: anywhere; }
p { margin: 0; white-space: pre-wrap; font-size: 1.1em; line-height: 1.75; }
</style>
