<template>
  <section v-if="edits.length" class="passages">
    <button type="button" class="toggle" :aria-expanded="expanded" :disabled="disabled && !!trial" @click="toggle">
      <BookOpenText :size="16" /> {{ t('reviewDesk.checkPassages') }} <ChevronDown :size="15" />
    </button>
    <div v-if="expanded" class="reading">
      <small>{{ t('reviewDesk.literalOnly') }} {{ t('reviewDesk.passageHint') }}</small>
      <div class="tools">
        <select v-if="edits.length > 1" v-model.number="index" :disabled="opening || !!trial"
          :aria-label="t('reviewDesk.checkPassages')" @change="pick(preferred)">
          <option v-for="(edit, i) in edits" :key="i" :value="i">{{ i + 1 }} · {{ props.lookup?.edits[i]?.label || short(edit.search) }}</option>
        </select>
        <button v-for="term in terms" :key="term.label" type="button" :disabled="opening || !!trial"
          :title="term.value" :aria-pressed="query === term.value" @click="pick(term.value)">
          {{ t(term.label) }} · {{ short(term.value) }}
        </button>
      </div>
      <form @submit.prevent="find('first')">
        <input v-model="query" :aria-label="t('reviewDesk.checkPassages')" :disabled="opening || !!trial" @input="reset" />
        <UiButton size="small" attr-type="submit" :disabled="!valid || opening || !!trial" :loading="loading">{{ t('novelSearch.find') }}</UiButton>
      </form>
      <small v-if="!valid">{{ t('reviewDesk.shortPhrase') }}</small>
      <p v-if="error" role="alert">{{ t(error) }}</p>
      <template v-if="page">
        <small role="status">{{ t('novelSearch.count', { scanned: page.scanned, found: page.items.length }) }}</small>
        <small v-if="page.next_cursor && !page.items.length">{{ t('novelSearch.continueHint') }}</small>
        <details v-if="skipped.length">
          <summary>{{ t('novelSearch.skippedThrough') }} · {{ skipped.length }}</summary>
          <div v-for="name in skipped" :key="name">{{ name }}</div>
        </details>
        <div v-for="[path, hits] in groups" :key="path" class="chapter">
          <header>
            <strong>{{ t(hits[0].format === 'arc' ? 'ideaStage.script' : 'ideaStage.novel') }} · {{ hits[0].display_path }}</strong>
            <button v-if="writer && hits[0].unit_id && format === hits[0].format" type="button"
              :disabled="disabled || opening || loading || !!trial" @click="open(hits[0])">{{ t('chatActivity.openCurrent') }}</button>
          </header>
          <small v-if="trial?.path === path">{{ t('reviewDesk.pickPassages') }}</small>
          <div v-for="hit in hits" :key="hit.offset">
            <small v-if="hit.arc" class="route">
              <span>{{ hit.arc.scene }}</span>
              <span v-for="(choice, depth) in hit.arc.choices" :key="depth">› {{ choice }}</span>
              <b>{{ hit.arc.speaker || t(hit.arc.kind === 'option' ? 'reviewDesk.branchOption' : 'reviewDesk.sceneIntro') }}</b>
            </small>
            <label v-if="trial?.path === path && editable(hit)" class="option">
              <input type="checkbox" v-model="trial.offsets" :value="hit.offset" :disabled="disabled" />
              <span>{{ hit.before }}<template v-if="trial.offsets.includes(hit.offset)"><del>{{ hit.matched }}</del><ins>{{ change.replacement }}</ins></template><mark v-else>{{ hit.matched }}</mark>{{ hit.after }}</span>
            </label>
            <p v-else>{{ hit.before }}<mark>{{ hit.matched }}</mark>{{ hit.after }}</p>
          </div>
          <div v-if="trial?.path === path" class="tools">
            <UiButton size="small" :disabled="disabled || !trial.offsets.length" @click="submit(hits)">
              {{ t('reviewDesk.submitPassages', { count: trial.offsets.length }) }}
            </UiButton>
            <button type="button" :disabled="disabled" @click="trial = undefined">{{ t('common.cancel') }}</button>
          </div>
          <button v-else-if="!trial && eligible(hits)" type="button" :disabled="disabled || opening || loading"
            @click="trial = { path, offsets: [] }">{{ t(hits[0].format === 'arc' ? 'reviewDesk.tryDialogue' : 'reviewDesk.tryChapter') }}</button>
        </div>
        <div class="tools">
          <button v-if="history.length" type="button" :disabled="opening || loading || !!trial" @click="find('previous')">{{ t('novelSearch.previous') }}</button>
          <button v-if="page.next_cursor" type="button" :disabled="opening || loading || !!trial" @click="find('next')">{{ t('novelSearch.more') }}</button>
        </div>
      </template>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef } from 'vue';
