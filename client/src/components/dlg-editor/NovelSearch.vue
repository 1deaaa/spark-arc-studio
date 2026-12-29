<template>
  <ui-button size="small" quaternary :disabled="!project" @pointerdown="capture" @click="showLookup(false)">
    <template #icon><ui-icon :component="Search" /></template>
    {{ t('novelSearch.open') }}
  </ui-button>
  <ui-button size="small" quaternary circle :disabled="!project" :aria-label="t('notes.overview')" @pointerdown="capture" @click="showLookup(true)">
    <template #icon><ui-icon :component="Users" /></template>
  </ui-button>
  <ui-button v-if="origin" size="small" secondary :loading="opening" :title="origin.path" @click="returnToDraft">
    {{ t('novelSearch.return') }}
  </ui-button>
  <ui-drawer :show="overview" width="min(92vw, 390px)" @update:show="show => { if (!opening) overview = show; }"
    @after-leave="focusMatch">
    <ui-drawer-content :title="t('notes.overview')" closable>
      <p v-if="error" role="alert">{{ t(error) }}</p>
      <NovelContinuity v-if="project && overview" :start-reader="startReader" :key="project" :project="project"
        :cut="readerCut"
        :chapter="scene.currentFilePath" :disabled="opening" :studying="!!study || !!terms" @open="openHit" @annotate="startNotes" @study="startIdentityStudy" />
    </ui-drawer-content>
  </ui-drawer>
  <ui-modal :show="visible" @update:show="show => { if (!editing && !opening && !working) visible = show; }"
    :auto-focus="false" @after-leave="focusMatch">
    <ui-card v-show="!review?.visible" class="lookup" :title="t(terms ? 'terms.title' : study ? 'revealStudy.title' : 'novelSearch.open')" role="dialog" aria-modal="true">
      <TermDesk v-if="terms && project" :key="terms.key" ref="termView" :project="project" :session="terms" :disabled="opening"
        :reviewing="!!review?.visible" @back="leaveTerms" @follow="terms=$event" @review="openReview" @open="openHit" />
      <RevealStudy v-else-if="study && project" @terms="terms=$event" ref="studyView" :project="project" :session="study" :word="query"
        :disabled="opening" @back="study = undefined" @open="openHit" @review="openReview" />
      <NovelNotes v-if="visible && project && !study && !terms" ref="notes" :key="project" :project="project" :chapter="scene.currentFilePath"
        :disabled="opening || busy" @open="openHit" @mode="mode = $event; error = ''" />
      <p v-if="error" role="alert">{{ t(error) }}</p>
      <template v-if="searching && !study && !terms">
        <form @submit.prevent="search()">
          <ui-input v-model:value="query" :placeholder="t('novelSearch.hint')" :maxlength="128" :disabled="opening" clearable />
          <ui-button type="primary" attr-type="submit" :disabled="!query.trim() || opening" :loading="busy">
            {{ t('novelSearch.find') }}
          </ui-button>
        </form>
        <div v-if="boundary" class="scope">
          <label>
            <input type="checkbox" v-model="limited" :disabled="opening" />
            {{ t(boundary.cursor ? 'readUntil.cursor' : 'readUntil.previous') }}
          </label>
          <small v-if="limited">{{ t('readUntil.scope', { path: boundary.path }) }}</small>
          <details v-if="limited && page && mode === 'search'">
            <summary>{{ t('readUntil.agent') }}</summary>
            <label v-if="page?.items.length">
              <input type="checkbox" v-model="offline" />
              {{ t('passageBrief.mode') }}
            </label>
            <p>{{ t(offline ? 'passageBrief.scope' : 'readUntil.contents') }}</p>
            <div v-if="offline" class="pick-list">
              <label v-for="(row,i) in page?.items" :key="i">
                <input type="checkbox" v-model="selectedEvidence" :value="i" />
                <span>{{ row.display_path }} · {{ row.line }}　{{ row.before }}<mark>{{ row.matched }}</mark>{{ row.after }}</span>
              </label>
            </div>
            <pre v-if="brief">{{ brief }}</pre>
            <UiButton size="small" :disabled="busy || opening || !brief" @click="copyBrief">{{ t('readUntil.copy') }}</UiButton>
          </details>
        </div>
        <div v-if="mode === 'search' && !limited" class="study-links">
          <button type="button" class="study-link" :disabled="busy || opening"
            @click="terms=page?.items.length && !history.length ? newTerms(query,page) : newTerms()">
            <BookOpenText :size="16" />{{ t(page?.items.length && !history.length ? 'terms.rename' : 'terms.title') }}
          </button>
          <button v-if="page && !history.length && page.items.length && (page.items.length > 1 || page.next_cursor)"
            type="button" class="study-link" :disabled="busy || opening" @click="study = newStudy(page)">
            <Eclipse :size="16" />{{ t('revealStudy.title') }}
          </button>
        </div>
        <template v-if="page">
          <p aria-live="polite">{{ t('novelSearch.count', { scanned: page.scanned, found: page.items.length }) }}</p>
          <p v-if="page.skipped.length">{{ t('novelSearch.skipped') }} {{ page.skipped.join(' · ') }}</p>
          <section v-for="(hit, index) in page.items" :key="index" class="result">
            <button type="button" class="hit"
              :disabled="opening || busy" @click="mode === 'pick' ? notes?.select(hit) : openHit(hit)">
              <small>{{ hit.display_path }} · {{ t('reviewDesk.location', { line: hit.line, column: hit.column }) }}</small>
              <span>{{ hit.before }}<mark>{{ hit.matched }}</mark>{{ hit.after }}</span>
            </button>
            <ui-button size="tiny" :disabled="opening || busy" @click="notes?.select(hit)">
              {{ t(mode === 'pick' ? 'notes.choose' : 'notes.add') }}
            </ui-button>
          </section>
        </template>
      </template>
      <template #footer>
        <ui-space justify="end">
          <ui-button v-if="!study && !terms && searching && history.length" :disabled="opening || busy" @click="search('previous')">{{ t('novelSearch.previous') }}</ui-button>
          <ui-button v-if="!study && !terms && searching && page?.next_cursor" :disabled="opening || busy" @click="search('next')">{{ t('novelSearch.more') }}</ui-button>
          <ui-button v-if="!editing" :disabled="opening || working" @click="visible = false">{{ t('manuscript.close') }}</ui-button>
        </ui-space>
      </template>
    </ui-card>
  </ui-modal>
  <ChangeReview v-if="project && ChangeReview" :key="project" ref="review" dialog-only :project="project" />
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { BookOpenText, Eclipse, Search, Users } from '@lucide/vue';
import { UiButton, UiCard, UiDrawer, UiDrawerContent, UiIcon, UiInput, UiModal, UiSpace } from '@/components/controls';
import RevealStudy from './RevealStudy.vue';
import { newStudy } from '@/services/revealStudy';
import NovelContinuity from './NovelContinuity.vue';
import TermDesk from './TermDesk.vue';
import { newTerms } from '@/services/termSheet';
import NovelNotes from './NovelNotes.vue';
import { useProjectStore } from '../stores/projectStore';
import { useSceneStore } from '../stores/sceneStore';
import { useFileStore } from '../stores/fileStore';
import { focusNovelRange, locateNovelHit, novelBodyOffset, novelSelection, restoreNovelSelection, resolveNovelHit, type NovelSelection, searchNovel, type NovelHit, type NovelNote, type NovelPage } from '@/services/novelSearch';
import { readingEvidence } from '@/services/readingEvidence';
import bus from '@/eventBus';

