<template>
  <ui-button v-if="scenes.length" size="small" secondary @click="open">{{ t('routeReplay.title') }}</ui-button>
  <ui-modal v-model:show="visible" :auto-focus="false">
    <ui-card v-if="run" class="replay" role="dialog" aria-modal="true" :title="t('routeReplay.title')" closable @close="visible = false">
      <ui-text v-if="notice" type="warning">{{ t(notice) }}</ui-text>
      <ui-button v-if="prior && !editing && !original" size="small" @click="retest">{{ t('routeReplay.retest') }}</ui-button>
      <aside v-if="difference && !original" class="difference" role="status">
        <strong>{{ t('routeReplay.drift.title',{ step:difference.at+1, scene:difference.scene }) }}</strong>
        <div>{{ t('routeReplay.drift.'+difference.reason) }}</div>
        <div v-if="difference.choice">{{ t('routeReplay.drift.was',{choice:difference.choice}) }}</div>
        <ui-button size="small" secondary @click="preview(difference.path,difference.at)">
          {{ t('routeReplay.drift.try') }}
        </ui-button>
      </aside>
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
        <ui-button v-if="original && prior && revision" size="small" @click="adopt">{{ t('routeReplay.drift.adopt') }}</ui-button>
        <small v-if="original && revision">{{ t('routeReplay.temporary') }}</small>
        <div v-if="verdict" class="ending" role="status">
          <span>{{ t('routeReplay.ending.'+verdict) }}</span>
          <ui-button v-if="ending && index!==ending.at" text @click="seek(ending.at)">
            {{ t('routeReplay.ending.read') }}
          </ui-button>
        </div>
        <RouteReadingHistory v-if="run.history.length" :history="run.history" :scenes="scenes" :index="index" @seek="seek"/>
        <ui-space v-if="branchStack.length" align="center">
          <ui-text depth="3">{{ t('sandbox.path') }}</ui-text>
          <ui-button v-for="branch in branchStack" :key="branch.step" size="tiny" secondary @click="seek(branch.step)">
            #{{ branch.step + 1 }} · {{ branch.label }}
          </ui-button>
        </ui-space>
        <template v-if="current">
          <section class="page" tabindex="0" aria-live="polite" @keydown="readKey"
            :class="{contrast:options.contrast,still}" :style="{fontSize:options.scale+'%'}">
            <small>{{ scenes[current.cursor.scene].scene }} · {{ formatSpeakerMarker(current.node.chr,current.node.speaker).slice(1,-1) }}</small>
            <p :key="index">{{ current.node.txt }}</p>
          </section>
          <div v-if="index<steps.length">
            <ui-button text @click="seek(steps.length)">{{ t('routeReplay.resume') }}</ui-button>
            <ui-button v-if="skipTo>index+1" text :title="t('routeReplay.here')" @click="seek(skipTo)">{{ t('routeReplay.skip') }}</ui-button>
            <small v-if="current.node.opt?.length"> · {{ t('routeReplay.reroute') }}</small>
            <ui-button v-if="!original && !prior && current.node.opt?.length" size="small" secondary
              @click="preview(steps.slice(0,index),index)">{{ t('routeReplay.tryFork') }}</ui-button>
          </div>
          <ui-text v-if="failure" type="error">{{ t(`routeReplay.${failure}`) }}</ui-text>
          <ui-space v-if="index < maxReplaySteps">
            <template v-if="current.node.opt?.length">
              <ui-button v-for="(option, i) in current.node.opt" :key="i"
                @click="advance(i)">{{ option.optn }}</ui-button>
            </template>
            <ui-button v-else type="primary" @click="advance(null)">{{ t('fogHarbor.next') }}</ui-button>
          </ui-space>
          <ui-text v-else type="warning">{{ t('routeReplay.limit') }}</ui-text>
        </template>
        <ui-text v-else>{{ t('fogHarbor.end') }}</ui-text>
        <ui-space>
          <ui-button v-if="previous >= 0" @click="seek(previous)">{{ t('fogHarbor.previousChoice') }}</ui-button>
          <ui-button v-if="current && revision && identity && !prior && !original" @click="editing = true">{{ t('routeReplay.edit') }}</ui-button>
          <ui-button :disabled="!current" @click="visible = false">{{ t('routeReplay.locate') }}</ui-button>
          <ui-button @click="reset">{{ t('fogHarbor.restart') }}</ui-button>
        </ui-space>
        <details class="reading-settings">
          <summary>{{ t('playerReading.title') }}</summary>
          <label>{{ t('playerReading.size') }}
            <select v-model="options.scale">
              <option v-for="size in sizes" :key="size" :value="size">{{ size }}%</option>
            </select>
          </label>
          <label><input type="checkbox" v-model="options.contrast"/> {{ t('playerReading.contrast') }}</label>
          <label><input type="checkbox" :checked="still" :disabled="reduced" @change="options.still=!options.still"/>
            {{ t(reduced?'playerReading.system':'playerReading.motion') }}
          </label>
          <small>{{ t('playerReading.keys') }}</small>
        </details>
        <details v-if="pending || details || current?.node.next">
          <summary>{{ t('routeReplay.signals') }}</summary>
          <div v-if="current?.node.next">→ {{ current.node.next }}</div>
          <div v-if="pending">{{ pending }}</div>
          <div v-if="details">{{ details }}</div>
        </details>
        <template v-if="revision">
          <RouteSandbox :line="current?.node.txt" :key="revision" @preview="preview" @resume="replace" :revision="revision" :steps="steps" :index="index" :cursors="run.history.map(h => h.position.cursor)" @seek="seek" />
          <RouteKnowledge :key="revision" :previous-version="previousVersion" :retested-from="retestedFrom" :trace="trace"
            :revision="revision" :steps="steps" :index="index" :cursors="run.history.map(h => h.position.cursor)" @seek="seek" />
          <details :open="importing || undefined">
            <summary>{{ t('routeReplay.exchange') }}</summary>
            <ui-space>
              <ui-button @click="copy">{{ t('fogHarbor.copy') }}</ui-button>
              <ui-button @click="importing = !importing">{{ t('routeReplay.import') }}</ui-button>
            </ui-space>
            <template v-if="importing">
              <ui-input v-model:value="raw" type="textarea" :maxlength="65536" />
              <ui-button @click="restore(raw)">{{ t('fogHarbor.replay') }}</ui-button>
            </template>
          </details>
        </template>
        <ui-text v-else depth="3">{{ t('routeReplay.local') }}</ui-text>
      </ui-space>
    </ui-card>
  </ui-modal>