import { useI18n } from 'vue-i18n';
import { BookOpenText, ChevronDown } from '@lucide/vue';
import { UiButton } from '@/components/controls';
import type { ChangeItem, SettingFollowup } from '@/services/changes';
import { useSearchPages } from './useSearchPages';
import { searchManuscripts, type ManuscriptHit, type ManuscriptPage } from '@/services/novelSearch';

type Phrase = {search:string;replacement:string;label?:string};
const props = defineProps<{
  project:string; disabled?:boolean; item?:ChangeItem; writer?:boolean;
  phrases?:Record<number,Phrase>; lookup?:{name:string;edits:Phrase[]};
}>();
const emit = defineEmits<{ opened: []; submit: [data: SettingFollowup] }>();
const { t } = useI18n();
const setting=computed(()=>['character','worldview','outline'].includes(props.item?.impact?.kind ?? ''));
const edits = computed(() => props.item?.proposal.edits ?? props.lookup?.edits ?? []);
const index = ref(0);
const phrase=computed(()=>props.phrases?.[index.value]);
const preferred=computed(()=>phrase.value?.search ?? edits.value[index.value].search);
const terms = computed(() => [
  { label: 'reviewDesk.oldPhrase', value: phrase.value?.search || '' },
  { label: 'reviewDesk.newPhrase', value: phrase.value?.replacement || '' },
  { label: setting.value ? 'reviewDesk.beforeEdit' : 'reviewDesk.oldPhrase', value: edits.value[index.value].search },
  { label: setting.value ? 'reviewDesk.afterEdit' : 'reviewDesk.newPhrase', value: edits.value[index.value].replacement },
  { label: 'reviewDesk.byName', value: props.item?.impact?.character_name || props.lookup?.name || '' },
].filter(term => term.value.trim()));
const short = (word: string) => Array.from(word).length > 14 ? Array.from(word).slice(0, 14).join('') + '…' : word;
const trial = ref<{ path: string; offsets: number[] }>();

function editable(hit: ManuscriptHit) {
  if (hit.matched !== change.value.search) return false;
  if (hit.format === 'novel') return true;
  const arc = hit.arc;
  return !!arc && arc.kind === 'dialogue' && !!arc.speaker && arc.ordinal !== null &&
    hit.offset >= arc.start && hit.offset + Array.from(hit.matched).length <= arc.start + arc.length;
}

function eligible(hits: ManuscriptHit[]) {
  return !props.lookup && setting.value && props.item?.status === 'committed' && props.item.selected?.length === edits.value.length &&
    query.value === change.value.search && hits.some(editable);
}

function submit(hits: ManuscriptHit[]) {
  const choice = trial.value;
  if (!props.item || props.disabled || !choice?.offsets.length || !eligible(hits) || hits[0].path !== choice.path) return;
  const selected = hits.filter(hit => editable(hit) && choice.offsets.includes(hit.offset));
  if (selected.length !== choice.offsets.length) return;
  const { search, replacement } = change.value;
  const common = {
    path: choice.path, base: hits[0].revision, requires: [props.item.request_id] as [string],
    group: props.item.impact?.kind==='character'
      ? t('reviewDesk.profileGroup', { name: short(props.item.impact.character_name || '') })
      : t(props.item.impact?.kind==='outline' ? 'reviewDesk.outlineLabel' : 'reviewDesk.worldLabel'),
  };
  if (hits[0].format === 'novel') {
    emit('submit', { ...common, format: 'novel',
      edits: selected.map(hit => ({ search, replacement, offset: hit.offset })) });
    return;
  }
  const lines: Extract<SettingFollowup, { format: 'arc' }>['edits'] = [];
  for (const hit of selected) {
    const arc = hit.arc;
    if (!arc?.speaker || arc.ordinal === null) return;
    lines.push({ search, replacement, offset: hit.offset - arc.start, speaker: arc.speaker,
      scene: arc.scene, scene_index: arc.scene_index, ordinal: arc.ordinal, choices: arc.choices });
  }
  emit('submit', { ...common, format: 'arc', edits: lines });
}