const props = defineProps<{ editor: HTMLElement | null; frame: HTMLElement | null }>();
const { t } = useI18n();
const projects = useProjectStore();
const files = useFileStore();
const scene = useSceneStore();
const project = computed(() => projects.currentProject);
const visible = ref(false);
const study = ref<ReturnType<typeof newStudy>>();
const studyView = ref<InstanceType<typeof RevealStudy>>();
const termView = ref<InstanceType<typeof TermDesk>>();
const terms = ref<ReturnType<typeof newTerms>>();
function leaveTerms() {
  const draft=terms.value;
  terms.value=draft?.origin ? {...newTerms(),saved:draft.origin,scope:draft.scope} : undefined;
}
const working = computed(() => studyView.value?.busy || termView.value?.busy);
type ReviewDialog = (typeof import('./ChangeReview.vue'))['default'];
const ChangeReview = shallowRef<ReviewDialog>();
const review = ref<InstanceType<ReviewDialog>>();
async function openReview(key: string) {
  const name = project.value;
  try {
    ChangeReview.value ??= (await import('./ChangeReview.vue')).default;
    await nextTick();
    if (name === project.value) review.value?.openProposal(key,'author');
  } catch { error.value = 'reviewDesk.unavailable'; }
}
const overview = ref(false);
watch(overview, () => { error.value = ''; });
const notes = ref<InstanceType<typeof NovelNotes>>();
const mode = ref<'search' | 'pick' | 'edit' | 'list'>('search');
const searching = computed(() => mode.value === 'search' || mode.value === 'pick');
const editing = computed(() => mode.value === 'edit' || mode.value === 'pick');
const query = ref('');
const error = ref('');
const page = ref<NovelPage>();
const cursor = ref('0:0');
const history = ref<string[]>([]);
const opening = ref(false);
const busy = ref(false);
let controller: AbortController | undefined;
let target: NovelHit | undefined;

