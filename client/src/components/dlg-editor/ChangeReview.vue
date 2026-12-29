<template>
  <ui-button v-if="!dialogOnly" size="small" secondary :disabled="!project" @click="open">{{ t('reviewDesk.title') }}</ui-button>
  <ui-modal v-model:show="visible" :mask-closable="!busy" :close-on-esc="!busy">
    <ui-card class="sheet" role="dialog" aria-modal="true" :title="t('reviewDesk.title') + ' · ' + project">
      <div class="toolbar">
        <span v-if="inbox">{{ t('reviewActivity.page',{ n:pending.length,total:inbox.total }) }}</span>
        <WordingReview v-if="visible && wordingItems.length>1" :project="project" :items="wordingItems" :cross="wordingItems.length>pending.length" :chosen="chosen"
          :selection="selection" :disabled="busy || newer || unavailable" :name="displayName" :label="sourceLabel" @choose="chooseWording"/>
        <BlindReading v-if="visible && pending.length" :items="pending" :disabled="busy || newer || unavailable"
          :name="displayName" :label="sourceLabel" @inspect="inspectReceipt" />
        <ui-button size="small" :aria-expanded="showTasks" @click="showTasks = !showTasks">
          {{ t('chatActivity.tasks') }}
        </ui-button>
        <ui-button size="small" :loading="busy" @click="run()">{{ t('reviewDesk.refresh') }}</ui-button>
      </div>
      <div v-if="referenceItem" class="reference">
        <span>{{ t('wording.pinned') }} · {{ displayName(referenceItem) }} · {{ sourceLabel(referenceItem.source) }}</span>
        <ui-button size="tiny" :disabled="busy" @click="reference=undefined">{{ t('wording.unpin') }}</ui-button>
      </div>
      <p v-else-if="referenceLost" role="status">{{ t('wording.lost') }}</p>
      <template v-if="visible && showTasks" :key="project">
        <WritingActivity :project="project" :writer="writer" :disabled="busy" @opened="visible = false" />
        <ChatActivityList :project="project" />
      </template>
      <p v-if="newer || unavailable" role="status" class="notice">{{ t(newer ? 'reviewActivity.newer' : 'reviewActivity.offline') }}</p>
      <details class="access" ref="accessPanel">
        <summary>{{ t('reviewActivity.access') }}
          <strong v-if="channels"> · {{ t('reviewActivity.active',{channels}) }}</strong>
        </summary>
        <p>{{ t('reviewActivity.permissionScope',{project}) }}</p>
        <label v-if="accessState?.grant_ends && (!accessState.enabled || !accessState.mcp_enabled)" class="duration">
          {{ t('reviewActivity.duration') }}
          <select v-model.number="minutes" :disabled="busy">
            <option v-for="n in [10,30,60]" :key="n" :value="n">{{ t('reviewActivity.minutes',{n}) }}</option>
          </select>
        </label>
        <div v-for="row in grants" :key="row.channel" class="grant">
          <small v-if="!accessState || unavailable">{{ t('handoffDesk.unknown') }}</small>
          <small v-else-if="row.expires">{{ t('reviewActivity.until',{time:row.expires}) }}</small>
          <small v-else>{{ t(row.enabled ? 'reviewActivity.opened' : 'handoffDesk.closed') }}</small>
          <ui-button size="small" :disabled="busy || !inbox || (!row.enabled && (newer || unavailable))"
            @click="run(project => setAccess(project, !row.enabled, row.channel, row.enabled ? undefined : minutes))">
            {{ row.channel.toUpperCase() }} · {{ t(row.enabled ? 'reviewDesk.disable' : accessState?.grant_ends ? 'reviewActivity.grant' : 'reviewDesk.enable') }}
          </ui-button>
        </div>
        <ui-button v-if="channels || unavailable" :disabled="busy" size="small" @click="run(project=>revokeAccess(project))">
          {{ t('reviewActivity.stopBoth') }}
        </ui-button>
        <small class="boundary">{{ t('reviewActivity.boundary') }}</small>
      </details>
      <p v-if="inbox?.items.some(item => item.status === 'committed')" role="status">
        <ui-button size="small" :disabled="busy || checkingIndex" @click="checkIndex">{{ t('reviewDesk.checkIndex') }}</ui-button>
        {{ indexStatus ? t(`components.semanticSearchCard.${indexStatus}`) : t('reviewDesk.unchecked') }}
      </p>
      <IndexEvidence v-if="visible && indexStatus && inbox?.items.some(item=>item.status==='committed')"
        :key="project" :project="project" :semantic="indexChanges" />
      <p v-if="error" role="alert">{{ error }}</p>
      <p v-else-if="inbox?.total === 0">{{ t('reviewDesk.empty') }}</p>
      <div v-if="summary.length" role="status">
        <p v-for="row in summary" :key="row.request_id">{{ row.path }} · {{ row.request_id }} · {{ t(`reviewDesk.${row.status}`) }}
          <ui-button v-if="otherPage(row.request_id)" size="tiny" :disabled="busy" @click="run(undefined, otherPage(row.request_id))">
            {{ t('reviewDesk.goPage', { page: otherPage(row.request_id) }) }}
          </ui-button>
          <ui-button v-else-if="inbox?.items.some(item => item.request_id === row.request_id)" size="tiny"
            :disabled="busy" @click="inspectReceipt(row.request_id)">
            {{ t('reviewDesk.inspectReceipt') }}
          </ui-button>
        </p>
      </div>
      <section v-if="chosen.length" class="selection-panel">
        <div class="selection-head">
          <strong>{{ t('reviewDesk.selectionCount', { count: chosen.length, limit: batchLimit }) }}</strong>
          <ui-button size="small" :disabled="busy" @click="clearSelection">{{ t('reviewDesk.clear') }}</ui-button>
        </div>
        <div v-for="item in chosen" :key="item.request_id" class="selection-row">
          <span>{{ displayName(item) }} · {{ selection[item.request_id].length }}/{{ item.proposal.edits.length }}</span>
          <ui-button v-if="otherPage(item.request_id)" size="tiny" :disabled="busy"
            @click="run(undefined, otherPage(item.request_id))">
            {{ t('reviewDesk.goPage', { page: otherPage(item.request_id) }) }}
          </ui-button>
        </div>
        <p v-for="row in missing" :key="row.dependent + ':' + row.key" role="alert">
          {{ row.path }} · {{ row.dependent }} → {{ t('reviewDesk.prerequisite') }} {{ row.key }}
          · {{ t(`reviewDesk.${row.status}`) }}
          <ui-button v-if="otherPage(row.key)" size="tiny" :disabled="busy" @click="run(undefined, otherPage(row.key))">
            {{ t('reviewDesk.goPage', { page: otherPage(row.key) }) }}
          </ui-button>
        </p>
        <p v-for="path in duplicatePaths" :key="path" role="alert">{{ t('reviewDesk.duplicate', { path }) }}</p>
        <p v-if="chosen.length === batchLimit">{{ t('reviewDesk.limit') }}</p>
        <template v-if="chosen.length > 1">
          <p>{{ t('reviewDesk.batchTip') }}</p>
          <ui-button type="primary" :disabled="busy || !!missing.length || !!duplicatePaths.length" @click="applyChosen">
            {{ t('reviewDesk.batch', { n: chosen.length }) }}
          </ui-button>
        </template>
      </section>
      <details v-if="groups.length && pending.length > 1">
        <summary>{{ t('reviewActivity.tools') }}</summary>
        <ui-space>
        <ui-button v-for="name in groups" :key="name" size="small" :disabled="busy || exceedsLimit(name)" @click="selectNamed(name)">
          {{ t('reviewDesk.selectNamed', { name }) }}
        </ui-button>
        </ui-space>
      </details>
      <article v-for="(item,i) in displayedItems" :class="{ focused: item.request_id === focusId }" :key="item.digest + item.request_id">
        <details class="proposal" :ref="el=>rememberProposal(item.request_id,el)" :open="!i || item.status === 'verify' || item.status === 'conflict'">
          <summary>
            <strong>{{ displayName(item) }}</strong>
            <span>{{ t('reviewDesk.'+item.status) }}</span>
            <small>{{ sourceLabel(item.source) }} · {{ t('reviewActivity.lines',{count:item.proposal.edits.length}) }}
              <time v-if="updated(item)" :title="t('reviewActivity.updated')"> · {{ updated(item) }}</time>
            </small>
          </summary>
          <ui-button v-if="item.status==='pending' && item.source!=='reverse' && item.locations?.length && (inbox?.total ?? 0)>10"
            size="tiny" :disabled="busy || newer || unavailable" @click="pin(item)">
            {{ t(referenceItem===item?'wording.unpin':'wording.pin') }}
          </ui-button>
          <details class="receipt">
            <summary>{{ t('reviewActivity.receipt') }}</summary>
            <code>{{ sourceLabel(item.source) }} · {{ item.request_id }}</code>
            <p v-if="item.relocated_from">{{ t('relocation.from', { id: item.relocated_from }) }}</p>
            <div v-if="displayName(item) !== item.proposal.path">{{ item.proposal.path }}</div>
          </details>
          <p v-if="item.proposal.group">{{ t('reviewDesk.group') }} · {{ item.proposal.group }}</p>
          <p v-if="item.proposal.requires?.length">
            {{ t('reviewDesk.prerequisite') }} · {{ item.proposal.requires.join(' · ') }}
          </p>
          <div v-if="item.impact">
            <ReviewImages v-if="item.impact.image_swap" :project="project"
              :impact="comparison?.id === item.request_id ? comparison.data.impact ?? item.impact : item.impact" />
            <strong v-else-if="item.impact.kind === 'character'">{{ t('reviewDesk.characterLines', { count: item.impact.lines }) }}</strong>
            <strong v-else-if="item.impact.kind === 'outline'">{{ t('reviewDesk.outlineLines',{count:item.impact.lines,scene:item.impact.outline_scene}) }}</strong>
            <strong v-else-if="item.impact.kind === 'worldview'">{{ t('reviewDesk.worldLines',{count:item.impact.lines}) }}</strong>
            <strong v-else>{{ t(item.impact.kind === 'arc' ? 'reviewDesk.dialogueLines' : 'reviewDesk.proseLines',
              { count: item.impact.lines }) }}</strong>
            <template v-if="item.impact.kind === 'arc' && !item.impact.image_swap">
              <div v-for="entry in item.impact.dialogues" :key="entry.line">
                {{ t('reviewDesk.sceneLine', { scene: entry.scene, line: entry.line }) }}
                <span v-if="entry.choices.length"> · {{ entry.choices.join(' → ') }}</span>
              </div>
              <small>{{ t('reviewDesk.preserved', item.impact) }}</small>
            </template>
            <p v-if="item.status === 'committed'">{{ t('reviewDesk.recheck') }}</p>
          </div>
          <ui-button v-if="item.impact?.kind === 'arc' && item.impact.dialogues.length" size="small"
            :disabled="busy" @click="compare(item, true)">{{ t('reviewDesk.retest') }}</ui-button>
          <ui-button size="small" :disabled="busy" @click="compare(item)">
            {{ t(!comparison?.replay && comparison?.id === item.request_id ? 'reviewDesk.again' : item.impact?.image_swap ? 'reviewDesk.readShots' : 'reviewDesk.compare') }}
          </ui-button>
          <template v-if="comparison?.id === item.request_id">
            <ChangeReplay v-if="comparison.replay && item.impact" :project="project" :base="item.proposal.base" :revision="item.revision"
              :comparison="comparison.data" :impact="comparison.data.impact ?? item.impact" />
            <template v-else-if="comparison.data.images && !comparison.data.stale">
              <ReviewShots :images="comparison.data.images" />
              <details>
                <summary>{{ t('relocation.versions') }}</summary>
                <ChangeComparison :comparison="comparison.data" :path="item.proposal.path" />
              </details>
            </template>
            <template v-else-if="!item.impact?.image_swap && item.impact?.kind !== 'character' && comparison.data.stale && comparison.data.revision && comparison.data.status === 'pending'">
              <ChangeRelocation :key="comparison.data.revision + ':' + (comparison.data.selected?.[0] ?? 0)"
                :initial-index="comparison.data.selected?.[0]" :item="item" :project="project"
                :revision="comparison.data.revision" :busy="busy" @send="targets => moveToCurrent(item, targets)" />
              <details>
                <summary>{{ t('relocation.versions') }}</summary>
                <ChangeComparison :comparison="comparison.data" :path="item.proposal.path" />
              </details>
            </template>
            <ChangeComparison v-else :comparison="comparison.data" :path="item.proposal.path" />
          </template>
          <ui-button v-if="item.has_backup" size="small" :disabled="busy" @click="showOriginal(item)">
            {{ t('reviewDesk.original') }}
          </ui-button>
          <textarea v-if="original?.id === item.request_id" readonly rows="8" :value="original.content"
            :aria-label="t('reviewDesk.original')" />
          <p v-if="item.status === 'committed'">
            {{ t('reviewDesk.written', { count: item.selected?.length ?? 0, total: item.proposal.edits.length }) }}
          </p>
          <template v-if="!obsolete(item)">
          <label v-if="item.status === 'pending' && item.proposal.edits.length > 1">
            <input type="checkbox" :disabled="cannotSelect(item)" :checked="selection[item.request_id]?.length === item.proposal.edits.length"
              :indeterminate="!!selection[item.request_id]?.length && selection[item.request_id].length < item.proposal.edits.length"
              @change="selectGroup(item, $event)">
            {{ t('reviewDesk.selectGroup') }}
          </label>
          <label v-for="(edit, i) in item.proposal.edits" :key="i" :data-edit="i">
            <input v-if="item.status === 'pending'" v-model="selection[item.request_id]" type="checkbox"
              :value="i" :disabled="cannotSelect(item)">
            <span v-else>{{ item.selected?.includes(i) ? '✓' : '–' }}</span>
            <span>
              <small v-if="item.locations?.[i]">{{ t('reviewDesk.location', item.locations[i]) }}</small>
              <del>{{ edit.search }}</del><ins>{{ edit.replacement }}</ins>
            </span>
          </label>
          </template>
          <RelatedPassages v-if="visible && item.impact && !item.impact.image_swap &&
            (item.status==='committed' || ['character','worldview','outline'].includes(item.impact.kind))"
            :key="project+':'+item.digest+':'+item.status" :phrases="inbox?.details?.[item.request_id]?.phrases"
            :project="project" :item="item" :writer="writer" :disabled="busy"
            @opened="visible = false" @submit="submitPassages" />
          <ui-space v-if="item.status === 'pending'">
            <ui-button v-if="!obsolete(item)" type="primary" :disabled="busy || !selection[item.request_id]?.length || needsBatch(item)"
              @click="review(item, 'apply')">{{ t('reviewDesk.apply') }}</ui-button>
            <ui-button :disabled="busy" @click="review(item, 'reject')">{{ t('reviewDesk.reject') }}</ui-button>
          </ui-space>
          <ui-button v-if="item.status === 'committed'" :disabled="busy"
            @click="review(item, 'reverse')">{{ t('reviewDesk.reverse') }}</ui-button>
        </details>
      </article>
      <template #footer>
        <ui-space justify="space-between">
          <ui-pagination v-if="inbox && inbox.total > 10" :page="page" :page-count="Math.ceil(inbox.total / 10)"
            :disabled="busy" simple @update:page="next => run(undefined, next)" />
          <ui-button :disabled="busy" @click="visible = false">{{ t('manuscript.close') }}</ui-button>
        </ui-space>
      </template>
    </ui-card>
  </ui-modal>
