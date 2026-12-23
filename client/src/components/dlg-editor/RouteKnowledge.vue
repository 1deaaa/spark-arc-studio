<template>
  <details>
    <summary>{{ t('routeKnowledge.title') }} · {{ notes.length }}</summary>
    <n-space vertical>
      <n-text depth="3">{{ t('routeKnowledge.local') }}</n-text>
      <n-space align="center">
        <n-button size="small" :disabled="busy" @click="pin">{{ t(baseline ? 'routeFacts.replace' : 'routeFacts.pin') }}</n-button>
        <template v-if="baseline">
          <n-button text @click="unpin">{{ t('routeFacts.clear') }}</n-button>
          <n-text depth="3">A · {{ t('routeFacts.steps', { n: baseline.steps.length }) }}</n-text>
        </template>
      </n-space>
      <n-text v-if="baseline" depth="3">{{ t('routeFacts.hint') }}</n-text>
      <n-text v-if="!stored" type="warning">{{ t('fogHarbor.unavailable') }}</n-text>
      <details v-if="staleNotes.length">
        <summary>{{ t('routeFacts.stale') }} · {{ staleNotes.length }}</summary>
        <p>{{ t('routeFacts.staleTip') }} · {{ previousVersion?.slice(0, 10) }}</p>
        <section v-for="note in staleNotes" :key="noteKey(note)">
          <strong>{{ note.character }} · {{ note.fact }}</strong>
          <div>{{ t(`routeFacts.${note.perspective ?? 'belief'}`) }} · {{ t(`routeKnowledge.${note.kind}`) }} · {{ note.basis }}</div>
          <code>{{ note.address.join(' / ') }}</code>
        </section>
      </details>
      <details v-if="tracked.length">
        <summary>{{ t('routeKnowledge.tracked') }} · {{ tracked.length }}</summary>
        <p>{{ t('routeKnowledge.reviewTip') }}</p>
        <section v-for="{ issue, matching, candidate } in tracked" :key="JSON.stringify([issue.revision, issue.step, issue.evidence, issue.trace])">
          <strong>{{ t(`routeFacts.${issue.evidence.perspective ?? 'belief'}`) }} · {{ issue.evidence.character }} · {{ issue.evidence.fact }}</strong>
          <div :title="issue.revision">
            {{ issue.revision.slice(0, 10) }} · #{{ issue.step + 1 }} · {{ issue.evidence.basis }}
          </div>
          <n-button v-if="matching" size="tiny" @click="emit('seek', issue.step)">{{ t('routeReplay.locate') }}</n-button>
          <n-text v-else depth="3">{{ t('routeReplay.changed') }}</n-text>
          <div v-if="issue.resolution" :title="issue.resolution.revision">
            {{ t('routeKnowledge.closed') }} · {{ issue.resolution.revision.slice(0, 10) }}
            · #{{ (issue.resolution.evidence.evidence_step ?? 0) + 1 }} · {{ issue.resolution.evidence.basis }}
          </div>
          <div v-else-if="candidate">
            {{ candidate.evidence.basis }}
            <n-button size="tiny" @click="closeIssue(issue)">{{ t('routeKnowledge.resolve') }}</n-button>
          </div>
          <n-button text @click="forget(issue)">{{ t('routeKnowledge.forget') }}</n-button>
        </section>
      </details>
      <details v-if="candidates.length">
        <summary>{{ t('routeKnowledge.recheck') }} · {{ candidates.length }}</summary>
        <p>{{ t('routeKnowledge.recheckTip') }} · {{ retestedFrom?.slice(0, 10) }}</p>
        <section v-for="{ step, note } in candidates" :key="noteKey(note)">
          <n-button text @click="emit('seek', step)">#{{ step + 1 }} · {{ note.character }} · {{ note.fact }}</n-button>
          <div>{{ t(`routeKnowledge.${note.kind}`) }} · {{ note.basis }}</div>
          <n-button size="tiny" :disabled="step !== index" @click="prefill(note)">
            {{ t('routeKnowledge.prefill') }}
          </n-button>
        </section>
      </details>
      <template v-if="cursor">
        <n-input v-model:value="character" :placeholder="t('routeKnowledge.character')" :maxlength="64" />
        <n-input v-model:value="fact" :placeholder="t('routeKnowledge.fact')" :maxlength="128" />
        <n-select v-model:value="kind" :options="options" />
        <n-select v-model:value="perspective" :options="perspectiveOptions" />
        <n-checkbox v-if="kind !== 'exception'" v-model:checked="scoped">{{ t('routeFacts.scoped') }}</n-checkbox>
        <n-input v-model:value="basis" :placeholder="t('routeKnowledge.basis')" :maxlength="512" />
        <n-button :disabled="!character.trim() || !fact.trim() || (kind === 'exception' && !basis.trim())"
          @click="add">{{ t(editing ? 'common.save' : 'routeKnowledge.add') }}</n-button>
        <n-button v-if="editing" text @click="cancelEdit">{{ t('common.cancel') }}</n-button>
        <div v-for="note in here" :key="noteKey(note)">
          {{ t(`routeFacts.${note.perspective ?? 'belief'}`) }} · {{ note.character }} · {{ note.fact }} · {{ t(`routeKnowledge.${note.kind}`) }} {{ note.basis }}
          <n-text v-if="note.prefix" depth="3">{{ t('routeFacts.scoped') }}</n-text>
          <n-button size="tiny" @click="prefill(note, true)">{{ t('common.edit') }}</n-button>
          <n-button size="tiny" :disabled="busy" @click="check(0, note)">{{ t('routeFacts.preview') }}</n-button>
          <n-button size="tiny" @click="change(notes.filter(item => item !== note))">{{ t('routeKnowledge.remove') }}</n-button>
        </div>
      </template>
      <section v-if="removal">
        <strong>{{ t('routeFacts.preview') }} · {{ removal.note.character }} · {{ removal.note.fact }}</strong>
        <p>{{ t('routeFacts.previewTip') }}</p>
        <RouteImpacts :items="removal.items" :baseline="removal.source" :steps="steps" @seek="emit('seek', $event)" />
        <n-space>
          <n-button size="small" type="error" @click="change(notes.filter(item => item !== removal?.note))">
            {{ t('routeKnowledge.remove') }}
          </n-button>
          <n-button size="small" @click="invalidate">{{ t('common.cancel') }}</n-button>
        </n-space>
      </section>
      <n-button :loading="busy" :disabled="!notes.length && !baseline" @click="check(0)">{{ t(baseline ? 'routeFacts.compare' : 'routeKnowledge.run') }}</n-button>
      <template v-if="notes.length">
        <n-text depth="3">{{ t('routeFacts.packTip') }}</n-text>
        <n-space>
          <n-button size="small" :disabled="busy" @click="copyFacts('current')">{{ t('routeFacts.copyCurrent') }}</n-button>
          <n-button v-if="baseline" size="small" :disabled="busy" @click="copyFacts('common')">{{ t('routeFacts.copyCommon') }}</n-button>
        </n-space>
        <n-text v-if="copied" type="success" role="status">{{ t('routeFacts.copied', { n: copied }) }}</n-text>
      </template>
      <n-text v-if="error" type="error">{{ t(error) }}</n-text>
      <template v-if="page">
        <RouteImpacts v-if="page.impacts && baseline" :items="page.impacts" :baseline="baseline"
          :steps="steps" @seek="emit('seek', $event)" />
        <n-text>{{ t('routeKnowledge.summary', { conflicts: page.conflicts, unknowns: page.unknowns }) }}</n-text>
        <n-text v-if="!findings.length" depth="3">{{ t('routeKnowledge.none') }}</n-text>
        <div v-for="{ step, item } in findings" :key="JSON.stringify([step, item.perspective, item.character, item.fact])">
          <n-text depth="3">{{ t(`routeFacts.${item.perspective ?? 'belief'}`) }}</n-text>
          <n-button text @click="emit('seek', step)">#{{ step + 1 }} · {{ item.character }} · {{ item.fact }}</n-button>
          <n-text :type="item.result === 'conflict' ? 'error' : 'default'">
            {{ t(`routeKnowledge.result_${item.result}`) }} {{ item.exception }}
          </n-text>
          <n-button v-if="item.first_step != null" size="tiny" @click="emit('seek', item.first_step)">
            {{ t('routeFacts.first') }} #{{ item.first_step + 1 }}
          </n-button>
          <div v-if="item.evidence_step !== null">
            <n-button size="tiny" @click="emit('seek', item.evidence_step)">
              {{ t('routeKnowledge.source') }} #{{ item.evidence_step + 1 }}
            </n-button> {{ item.basis }}
          </div>
          <template v-if="item.result === 'conflict'">
            <p>{{ t('routeKnowledge.fix') }}</p>
            <n-button v-if="trace" size="small" @click="track(step, item)">{{ t('routeKnowledge.track') }}</n-button>
          </template>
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
import { NButton, NCheckbox, NInput, NSelect, NSpace, NText } from 'naive-ui';
import RouteImpacts from './RouteImpacts.vue';
import type { Impact, WritingScope } from '@/services/routeKnowledge';
import { useSceneStore } from '../stores/sceneStore';
import type { ReplayCursor, ReplayStep } from '@/services/arcReplay';
import { matchesReview, readReviews, resolutionFor, sameFinding, type Review } from '@/services/routeReview';
import { type Evidence, addressOf, requestReplay, kinds, noteCache, noteKey, readNotes, perspectives, type Perspective, type RouteSample, type KnowledgeNote, type KnowledgePage } from '@/services/routeKnowledge';
import { buildCreativeCacheKey, loadCreativeCache, saveCreativeCache } from '@/utils/creativeLocalCache';