type Bookmark = {
  path: string; unit?: string; top: number; selection: NovelSelection | null; body: string;
};
let pendingBookmark: Bookmark | undefined;
const boundary = shallowRef<{ path: string; token: string; cursor: boolean; unit: string; revision: string; at: number }>();
const readerCut = computed(() => {
  const limit = boundary.value;
  if (!overview.value || !limit?.cursor || limit.path !== scene.currentFilePath ||
      typeof scene.scriptData !== 'string' || scene.scriptData !== pendingBookmark?.body ||
      scene.savedStoryRevision() !== limit.revision || files.pathsByUnit.get(limit.unit) !== limit.path) return;
  return { unit: limit.unit, revision: limit.revision, at: limit.at, body: scene.scriptData };
});
const limited = ref(false);
const offline = ref(false);
const selectedEvidence = ref<number[]>([]);
watch([page, offline], () => { selectedEvidence.value = []; }, { flush:'sync' });
watch(page, () => { if (!page.value) offline.value = false; });
const brief = computed(() => {
  if (!limited.value || !boundary.value || !page.value || !project.value || mode.value !== 'search') return '';
  if (offline.value) {
    const evidence = readingEvidence(page.value, selectedEvidence.value, !!history.value.length);
    return evidence.excerpts.length ? t('passageBrief.prompt') + '\n' + JSON.stringify(evidence, null, 2) : '';
  }
  const args = { project_name: project.value, query: query.value, scope: 'novel', before: boundary.value.token };
  return t('readUntil.prompt') + '\n' + JSON.stringify(args, null, 2);
});

async function copyBrief() {
  const text = brief.value;
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
    bus.emit('toast', { type:'success', message:t('readUntil.copied') });
  } catch {
    bus.emit('toast', { type:'warning', message:t('readUntil.manual') });
  }
}
const origin = ref<Omit<Bookmark, 'body'> & { revision: string }>();

function capture() {
  pendingBookmark = undefined;
  const path = scene.currentFilePath;
  if (!path || !props.editor || !props.frame || typeof scene.scriptData !== 'string') return;
  const unit = [...files.pathsByUnit].find(([, current]) => current === path)?.[0];
  pendingBookmark = { path, unit, top: props.frame.scrollTop, body: scene.scriptData,
    selection: novelSelection(props.editor, scene.scriptData) };
}

function startIdentityStudy(session:ReturnType<typeof newStudy>) {
  if (study.value || terms.value || !overview.value) return;
  study.value = session;
  overview.value = false;
  visible.value = true;
}

async function startNotes(note?: NovelNote) {
  if (study.value || terms.value) return;
  overview.value = false;
  visible.value = true;
  if (note) {
    const name = project.value;
    await nextTick();
    if (name === project.value && visible.value) notes.value?.edit(note);
  }
}