const expanded = ref(false);
const loading = ref(false);
const opening = ref(false);
const query = ref('');
const change=computed(()=>phrase.value?.search===query.value ? phrase.value : edits.value[index.value]);
const valid = computed(() => !!query.value.trim() && Array.from(query.value).length <= 128);
const { page, history, skipped, resetPages, pageCursor, accept } = useSearchPages<ManuscriptPage>();
const error = ref('');
const files = shallowRef<ReturnType<typeof import('@/components/stores/fileStore').useFileStore>>();
const format = computed(() => files.value?.activeFormatFilter);
const groups = computed(() => {
  const result = new Map<string, ManuscriptHit[]>();
  for (const hit of page.value?.items || []) {
    if (!result.has(hit.path)) result.set(hit.path, []);
    result.get(hit.path)!.push(hit);
  }
  return result;
});
let controller: AbortController | undefined;
onBeforeUnmount(() => controller?.abort());

function reset() {
  controller?.abort();
  trial.value = undefined;
  resetPages();
  error.value = '';
  loading.value = opening.value = false;
}

function toggle() {
  expanded.value = !expanded.value;
  if (!expanded.value) return reset();
  pick(query.value || preferred.value);
}

function pick(word: string) {
  reset();
  query.value = word;
  if (valid.value) void find('first');
}

async function find(direction: 'first' | 'previous' | 'next') {
  if (!valid.value || opening.value || loading.value || trial.value) return;
  const next = pageCursor(direction);
  if (!next) return;
  controller?.abort();
  const { signal } = controller = new AbortController();
  loading.value = true;
  error.value = '';
  try {
    const result = await searchManuscripts(props.project, query.value, next, signal, { scope: 'all' });
    if (signal.aborted) return;
    accept(direction, next, result);
    if (props.writer && !files.value && result.items.length) {
      const { useFileStore } = await import('@/components/stores/fileStore');
      if (!signal.aborted) files.value = useFileStore();
    }
  } catch {
    if (!signal.aborted) error.value = 'novelSearch.error';
  } finally {
    if (!signal.aborted) loading.value = false;
  }
}

async function open(hit: ManuscriptHit) {
  if (props.disabled || !props.writer || opening.value || !files.value || !hit.unit_id || !controller) return;
  const { signal } = controller;
  opening.value = true;
  error.value = '';
  try {
    const target = { path: hit.display_path, revision: hit.revision, unitId: hit.unit_id };
    const ok = await files.value.openVerifiedManuscript(props.project, target, signal);
    if (signal.aborted) return;
    if (ok) emit('opened');
    else error.value = 'chatActivity.openFailed';
  } catch {
    if (!signal.aborted) error.value = 'chatActivity.openFailed';
  } finally {
    if (!signal.aborted) opening.value = false;
  }
}
</script>

<style scoped>
.passages { margin-block: 6px 12px; font-size: .94em; }
.toggle, header, form, .tools { display: flex; align-items: center; gap: 6px 12px; flex-wrap: wrap; }
header { justify-content: space-between; }
button { cursor: pointer; color: var(--spark-revision-mark); padding-block: 6px; }
button:hover, button[aria-pressed=true] { text-decoration: underline; text-underline-offset: 4px; }
button:disabled { opacity: .6; cursor: default; }
.toggle[aria-expanded=true] svg:last-child { transform: rotate(180deg); }
.reading { border-inline-start: 2px solid var(--spark-revision-mark); padding: 8px 14px;
  background: linear-gradient(110deg,var(--spark-revision-wash), transparent 72%); }
small { display: block; color: var(--spark-text-muted); margin-block: 6px; }
input, select { min-width: 0; max-width: 100%; background: var(--spark-bg); color: inherit; padding: 6px 8px;
  border: 1px solid var(--spark-border); border-radius: 6px; }
form input { flex: 1; }
.option { display: flex; gap: 10px; align-items: baseline; line-height: 1.8; padding-block: 6px; cursor: pointer; }
.option span { white-space: pre-wrap; min-width: 0; }
.option input { flex: none; accent-color: var(--spark-primary); }
del { color: var(--spark-revision-cut); margin-inline-end: 4px; }
ins { color: var(--spark-revision-mark); background: var(--spark-revision-wash); text-underline-offset: 3px; }
.route { display: flex; flex-wrap: wrap; align-items: baseline; gap: 3px 8px; margin-block: 12px 0; }
.route b { color: var(--spark-revision-mark); font-weight: 500; }
.chapter { border-top: 1px solid var(--spark-border); padding-block: 6px; }
p { white-space: pre-wrap; line-height: 1.8; margin: 6px 0; }
mark { color: inherit; background: var(--spark-revision-wash); border-bottom: 1px solid var(--spark-revision-mark); }
@media (prefers-reduced-motion:no-preference) {
  .toggle svg { transition: transform .18s ease; }
  .reading { animation: unfold .2s ease-out; }
  @keyframes unfold { from { opacity: 0; transform: translateY(-3px); } }
}
</style>