const props = defineProps<{ previousVersion?: string; retestedFrom?: string; trace?: string; revision: string; steps: ReplayStep[]; index: number; cursors: ReplayCursor[] }>();
const emit = defineEmits<{ seek: [step: number] }>();
const { t } = useI18n();
const store = useSceneStore();
const identity = store._currentStoryIdentity()!;
const key = noteCache(identity.key, props.revision);
const stored = ref(true);
const notes = ref(readNotes(identity.key, props.revision));
const staleNotes = computed(() => props.previousVersion && props.previousVersion !== props.revision && !props.retestedFrom
  ? readNotes(identity.key, props.previousVersion) : []);
const removal = ref<{ note: KnowledgeNote; source: RouteSample; items: Impact[] } | null>(null);
const pinKey = buildCreativeCacheKey('route-baseline', encodeURIComponent(identity.key), props.revision);
const saved = loadCreativeCache<RouteSample>(pinKey);
const baseline = ref<RouteSample | null>(saved?.revision === props.revision && Array.isArray(saved.steps) &&
  Array.isArray(saved.notes) ? saved : null);

function pin() {
  invalidate();
  baseline.value = { format: 'sparkarc.route.v1', revision: props.revision, steps: [...props.steps], notes: [...notes.value] };
  if (!saveCreativeCache(pinKey, baseline.value)) error.value = 'fogHarbor.unavailable';
}