const startReader = ref(false);
function openThreads(caret: NovelSelection) {
  capture();
  if (!pendingBookmark) return;
  pendingBookmark.selection = caret;
  showLookup(true, true);
}
function showLookup(isOverview: boolean, reader = false) {
  startReader.value = reader;
  if (!pendingBookmark || pendingBookmark.path !== scene.currentFilePath) capture();
  boundary.value = undefined;
  limited.value = false;
  const mark = pendingBookmark;
  if (mark?.unit && mark.body === scene.scriptData) {
    const revision = scene.savedStoryRevision();
    const at = mark.selection ? novelBodyOffset(mark.body, mark.selection.start) : 0;
    if (revision && at >= 0) {
      boundary.value = { path: mark.path, token: [mark.unit, revision, at].join(':'), cursor: !!mark.selection,
        unit: mark.unit, revision, at };
    }
  }
  if (isOverview) overview.value = true;
  else visible.value = true;
}

function restorePosition(bookmark: Bookmark | NonNullable<typeof origin.value>) {
  if (!props.editor || !props.frame || typeof scene.scriptData !== 'string') return false;
  if (!bookmark.selection) {
    props.frame.scrollTop = bookmark.top;
    return true;
  }
  const range = restoreNovelSelection(props.editor, scene.scriptData, bookmark.selection);
  if (!range) return false;
  focusNovelRange(props.editor, props.frame, range, bookmark.top);
  return true;
}

async function returnToDraft() {
  const saved = origin.value;
  const projectName = project.value;
  if (!saved || !projectName || opening.value) return;
  const start = scene.currentFilePath;
  const active = () => !disposed && project.value === projectName && origin.value === saved;
  const warn = (key: string) => {
    if (active()) bus.emit('toast', { type: 'warning', message: t(key) });
  };
  opening.value = true;
  try {
    if (!await scene.flushStorySave()) return warn('novelSearch.unsaved');
    if (!active() || scene.currentFilePath !== start) return;
    const path = saved.unit ? files.pathsByUnit.get(saved.unit) : saved.path;
    if (!path) return warn('novelSearch.stale');
    if (path !== start) await files.setCurrentFile(projectName, path, true);
    await nextTick();
    if (!active() || scene.currentFilePath !== path) return;
    if (scene.savedStoryRevision() !== saved.revision || !restorePosition(saved)) warn('novelSearch.changed');
    origin.value = undefined;
  } catch {
    warn('novelSearch.stale');
  } finally {
    opening.value = false;
  }
}

function reset() {
  controller?.abort();
  busy.value = false;
  history.value = [];
  page.value = undefined;
  error.value = '';
  cursor.value = '0:0';
}
watch([query, limited], reset);
watch(visible, show => { if (!show && !study.value && !terms.value) { reset(); mode.value = 'search'; } });
watch(project, () => {
  study.value = undefined;
  terms.value = undefined;
  reset();
  query.value = '';
  target = undefined;
  boundary.value = undefined;
  limited.value = false;
  pendingBookmark = origin.value = undefined;
  overview.value = visible.value = false;
});
let disposed = false;
onBeforeUnmount(() => { disposed = true; reset(); });

async function search(direction: 'previous' | 'next' | 'first' = 'first') {
  if (!project.value || !query.value.trim() || busy.value || opening.value) return;
  const next = direction === 'next' ? page.value?.next_cursor :
    direction === 'previous' ? history.value.at(-1) : '0:0';
  if (!next) return;
  controller = new AbortController();
  const { signal } = controller;
  busy.value = true;
  error.value = '';
  try {
    const bound = limited.value ? boundary.value : undefined;
    if (limited.value && (!bound || bound.path !== scene.currentFilePath ||
        pendingBookmark?.body !== scene.scriptData || !scene.savedStoryRevision())) {
      page.value = undefined;
      error.value = 'readUntil.stale';
      return;
    }
    const result = await searchNovel(project.value, query.value, next, signal, bound?.token);
    if (signal.aborted) return;
    if (direction === 'next') history.value.push(cursor.value);
    else if (direction === 'previous') history.value.pop();
    else history.value = [];
    cursor.value = next;
    page.value = result;
  } catch {
    if (!signal.aborted) {
      if (limited.value) page.value = undefined;
      error.value = limited.value ? 'readUntil.stale' : 'novelSearch.error';
    }
  } finally {
    if (!signal.aborted) busy.value = false;
  }
}

function matchRange(hit: NovelHit) {
  if (!props.editor || scene.currentFilePath !== hit.display_path ||
      scene.savedStoryRevision() !== hit.revision || typeof scene.scriptData !== 'string') return null;
  return locateNovelHit(props.editor, scene.scriptData, hit);
}