</template>

<script setup lang="ts">
import { exerciseSuggestion } from '@/examples/fog-harbor/exercise';
import RouteLineEdit from './RouteLineEdit.vue';
import RouteReadingHistory from './RouteReadingHistory.vue';
import {formatSpeakerMarker} from '@/services/arcParser';
import {sizes,useReadingOptions} from '@/composables/useReadingOptions';
import type { ChangeItem } from '@/services/changes';
import RouteSandbox from './RouteSandbox.vue';
import RouteKnowledge from './RouteKnowledge.vue';
import { computed, nextTick, onDeactivated, ref, watch } from 'vue';
import { UiButton, UiCard, UiInput, UiModal, UiSpace, UiText } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import { useSceneStore } from '../stores/sceneStore';
import { storyReplayKey, loadCreativeCache, saveCreativeCache } from '@/utils/creativeLocalCache';
import { textDigest } from '@/utils/textDigest';
import { endingLine, selectReplayVersion, type StoredWalk, replayDifference, recordedDialogueEnd, advanceReplay, inspectReplay, maxReplaySteps, replayIndex, replayTrace, restoreReplay, retestReplay, type LocalReplay, type ReplayStep, type ReplayRecord } from '@/services/arcReplay';

const emit = defineEmits<{ focus: [sceneIndex: number] }>();
const { t } = useI18n();
const {options,still,reduced}=useReadingOptions();
const store = useSceneStore();
const scenes = computed(() => Array.isArray(store.scriptData) ? store.scriptData : []);
const visible = ref(false);
const revision = ref('');
const prior = ref<LocalReplay | null>(null);
const backup = ref<LocalReplay | undefined>();
const previousVersion = ref('');
const retestedFrom = ref('');
const steps = ref<ReplayStep[]>([]);
const index = ref(0);
const notice = ref('');
const difference = computed(() => prior.value && notice.value==='routeReplay.changed'
  ? replayDifference(scenes.value,prior.value) : null);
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
const ending = computed(()=>endingLine(run.value));
const endingDigest = ref<string>();
const verdict = computed(()=>{
  if (original.value || !retestedFrom.value || !run.value) return '';
  if (run.value.position.kind!=='end') return 'partial';
  const old = backup.value;
  if (!old?.endingDigest || old.revision!==retestedFrom.value || !endingDigest.value) return 'unknown';
  return old.endingDigest===endingDigest.value ? 'same' : 'changed';
});

// 首次抵达末尾仍同步保存走法。指纹迟到时只补到同一记录，不回退光标或覆盖其他窗口的新走法。
function fingerprintEnding(local: StoredWalk) {
  const line=ending.value;
  if (!line || local.endingDigest || !globalThis.crypto?.subtle) return;
  const id=key.value;
  const path=JSON.stringify(local.steps);
  void textDigest(JSON.stringify([line.at,line.text])).then(digest=>{
    const latest=loadCreativeCache<StoredWalk>(id);
    if (!latest || latest.revision!==local.revision || latest.trace!==local.trace ||
        JSON.stringify(latest.steps)!==path) return;
    if (!saveCreativeCache(id,{...latest,endingDigest:digest})) return;
    if (id===key.value && revision.value===local.revision && trace.value===local.trace &&
        JSON.stringify(steps.value)===path) endingDigest.value=digest;
  }).catch(()=>{ /* 指纹不可用时只报告抵达末尾，不推断文字相同。 */ });
}
const skipTo=computed(()=>recordedDialogueEnd(run.value?.history??[],index.value));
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
  notice.value = prior.value ? 'routeReplay.changed' : '';
}