function unpin() {
  invalidate();
  baseline.value = null;
  if (!saveCreativeCache(pinKey, null)) error.value = 'fogHarbor.unavailable';
}
const priorNotes = computed(() => props.retestedFrom && props.retestedFrom !== props.revision
  ? readNotes(identity.key, props.retestedFrom) : []);
const candidates = computed(() => {
  if (!priorNotes.value.length) return [];
  const existing = new Set(notes.value.map(noteKey));
  const visits = new Map<string, number>();
  props.cursors.forEach((cursor, index) => {
    const address = JSON.stringify(addressOf(cursor));
    if (!visits.has(address)) visits.set(address, index);
  });
  // 例外只属于原稿的特定访问。其余标注需作者对照新版台词逐一确认。
  return priorNotes.value.flatMap(note => {
    const step = visits.get(JSON.stringify(note.address));
    if (step === undefined || note.kind === 'exception' || note.prefix || existing.has(noteKey(note))) return [];
    existing.add(noteKey(note));
    return [{ step, note }];
  });
});
const editing = ref('');
function prefill(note: KnowledgeNote, edit = false) {
  editing.value = edit ? noteKey(note) : '';
  character.value = note.character;
  fact.value = note.fact;
  kind.value = note.kind;
  perspective.value = note.perspective ?? 'belief';
  scoped.value = !!note.prefix;
  basis.value = note.basis;
}