</template>

<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiButton, UiCard, UiModal, UiPagination, UiSpace } from '@/components/controls';
import IndexEvidence from './IndexEvidence.vue';
import { fetchSemanticSearchSingleStatus, semanticIndexStatus, type SourceChanges } from '@/services/semanticSearchService';
import bus from '@/eventBus';
import { useSceneStore } from '@/components/stores/sceneStore';
import { batchLimit, dependencyStatus, restoreSelection, reviewBlockers, reviewItems } from '@/services/reviewSelection';
import WordingReview from './WordingReview.vue';
import type {WordingOption} from '@/services/reviewSelection';
import BlindReading from './BlindReading.vue';
import ReviewShots from './ReviewShots.vue';
import ReviewImages from './ReviewImages.vue';
import ChangeReplay from './ChangeReplay.vue';
import ChangeRelocation from './ChangeRelocation.vue';
import RelatedPassages from './RelatedPassages.vue';
import ChangeComparison from './ChangeComparison.vue';
import { proposeSettingFollowup, type SettingFollowup, relocateChange, type TargetChoice, compareChange, type Comparison, applyBatch, getOriginal, getReviewActivity, type ReviewActivity, type BatchRow, decide, getInbox, setAccess, revokeAccess, type ChangeItem, type ReviewAction } from '@/services/changes';