async function openHit(original: NovelHit, fromExcerpt = false) {
  const name = project.value;
  if (!name || opening.value) return;
  const startFile = scene.currentFilePath;
  const active = () => !disposed && name === project.value && (fromExcerpt || visible.value || overview.value);
  const pending = () => active() && scene.currentFilePath === startFile;
  const fail = (key: string) => {
    if (!active()) return;
    if (fromExcerpt) bus.emit('toast', { type: 'warning', message: t(key) });
    else error.value = key;
  };
  opening.value = true;
  try {
    if (scene.currentFilePath && !await scene.flushStorySave()) {
      return fail('novelSearch.unsaved');
    }
    if (!pending()) return;
    const hit = await resolveNovelHit(name, original);
    if (!pending()) return;
    if (!hit) return fail('novelSearch.changed');
    if (hit.unit_id && files.pathsByUnit.get(hit.unit_id) !== hit.display_path) {
      await files.loadFileTree(name, 'novel');
      if (!pending()) return;
      if (files.pathsByUnit.get(hit.unit_id) !== hit.display_path) return fail('novelSearch.stale');
    }
    // 保存完成后再绑定版本，避免把未保存的选区套在旧稿上。
    const revision = scene.savedStoryRevision();
    if (!fromExcerpt && !origin.value && revision && pendingBookmark &&
        pendingBookmark.path === startFile && pendingBookmark.body === scene.scriptData) {
      const { path, unit, selection, top } = pendingBookmark;
      origin.value = { path, unit, selection, top, revision };
    }
    await files.setCurrentFile(name, hit.display_path, true);
    await nextTick();
    if (!active()) return;
    if (!matchRange(hit)) return fail('novelSearch.stale');
    target = hit;
    if (fromExcerpt) return focusMatch();
    overview.value = visible.value = false;
  } catch {
    fail('novelSearch.stale');
  } finally {
    opening.value = false;
  }
}

defineExpose({ openThreads, openSource: (hit: NovelHit) => openHit(hit, true) });

function focusMatch() {
  if (visible.value || overview.value) return;
  const saved = pendingBookmark;
  pendingBookmark = undefined;
  if (!target && saved && saved.path === scene.currentFilePath && saved.body === scene.scriptData) {
    restorePosition(saved);
    return;
  }
  const range = target && matchRange(target);
  target = undefined;
  if (!range || !props.editor || !props.frame) return;
  focusNovelRange(props.editor, props.frame, range);
}
</script>

<style scoped>
.lookup { width: min(94vw, 640px); max-height: 86dvh; overflow: auto; overflow-wrap: anywhere; }
form { display: flex; gap: 8px; }
.result { display: flex; align-items: center; gap: 10px; border-top: 1px solid var(--spark-border); }
.hit { min-width: 0; display: grid; gap: 6px; width: 100%; text-align: left; padding: 12px 4px; border: 0;
  color: inherit; background: transparent; cursor: pointer; }
.hit:hover, .hit:focus-visible { background: color-mix(in srgb, currentColor 6%, transparent); }
.hit small { opacity: .75; }
.hit span { white-space: pre-wrap; line-height: 1.65; }
mark { background: var(--spark-revision-wash); color: var(--spark-revision-mark); }
.scope { display:grid; gap:4px; margin:10px 0; }
.scope summary { color:var(--spark-revision-mark); cursor:pointer; }
.scope pre { max-height:26dvh; overflow:auto; white-space:pre-wrap; overflow-wrap:anywhere; font:inherit; line-height:1.6; }
.pick-list { max-height:32dvh; overflow:auto; }
.pick-list label { padding:8px 0; border-bottom:1px dashed var(--spark-revision-rule); overflow-wrap:anywhere; }
.scope label { display:flex; align-items:center; gap:7px; cursor:pointer; }
.scope input { accent-color:var(--spark-revision-mark); }
.scope small { color:var(--spark-text-muted); }
.study-links { display:flex; flex-wrap:wrap; gap:4px 8px; }
.study-link { display: flex; gap: 7px; align-items: center; margin-top: 10px; padding: 8px 12px; color: var(--action-ink);
  background: var(--action-paper); border: 1px solid var(--action-edge); cursor: pointer; border-radius: 8px; font: inherit; }
</style>