function cancelEdit() {
  editing.value = character.value = fact.value = basis.value = '';
  kind.value = 'requires';
  perspective.value = 'belief';
  scoped.value = false;
}

const character = ref('');
const fact = ref('');
const basis = ref('');
const kind = ref<KnowledgeNote['kind']>('requires');
const perspective = ref<Perspective>('belief');
const scoped = ref(false);
const perspectiveOptions = computed(() => perspectives.map(value => ({ value, label: t(`routeFacts.${value}`) })));
const options = computed(() => kinds.map(value => ({ value, label: t(`routeKnowledge.${value}`) })));
const cursor = computed(() => props.cursors[props.index]);
const here = computed(() => {
  if (!cursor.value) return [];
  const address = JSON.stringify(addressOf(cursor.value));
  return notes.value.filter(note => JSON.stringify(note.address) === address &&
    (!note.prefix || JSON.stringify(note.prefix) === JSON.stringify(props.steps.slice(0, props.index))));
});
const error = ref('');
const copied = ref(0);
const busy = ref(false);
const page = ref<KnowledgePage | null>(null);
const findings = computed(() => page.value?.stops.flatMap(stop =>
  stop.observations.map(item => ({ step: stop.step, item }))) ?? []);
const reviewKey = buildCreativeCacheKey('route-reviews', encodeURIComponent(identity.key));
const reviews = ref(readReviews(loadCreativeCache(reviewKey)));
const route = computed(() => ({ revision: props.revision, steps: props.steps, trace: props.trace ?? '' }));
const tracked = computed(() => reviews.value.map(issue => ({
  issue, matching: matchesReview(issue, route.value), candidate: resolutionFor(issue, route.value, page.value),
})));

function updateReviews(next: Review[]) {
  if (!saveCreativeCache(reviewKey, next)) {
    error.value = 'fogHarbor.unavailable';
    return;
  }
  reviews.value = next;
  error.value = '';
}

function track(step: number, evidence: Evidence) {
  const issue = { ...route.value, step, evidence };
  if (reviews.value.some(item => sameFinding(item, issue))) return;
  if (reviews.value.length >= 16) {
    error.value = 'routeKnowledge.full';
    return;
  }
  updateReviews([...reviews.value, issue]);
}

function closeIssue(issue: Review) {
  const resolution = resolutionFor(issue, route.value, page.value);
  if (resolution) updateReviews(reviews.value.map(item => item === issue ? { ...item, resolution } : item));
}

function forget(issue: Review) {
  updateReviews(reviews.value.filter(item => item !== issue));
}

let controller: AbortController | undefined;

function invalidate() {
  controller?.abort();
  removal.value = null;
  copied.value = 0;
  page.value = null;
  error.value = '';
  busy.value = false;
}
watch(() => props.steps, invalidate);
watch([() => props.index, () => props.steps], () => {
  copied.value = 0;
  if (busy.value) invalidate();
  if (editing.value) cancelEdit();
  else basis.value = '';
});
onBeforeUnmount(invalidate);