const WritingActivity = defineAsyncComponent(() => import('./WritingActivity.vue'));
const ChatActivityList = defineAsyncComponent(() => import('./ChatActivityList.vue'));
const props = defineProps<{ project: string; dialogOnly?: boolean; writer?: boolean }>();
const { t } = useI18n();
const visible = ref(false);
const showTasks = ref(false);
watch(visible, shown => { if (!shown) showTasks.value = false; });
const busy = ref(false);
const page = ref(1);
const indexStatus = ref<ReturnType<typeof semanticIndexStatus>>();
const indexChanges=ref<SourceChanges>();
const checkingIndex = ref(false);
let indexRequest = 0;

function resetIndex() {
  indexRequest++;
  checkingIndex.value = false;
  indexStatus.value = undefined;
}

async function checkIndex() {
  const project = props.project;
  const id = ++indexRequest;
  checkingIndex.value = true;
  indexChanges.value = undefined;
  indexStatus.value = undefined;
  try {
    const result = await fetchSemanticSearchSingleStatus(project);
    if (id === indexRequest && result.projectName === project) {
      indexChanges.value=result.source_changes;
      indexStatus.value = semanticIndexStatus(result);
    }
  } catch {
    if (id === indexRequest) indexStatus.value = 'statusError';
  } finally {
    if (id === indexRequest) checkingIndex.value = false;
  }
}
const error = ref('');
const inbox = ref<Awaited<ReturnType<typeof getInbox>>>();
const selection = ref<Record<string, number[]>>(Object.create(null));
const comparison = ref<{ id: string; data: Comparison; replay: boolean }>();
const original = ref<{ id: string; content: string }>();
const summary = ref<(BatchRow & { path: string })[]>([]);
const pending = computed(() => inbox.value?.items.filter(item => item.status === 'pending') ?? []);
// 只保留身份和摘要。跨页正文必须来自刚取回的项目审阅快照。
const reference=ref<Pick<ChangeItem,'request_id'|'digest'>>();
const referenceLost=ref(false);
const referenceItem=computed(()=>reference.value && reviewItems(inbox.value).find(
  item=>item.request_id===reference.value?.request_id && item.digest===reference.value?.digest));