function persist() {
  if (original.value || !revision.value || !run.value) return false;
  const local: StoredWalk = { ...record(), index: index.value, trace: trace.value,
    retestedFrom: retestedFrom.value || undefined, previous:backup.value, endingDigest:endingDigest.value };
  if (saveCreativeCache(key.value,local)) {
    fingerprintEnding(local);
    return true;
  }
  notice.value = 'fogHarbor.unavailable';
  return false;
}

// 本机只多留一版，回到旧稿时按版本恢复，不把历史递归嵌套。
function adopt() {
  if (!original.value || !prior.value) return;
  const start = original.value;
  original.value = null;
  endingDigest.value = undefined;
  if (!persist()) {
    original.value = start;
    return;
  }
  prior.value = null;
  notice.value = 'routeReplay.drift.kept';
}

function replace(next: ReplayStep[], at = next.length, message = '', from = '') {
  // 尚未复测通过时，手动试走与导入均不覆盖旧稿的唯一记录。
  if (prior.value && !from && !original.value) original.value={steps:steps.value,index:index.value};
  if (!original.value) {
    prior.value = null;
    endingDigest.value = undefined;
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
  const saved: LocalReplay = { ...record(), index: index.value, trace: trace.value, endingDigest: endingDigest.value };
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
      backup.value = saved;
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
  const stored = revision.value ? loadCreativeCache<StoredWalk>(key.value) : null;
  const {saved,backup:other} = selectReplayVersion(stored,revision.value);
  backup.value = other;
  const loaded = restoreReplay(scenes.value, revision.value, saved);
  if (saved && !loaded) notice.value = 'fogHarbor.stale';
  prior.value = !loaded && saved?.trace && saved.revision !== revision.value ? saved : null;
  previousVersion.value = prior.value?.revision ?? '';
  steps.value = loaded ?? [];
  endingDigest.value = loaded && saved?.trace === trace.value ? saved.endingDigest : undefined;
  retestedFrom.value = loaded && saved?.trace === trace.value && typeof saved.retestedFrom === 'string'
    ? saved.retestedFrom : '';
  focusStep(loaded && saved ? replayIndex(saved, loaded.length) : 0);
}

function readKey(event:KeyboardEvent) {
  if (event.repeat || event.isComposing || event.altKey || event.ctrlKey || event.metaKey ||
      !current.value || index.value>=maxReplaySteps) return;
  const choices=current.value.node.opt;
  if (choices?.length) {
    if (!/^[1-9]$/.test(event.key) || !choices[Number(event.key)-1]) return;
    event.preventDefault();
    advance(Number(event.key)-1);
  } else if ([' ','Enter','ArrowRight'].includes(event.key)) {
    event.preventDefault();
    advance(null);
  }
}

function advance(step: ReplayStep) {
  if (!current.value || index.value >= maxReplaySteps) return;
  if (steps.value[index.value]===step) {
    seek(index.value+1);
    return;
  }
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
.replay { width: min(94vw, 680px); max-height: 88dvh; overflow: auto; overflow-wrap: anywhere; }
.ending {display:flex; flex-wrap:wrap; gap:.3em 1em; align-items:baseline; color:var(--spark-revision-mark); line-height:1.65;}
.difference {margin:.6rem 0 1rem; padding:.8rem 1rem; line-height:1.7; border-inline-start:2px solid var(--spark-revision-mark);
  background:linear-gradient(105deg,var(--spark-revision-wash),transparent); }
.difference strong {color:var(--spark-revision-mark)}
.difference div:last-of-type {margin-bottom:.55rem}
.page {padding:16px clamp(12px,3vw,24px);background:linear-gradient(112deg,var(--spark-revision-wash),transparent 90%);border-radius:14px 3px 22px 7px}
.page small {color:var(--action-ink)}
.page:focus-visible {outline:2px solid var(--action-ink)}
.page.contrast {background:Canvas;color:CanvasText;border:1px solid currentColor}
.page.contrast small {color:inherit}
.reading-settings label {display:block;padding:5px 0}
.reading-settings select {font:inherit;color:inherit;background:var(--spark-revision-paper)}
.page p {margin-top:8px}
.replay :deep(summary) {cursor:pointer;color:var(--action-ink);padding-block:4px}
@media (prefers-reduced-motion:no-preference) {
  .page:not(.still) p {animation:read-line .22s ease-out}
  @keyframes read-line {from {opacity:.35;transform:translateY(2px)}}
}
p { margin: 0; white-space: pre-wrap; font-size: 1.1em; line-height: 1.75; }
</style>
