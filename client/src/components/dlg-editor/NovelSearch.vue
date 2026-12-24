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
      <NovelContinuity v-if="project && overview" :key="project" :project="project"
        :chapter="scene.currentFilePath" :disabled="opening" @open="openHit" />
    </ui-drawer-content>
  </ui-drawer>
  <ui-modal :show="visible" @update:show="show => { if (!editing && !opening) visible = show; }"
    :auto-focus="false" @after-leave="focusMatch">
    <ui-card class="lookup" :title="t('novelSearch.open')" role="dialog" aria-modal="true">
      <NovelNotes v-if="visible && project" ref="notes" :key="project" :project="project" :chapter="scene.currentFilePath"
        :disabled="opening || busy" @open="openHit" @mode="mode = $event; error = ''" />
      <p v-if="error" role="alert">{{ t(error) }}</p>
      <template v-if="searching">
        <form @submit.prevent="search()">
          <ui-input v-model:value="query" :placeholder="t('novelSearch.hint')" :maxlength="128" :disabled="opening" clearable />
          <ui-button type="primary" attr-type="submit" :disabled="!query.trim() || opening" :loading="busy">
            {{ t('novelSearch.find') }}
          </ui-button>
        </form>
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
          <ui-button v-if="searching && history.length" :disabled="opening || busy" @click="search('previous')">{{ t('novelSearch.previous') }}</ui-button>
          <ui-button v-if="searching && page?.next_cursor" :disabled="opening || busy" @click="search('next')">{{ t('novelSearch.more') }}</ui-button>
          <ui-button v-if="!editing" :disabled="opening" @click="visible = false">{{ t('manuscript.close') }}</ui-button>
        </ui-space>
      </template>
    </ui-card>
  </ui-modal>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Search, Users } from '@lucide/vue';
import { UiButton, UiCard, UiDrawer, UiDrawerContent, UiIcon, UiInput, UiModal, UiSpace } from '@/components/controls';
import NovelContinuity from './NovelContinuity.vue';
import NovelNotes from './NovelNotes.vue';
import { useProjectStore } from '../stores/projectStore';
import { useSceneStore } from '../stores/sceneStore';
import { useFileStore } from '../stores/fileStore';
import { focusNovelRange, locateNovelHit, novelSelection, restoreNovelSelection, resolveNovelHit, type NovelSelection, searchNovel, type NovelHit, type NovelPage } from '@/services/novelSearch';
import bus from '@/eventBus';

const props = defineProps<{ editor: HTMLElement | null; frame: HTMLElement | null }>();
const { t } = useI18n();
const projects = useProjectStore();
const files = useFileStore();
const scene = useSceneStore();
const project = computed(() => projects.currentProject);
const visible = ref(false);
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
const origin = ref<Omit<Bookmark, 'body'> & { revision: string }>();

function capture() {
  pendingBookmark = undefined;
  const path = scene.currentFilePath;
  if (!path || !props.editor || !props.frame || typeof scene.scriptData !== 'string') return;
  const unit = [...files.pathsByUnit].find(([, current]) => current === path)?.[0];
  pendingBookmark = { path, unit, top: props.frame.scrollTop, body: scene.scriptData,
    selection: novelSelection(props.editor, scene.scriptData) };
}

function showLookup(isOverview: boolean) {
  if (!pendingBookmark || pendingBookmark.path !== scene.currentFilePath) capture();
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
watch(query, reset);
watch(visible, show => { if (!show) { reset(); mode.value = 'search'; } });
watch(project, () => {
  reset();
  query.value = '';
  target = undefined;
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
    const result = await searchNovel(project.value, query.value, next, signal);
    if (signal.aborted) return;
    if (direction === 'next') history.value.push(cursor.value);
    else if (direction === 'previous') history.value.pop();
    else history.value = [];
    cursor.value = next;
    page.value = result;
  } catch {
    if (!signal.aborted) error.value = 'novelSearch.error';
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

defineExpose({ openSource: (hit: NovelHit) => openHit(hit, true) });

function focusMatch() {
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
mark { background: #f6d979; color: #352605; }
</style>