const wordingItems=computed(()=>{
  const pinned=referenceItem.value;
  return pinned && !pending.value.includes(pinned) ? [...pending.value,pinned] : pending.value;
});
function pin(item:ChangeItem) {
  referenceLost.value=false;
  reference.value=referenceItem.value===item ? undefined : {request_id:item.request_id,digest:item.digest};
}
watch(visible,shown=>{
  if (!shown) {
    reference.value=undefined;
    referenceLost.value=false;
  }
});
const groups = computed(() => [...new Set(pending.value.flatMap(item => item.proposal.group ? [item.proposal.group] : []))]);
const chosen = computed(() => reviewItems(inbox.value).filter(item => selection.value[item.request_id]?.length));
const duplicatePaths = computed(() => {
  const paths = chosen.value.map(item => item.impact?.kind === 'character'
    ? t('reviewDesk.characterStore') : item.proposal.path);
  return [...new Set(paths.filter((path, i) => paths.indexOf(path) !== i))];
});
const missing = computed(() => inbox.value ? reviewBlockers(inbox.value, chosen.value, selection.value) : []);

function otherPage(key: string) {
  const target = inbox.value?.pages?.[key];
  return typeof target === 'number' && target !== page.value ? target : undefined;
}

function clearSelection() {
  for (const item of chosen.value) selection.value[item.request_id] = [];
}