function change(next: KnowledgeNote[]) {
  invalidate();
  if (next.length > 128) {
    error.value = 'routeKnowledge.limit';
    return;
  }
  notes.value = next;
  if (editing.value) cancelEdit();
  stored.value = saveCreativeCache(key, next);
}

function add() {
  if (!cursor.value) return;
  const note: KnowledgeNote = {
    character: character.value.trim(), fact: fact.value.trim(), basis: basis.value.trim(),
    kind: kind.value, address: addressOf(cursor.value),
  };
  if (perspective.value !== 'belief') note.perspective = perspective.value;
  if (note.kind === 'exception' || scoped.value) note.prefix = props.steps.slice(0, props.index);
  if (editing.value && editing.value !== noteKey(note) && notes.value.some(item => noteKey(item) === noteKey(note))) {
    error.value = 'routeFacts.duplicate';
    return;
  }
  const retained = notes.value.filter(item => noteKey(item) !== noteKey(note) && noteKey(item) !== editing.value);
  if (note.address.length > 128 || (note.kind === 'requires' && retained.filter(item =>
    item.kind === 'requires' && JSON.stringify(item.address) === JSON.stringify(note.address)).length >= 8)) {
    error.value = 'routeKnowledge.limit';
    return;
  }
  change([...retained, note]);
}

async function copyFacts(scope: WritingScope) {
  if (busy.value) return;
  copied.value = 0;
  error.value = '';
  controller = new AbortController();
  const { signal } = controller;
  busy.value = true;
  try {
    // 仅截至作者当前看到的台词，不让录制中尚未回看的后文进入写作上下文。
    const report = await requestReplay(identity.projectName, identity.filePath, {
      format: 'sparkarc.route.v1', revision: props.revision, steps: props.steps.slice(0, props.index),
      notes: notes.value, baseline: baseline.value ?? undefined, writing_scope: scope,
    }, 0, 1, signal);
    if (signal.aborted) return;
    const pack = report.writing;
    if (!pack || pack.scope !== scope || pack.revision !== props.revision || pack.through_step > props.index ||
      (scope === 'common' && (pack.current.length || pack.uncertain.length))) {
      error.value = 'routeKnowledge.mismatch';
      return;
    }
    const count = pack.current.length + pack.shared.length + pack.uncertain.length;
    if (!count) {
      error.value = 'routeFacts.noFacts';
      return;
    }
    await navigator.clipboard.writeText(JSON.stringify(pack, null, 2));
    if (!signal.aborted) copied.value = count;
  } catch {
    if (!signal.aborted) error.value = 'routeFacts.copyFailed';
  } finally {
    if (!signal.aborted) busy.value = false;
  }
}

async function check(offset: number, omit?: KnowledgeNote) {
  invalidate();
  controller = new AbortController();
  const { signal } = controller;
  busy.value = true;
  try {
    const source: RouteSample = {
      format: 'sparkarc.route.v1', revision: props.revision, steps: props.steps, notes: notes.value,
    };
    const report = await requestReplay(identity.projectName, identity.filePath, {
      ...source, notes: omit ? notes.value.filter(note => note !== omit) : notes.value,
      baseline: omit ? source : baseline.value ?? undefined,
    }, offset, 50, signal);
    if (signal.aborted) return;
    if (report.revision !== props.revision || report.state === 'invalid' || report.state === 'stale' ||
        report.stops.some(stop => !props.cursors[stop.step] ||
          JSON.stringify(stop.address) !== JSON.stringify(addressOf(props.cursors[stop.step])))) {
      error.value = 'routeKnowledge.mismatch';
    } else if (omit && report.impacts) {
      const items = report.impacts.filter(item => item.character === omit.character && item.fact === omit.fact &&
        item.perspective === (omit.perspective ?? 'belief'));
      removal.value = { note: omit, source, items };
    } else if (omit) {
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
section { margin-block: 12px; overflow-wrap: anywhere; }
p { margin: 4px 0; }
</style>