function cannotSelect(item: ChangeItem) {
  return busy.value || (chosen.value.length >= batchLimit && !selection.value[item.request_id]?.length);
}

function exceedsLimit(name: string) {
  return (inbox.value?.pinned?.filter(item => selection.value[item.request_id]?.length).length ?? 0) +
    pending.value.filter(item => item.proposal.group === name).length > batchLimit;
}

// 改变勾选范围后收起旧复测，避免把前一次的路线当成当前选择。
function followsSelection() {
  return comparison.value?.replay || (comparison.value?.data.images && !comparison.value.data.stale);
}
watch(() => followsSelection() && comparison.value ? (selection.value[comparison.value.id] ?? []).join(',') : undefined,
  (next, before) => {
    if (before !== undefined && next !== before && followsSelection()) comparison.value = undefined;
  });

function needsBatch(item: ChangeItem) {
  return item.proposal.requires?.some(key => !inbox.value || dependencyStatus(inbox.value, key) !== 'committed');
}
let generation = 0;

watch(() => props.project, () => {
  comparison.value = undefined;
  resetIndex();
  generation++;
  original.value = undefined;
  summary.value = [];
  selection.value = Object.create(null);
  page.value = 1;
  visible.value = busy.value = false;
  inbox.value = undefined;
});

const focusId = ref('');
const latest = ref<ReviewActivity>();
const unavailable = ref(false);
const newer = computed(() => !!latest.value && latest.value.cursor !== inbox.value?.cursor);
const minutes=ref(60);
const accessState=computed(()=>latest.value ?? inbox.value);
const grants=computed(()=> (['cli','mcp'] as const).map(channel=>{
  const state=accessState.value;
  const expiry=state?.grant_ends?.[channel];
  return {channel,enabled:channel==='cli' ? state?.enabled : state?.mcp_enabled,
    expires:expiry ? new Date(expiry*1000).toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit',second:'2-digit'}) : ''};
}));
const channels=computed(()=>grants.value.filter(row=>row.enabled).map(row=>row.channel.toUpperCase()).join(' · '));
function displayName(item:ChangeItem) {
  if (item.impact?.kind === 'outline') return t('reviewDesk.outlineLabel');
  if (item.impact?.kind === 'worldview') return t('reviewDesk.worldLabel');
  if (item.impact?.kind === 'character') {
    return t('reviewDesk.characterLabel', { name: item.impact.character_name, id: item.proposal.path.split(':')[1] });
  }
  return inbox.value?.details?.[item.request_id]?.display_path ?? item.proposal.path;
}
function updated(item:ChangeItem) {
  const stamp = inbox.value?.details?.[item.request_id]?.updated;
  return stamp ? new Date(stamp*1000).toLocaleString(undefined,{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'}) : '';
}

// 同步期间不替换正在对照的正文和勾选。由作者显式刷新后按提案摘要恢复选择。
watch([visible,() => props.project, inbox], ([shown, project, snapshot],_,cleanup) => {
  latest.value = undefined;
  unavailable.value = false;
  if (!shown || !project || !snapshot?.cursor) return;
  const controller = new AbortController();
  const {signal} = controller;
  let checking = false;
  async function check() {
    if (checking || busy.value || document.hidden || signal.aborted) return;
    checking = true;
    try {
      const result = await getReviewActivity(project,signal);
      if (signal.aborted) return;
      latest.value = result;
      unavailable.value = false;
    } catch {
      if (!signal.aborted) unavailable.value = true;
    } finally { checking = false; }
  }
  const timer = window.setInterval(check,20000);
  window.addEventListener('focus',check);
  window.addEventListener('online',check);
  document.addEventListener('visibilitychange',check);
  cleanup(() => {
    controller.abort();
    window.clearInterval(timer);
    window.removeEventListener('focus',check);
    window.removeEventListener('online',check);
    document.removeEventListener('visibilitychange',check);
  });
});
const displayedItems = computed(() => {
  const items = inbox.value?.items ?? [];
  const target = items.find(item => item.request_id === focusId.value) ??
    (referenceItem.value?.request_id===focusId.value ? referenceItem.value : undefined);
  return target ? [target, ...items.filter(item => item !== target)] : items;
});

function sourceLabel(source: ChangeItem['source']) {
  if (source === 'author') return t('routeReplay.author');
  if (source === 'native') return t('reviewDesk.native');
  if (source === 'reverse') return t('reviewDesk.undoSource');
  return source.toUpperCase();
}

const accessPanel = ref<HTMLDetailsElement>();
async function openAccess() {
  open();
  await nextTick();
  if (accessPanel.value) accessPanel.value.open = true;
}
defineExpose({ open, openAccess, openProposal, visible });

function openProposal(key: string, source: 'native' | 'author' = 'native') {
  if (!props.project || busy.value) return;
  focusId.value = key;
  reference.value=undefined;
  referenceLost.value=false;
  inbox.value = undefined;
  summary.value = [];
  selection.value = Object.create(null);
  visible.value = true;
  void run(undefined, 1, undefined, {key,source});
}

function open() {
  if (!props.project || busy.value) return;
  focusId.value = '';
  visible.value = true;
  void run();
}

async function run(operation?: (project: string) => Promise<unknown>, target = page.value, onConflict?: ChangeItem, locate?: { key:string; source:'native'|'author' }) {
  if (busy.value) return;
  const id = ++generation;
  const project = props.project;
  busy.value = true;
  comparison.value = undefined;
  resetIndex();
  error.value = '';
  if (operation) summary.value = [];
  original.value = undefined;
  try {
    if (operation) await operation(project);
    if (id !== generation) return;
    const previous = chosen.value;
    const tracked = [...new Set([...previous.map(item => item.request_id), ...summary.value.map(row => row.request_id)])];
    const ids=locate ? [locate.key] : tracked.slice(0,batchLimit);
    let data = reference.value ? await getInbox(project,target,ids,reference.value.request_id) :
      await getInbox(project,target,ids);
    if (id !== generation) return;
    const location = locate && data.pages?.[locate.key];
    if (location && location !== target) {
      target = location;
      data = await getInbox(project, target);
    }
    if (locate && !data.items.some(item => item.request_id === locate.key && item.source === locate.source)) {
      if (id === generation) error.value = t('reviewDesk.unavailable');
      return;
    }
    if (id !== generation) return;
    page.value = target;
    selection.value = restoreSelection(data, previous, selection.value);
    inbox.value = data;
    if (reference.value && !referenceItem.value) {
      reference.value=undefined;
      referenceLost.value=true;
    }
  } catch (cause) {
    if (id !== generation) return;
    const stale = cause instanceof Error && cause.message === '409';
    error.value = t(stale ? 'reviewDesk.stale' : 'reviewDesk.failed');
    if (stale && onConflict) await loadComparison(onConflict, id);
  } finally {
    if (id === generation) busy.value = false;
  }
}

function selectNamed(name: string) {
  for (const item of pending.value) {
    selection.value[item.request_id] = item.proposal.group === name ? item.proposal.edits.map((_, index) => index) : [];
  }
}

function obsolete(item: ChangeItem) {
  return comparison.value?.id === item.request_id && comparison.value.data.stale
    && comparison.value.data.revision && comparison.value.data.status === 'pending' && !comparison.value.replay;
}

async function submitPassages(data: SettingFollowup) {
  if (busy.value || !visible.value) return;
  const id = ++generation;
  busy.value = true;
  error.value = '';
  try {
    const receipt = await proposeSettingFollowup(props.project, data);
    if (generation !== id) return;
    focusId.value = receipt.request_id;
    busy.value = false;
    await run(undefined, 1, undefined, { key: receipt.request_id, source: 'author' });
  } catch (cause) {
    if (generation === id) {
      error.value = t(cause instanceof Error && cause.message === '409' ? 'reviewDesk.sourceStale' : 'reviewDesk.failed');
    }
  } finally {
    if (generation === id) busy.value = false;
  }
}

async function moveToCurrent(item: ChangeItem, targets: TargetChoice[]) {
  const snapshot = comparison.value;
  if (busy.value || !snapshot?.data.revision || snapshot.id !== item.request_id) return;
  const id = ++generation;
  busy.value = true;
  error.value = '';
  try {
    const created = await relocateChange(props.project, item, snapshot.data.revision, targets);
    if (id !== generation) return;
    selection.value[item.request_id] = [];
    focusId.value = created.request_id;
    busy.value = false;
    void run(undefined, 1, undefined, { key: created.request_id, source: 'author' });
  } catch (e) {
    if (id === generation) {
      busy.value = false;
      error.value = t(e instanceof Error && e.message === '409' ? 'relocation.changed' : 'relocation.failed');
    }
  }
}

async function compare(item: ChangeItem, replay = false) {
  if (busy.value) return;
  const id = ++generation;
  busy.value = true;
  comparison.value = undefined;
  error.value = '';
  try {
    await loadComparison(item, id, replay);
  } finally {
    if (id === generation) busy.value = false;
  }
}

async function loadComparison(item: ChangeItem, id: number, replay = false) {
  try {
    const selected = (replay || item.impact?.image_swap) && item.status === 'pending' ? selection.value[item.request_id] : undefined;
    const data = await compareChange(props.project, item, selected?.length ? selected : undefined);
    if (selected?.length && (!data.impact || data.selected?.length !== selected.length ||
        !selected.every(index => data.selected?.includes(index)))) throw new Error('selection');
    if (id === generation) {
      comparison.value = { id: item.request_id, data, replay };
      if (obsolete(item)) selection.value[item.request_id] = [];
    }
  } catch {
    if (id === generation) error.value = t('reviewDesk.compareFailed');
  }
}

async function showOriginal(item: ChangeItem) {
  if (busy.value) return;
  if (original.value?.id === item.request_id) {
    original.value = undefined;
    return;
  }
  const id = ++generation;
  busy.value = true;
  try {
    const result = await getOriginal(props.project, item.request_id);
    if (generation === id) original.value = { id: item.request_id, content: result.content };
  } catch {
    if (generation === id) error.value = t('reviewDesk.failed');
  } finally {
    if (generation === id) busy.value = false;
  }
}

const proposals=new Map<string,HTMLDetailsElement>();
function rememberProposal(key:string,el:unknown) {
  if (el instanceof window.HTMLDetailsElement) proposals.set(key,el);
  else proposals.delete(key);
}
async function chooseWording({item,index}:WordingOption,data:Comparison) {
  if (busy.value || newer.value || unavailable.value || !visible.value ||
      !wordingItems.value.some(row=>row.request_id===item.request_id && row.digest===item.digest)) return;
  const {path,base}=item.proposal;
  const sameFile=chosen.value.filter(row=>row.proposal.path===path);
  const key=item.request_id;
  if (data.stale || data.revision!==base) {
    comparison.value={id:key,data:{...data,stale:true},replay:false};
    for (const row of sameFile) {
      if (row.proposal.base===base) selection.value[row.request_id]=[];
    }
  } else {
    if (chosen.value.length-sameFile.length>=batchLimit) {
      error.value=t('reviewDesk.limit');
      return;
    }
    // 同稿一次只批准一份。对读选择仅替换该稿勾选，其他稿件与依赖检查保持不变。
    for (const row of sameFile) selection.value[row.request_id]=[];
    selection.value[key]=[index];
    comparison.value=undefined;
  }
  focusId.value=key;
  await nextTick();
  const proposal=proposals.get(key);
  if (!proposal) return;
  proposal.open=true;
  const target=proposal.querySelector<HTMLElement>(`[data-edit="${index}"] input`) ?? proposal.querySelector('summary');
  target?.focus({preventScroll:true});
  target?.scrollIntoView?.({block:'center'});
}

function inspectReceipt(key: string) {
  const item = inbox.value?.items.find(row => row.request_id === key);
  if (!item || busy.value) return;
  focusId.value = key;
  void compare(item, item.status === 'committed' && item.impact?.kind === 'arc' && !item.impact.image_swap);
}

function applyChosen() {
  if (missing.value.length || duplicatePaths.value.length || chosen.value.length > batchLimit) return;
  const items = chosen.value;
  void run(async project => {
    const id = generation;
    const result = await applyBatch(project, items, selection.value);
    if (id !== generation) return;
    summary.value = result.items.map(row => ({
      ...row, path: items.find(item => item.request_id === row.request_id)?.proposal.path ?? '',
    }));
    if (result.items.some(row => row.status === 'committed')) void checkIndex();
    const store = useSceneStore();
    for (const row of result.items) {
      if (id !== generation) return;
      const item = items.find(i => i.request_id === row.request_id);
      if (item && row.status === 'committed') await refreshTarget(item, store);
    }
  }, 1);
}

function selectGroup(item: ChangeItem, event: Event) {
  selection.value[item.request_id] = (event.target as HTMLInputElement).checked
    ? item.proposal.edits.map((_, index) => index) : [];
}

async function refreshTarget(item: ChangeItem, store: ReturnType<typeof useSceneStore>) {
  if (item.impact?.kind === 'character') {
    bus.emit('character-reviewed', { project: props.project, id: item.proposal.path.split(':')[1] });
  } else if (item.impact?.kind === 'worldview') {
    bus.emit('worldview-reviewed',{project:props.project});
  } else if (item.impact?.kind === 'outline') {
    bus.emit('outline-refresh',{project:props.project});
  } else {
    await store.refreshReviewedStory(item.proposal.base);
  }
}

function review(item: ChangeItem, action: ReviewAction) {
  void run(async project => {
    const id = generation;
    const store = useSceneStore();
    const selected = action === 'apply' ? selection.value[item.request_id] : [];
    const result = await decide(project, item, action, selected);
    if (id === generation && result.status === 'committed') {
      void checkIndex();
      await refreshTarget(item, store);
    }
  }, 1, item);
}
</script>

<style scoped>
.sheet { width: min(94vw, 720px); max-height: 92dvh; overflow: auto; overflow-wrap: anywhere; }
textarea { display: block; width: 100%; box-sizing: border-box; }
.selection-panel { border-inline-start: 3px solid var(--spark-primary); padding: 12px; margin: 14px 0; background: var(--spark-revision-wash); }
.selection-head, .selection-row { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; justify-content: space-between; }
.selection-row { margin-top: 8px; }
.selection-panel [role=alert] { border-inline-start: 2px solid var(--spark-revision-cut); padding-inline-start: 10px; }
article.focused { border-inline-start: 3px solid var(--spark-primary); padding-inline-start: 12px; }
article { margin-top: 10px; border-top: 1px solid var(--spark-border); }
summary { cursor:pointer; font-size:.92em; padding-block:8px; }
.toolbar { display:flex; gap:10px; align-items:center; justify-content:space-between; flex-wrap:wrap; }
.reference {display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:6px;
  margin-block:8px;padding:6px 10px;border-inline-start:2px solid var(--spark-revision-mark);
  background:linear-gradient(100deg,var(--spark-revision-wash),transparent)}
.grant,.duration { display:flex; flex-wrap:wrap; align-items:center; gap:.55rem; padding:.45rem 0; }
.duration select { padding:.25em .5em; color:inherit; background:var(--background); border:1px solid var(--spark-revision-rule); border-radius:.45em; }
.grant { border-top:1px dashed var(--spark-revision-rule); }
.grant small { flex:1 1 8rem; }
.boundary { display:block; margin-block:.45em; color:var(--spark-text-muted); }
.access strong,.notice { color:var(--spark-revision-mark); }
.access[open],.notice { padding:8px 12px; background:linear-gradient(110deg,var(--spark-revision-wash),transparent); }
.proposal > summary { display:grid; align-items:baseline; grid-template-columns:auto minmax(0,1fr) auto; gap:3px 10px; padding:13px 0; }
.proposal > summary::-webkit-details-marker { display:none; }
.proposal > summary::before { content:'›'; font:18px/1 serif; transition:transform .18s; }
.proposal[open] > summary::before { transform:rotate(90deg); }
.proposal > summary strong { font-size:1.12em; }
.proposal > summary span { color:var(--spark-revision-mark); }
.proposal > summary small { grid-column:2 / -1; color:var(--spark-text-muted); }
.receipt { font-size:.9em; margin-bottom:10px; color:var(--spark-text-muted); }
@media(prefers-reduced-motion:reduce) { .proposal > summary::before { transition:none; } }
label { display: flex; align-items: start; gap: 10px; margin-bottom: 12px; }
del, ins { display: block; white-space: pre-wrap; padding: 5px 10px; }
del { background: color-mix(in srgb,var(--spark-revision-cut) 10%,transparent); }
ins { background: var(--spark-revision-wash); text-decoration: none; }
</style>
