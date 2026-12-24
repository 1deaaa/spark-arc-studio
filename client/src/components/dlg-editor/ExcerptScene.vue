<template>
  <div v-if="selection || source" class="excerpt-actions">
    <button v-if="selection" class="compare-selection" @pointerdown.stop.prevent @click.stop="compareSelection">
      {{ t('excerpt.compare') }}
    </button>
    <button class="play-excerpt" type="button" @pointerdown.stop.prevent @click.stop="open">
      <Clapperboard :size="17" />{{ t(selection && selection !== source ? 'excerpt.play' : 'excerpt.resume') }}
    </button>
  </div>
  <dialog ref="dialog" aria-labelledby="excerpt-title" @close="restore" @cancel="busy && $event.preventDefault()">
    <header>
      <h2 id="excerpt-title">{{ t(review ? 'excerpt.compare' : library ? 'excerpt.library' : 'excerpt.title') }}</h2>
      <button :disabled="busy" @click="dialog?.close()">{{ t('excerpt.back') }} ×</button>
    </header>
    <ExcerptReview v-if="review" :item="review" :payload="payload" :anchor="candidate" :suggested-line="suggestedLine" :busy="busy" :status="status"
      @cancel="cancelReview" @apply="applyReview" />
    <section v-else-if="library" class="library">
      <p v-if="candidate && library.length">{{ t('excerpt.pick') }}</p>
      <p v-if="!library.length">{{ t(status || (busy ? 'excerpt.loading' : 'excerpt.empty')) }}</p>
      <button v-for="item in library" :key="item.id" @click="choose(item)">
        <small>{{ item.hit.display_path }} · {{ item.hit.line }} · v{{ item.version }}</small>
        <strong>{{ item.speaker }} {{ item.text || item.hit.matched }}</strong>
      </button>
    </section>
    <div v-else class="spread">
      <ExcerptStage ref="stage" :key="source" :payload="payload" :scenes="draft?.scenes" @focus-line="currentLine = $event" />
      <section class="script">
        <small v-if="saved">{{ saved.hit.display_path }} · {{ saved.hit.line }} · v{{ saved.version }}
          <b v-if="saved.hit.display_path !== scene.currentFilePath || currentRevision !== saved.hit.revision">
            {{ t('excerpt.stale') }}
          </b>
        </small>
        <button v-if="saved" :disabled="busy || changed" @click="returnToSource()">
          {{ t('excerpt.returnToSource') }}
        </button>
        <button v-if="reference" :disabled="busy" @click="copySource(saved?.hit)">
          {{ t('excerpt.copySource') }}
        </button>
        <button v-if="saved?.previous" :disabled="busy || changed || !!saved.locked_lines?.length" @click="reviewPrevious">
          {{ t('excerpt.previous') }}
        </button>
        <ExcerptSources v-if="saved && projects.currentProject && !changed" :key="saved.id + ':' + saved.version"
          :project="projects.currentProject" :item="saved" :payload="payload" :busy="busy" :current="currentLine"
          @seek="stage?.showLine($event)" @source="returnToSource" @compare="compareCandidate" />
        <details v-if="links.length">
          <summary>{{ t('excerpt.links') }} · {{ links.length }}</summary>
          <div v-for="([row, hit]) in links" :key="row" class="source-row">
            <button :disabled="busy || changed" class="source-link"
              @click="returnToSource(hit)">#{{ Number(row) + 1 }} · {{ hit.display_path }} · {{ hit.matched }}</button>
            <button v-if="passageReference(hit)" :disabled="busy || changed" @click="copySource(hit)">
              {{ t('excerpt.copySource') }}
            </button>
          </div>
        </details>
        <details><summary>{{ t('excerpt.source') }}</summary><blockquote>{{ source }}</blockquote></details>
        <label>{{ t('excerpt.speaker') }}<input v-model="speaker" :placeholder="t('excerpt.narrator')" /></label>
        <label>{{ t('excerpt.dialogue') }}<textarea :value="text" rows="3" :readonly="lockText" @input="rewrite(($event.target as HTMLTextAreaElement).value)" /></label>
        <ExcerptShots :fork="fork" ref="trackEditor" @upload="upload" :current="currentLine" :rows="rows" :shots="shots" :payload="payload" :error="assetError"
          :busy="busy" @change="shots = $event" @seek="stage?.showLine($event)" />
        <details v-if="rows.length" class="locks">
          <summary>{{ t('excerpt.lockLines') }} · {{ locked.length }}</summary>
          <label v-for="row in rows" :key="row.id" class="toggle">
            <input v-model="locked" type="checkbox" :value="row.id"
              :disabled="busy || (locked.length >= 128 && !locked.includes(row.id))" />
            <span>{{ row.id + 1 }} · {{ row.text }}</span>
          </label>
        </details>
        <small v-if="lockText">{{ t('excerpt.lockHint') }}</small>
        <label class="toggle"><input type="checkbox" v-model="fork" />{{ t('excerpt.fork') }}</label>
        <template v-if="fork">
          <div v-for="(branch, i) in branches" :key="i" class="branch">
            <b>{{ i ? 'B' : 'A' }}</b>
            <input v-model="branch.label" :aria-label="t('excerpt.choice') + (i + 1)" />
            <textarea v-model="branch.outcome" :aria-label="t('excerpt.outcome') + (i + 1)" rows="2" />
          </div>
        </template>
        <small>{{ t('excerpt.hint') }}</small>
        <span v-if="status" role="status">{{ t(status) }}</span>
        <button :disabled="busy || (!!saved && !changed)" class="save" @click="save">{{ t('excerpt.save') }}</button>
        <label v-if="reference" class="toggle">
          <input type="checkbox" v-model="attachSource" />{{ t('excerpt.attachSource') }}
        </label>
        <small v-if="links.length">{{ t('excerpt.mixed') }}</small>
        <button :disabled="!draft" @click="download">{{ t('excerpt.download') }}</button>
        <GamePackageExport :arc="draft?.arc" />
      </section>
    </div>
  </dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch, onMounted, onBeforeUnmount } from 'vue';
import { useI18n } from 'vue-i18n';
import { Clapperboard } from '@lucide/vue';
import GamePackageExport from './GamePackageExport.vue';
import ExcerptSources from './ExcerptSources.vue';
import ExcerptShots from './ExcerptShots.vue';
import { fetchPresentationManifest, uploadPresentationBackground, type PresentationPayload } from '@/services/presentationService';
import { compileExcerpt, excerptRows, type ExcerptShot, type ExcerptBranch } from '@/services/excerptScene';
import ExcerptStage from './ExcerptStage.vue';
import { downloadBlob } from '@/utils/downloadBlob';

import { useSceneStore } from '@/components/stores/sceneStore';
import { useProjectStore } from '@/components/stores/projectStore';
import { newRequestId } from '@/utils/requestId';
import { focusNovelRange, locateNovelHit, passageReference, type NovelHit } from '@/services/novelSearch';
import bus from '@/eventBus';
import ExcerptReview from './ExcerptReview.vue';
import { listExcerpts, putExcerpt, excerptOffset, reviewExcerpt, type Anchor, type Review, type SavedExcerpt } from '@/services/excerptDrafts';

const props = defineProps<{ editor: HTMLElement | null; frame: HTMLElement | null }>();
const emit = defineEmits<{ source: [hit: NovelHit] }>();
const { t } = useI18n();
const dialog = ref<HTMLDialogElement>();
const selection = ref('');
const source = ref('');
const text = ref('');
const speaker = ref('');
const fork = ref(false);
const branches = ref<ExcerptBranch[]>([]);
let range: Range | undefined;
let top: number | undefined;
let pendingBody: string | undefined;

const scene = useSceneStore();
const projects = useProjectStore();
const library = ref<SavedExcerpt[] | null>(null);
const busy = ref(false);
const status = ref('');
const saved = ref<SavedExcerpt>();
const offset = ref(-1);
let requestId = '';
let controller: AbortController | undefined;
const baseline = ref('');
let sourceRevision = '';
const locked = ref<number[]>([]);
const rows = computed(() => excerptRows(text.value));
const stage = ref<InstanceType<typeof ExcerptStage>>();
const currentLine = ref(0);
const trackEditor = ref<InstanceType<typeof ExcerptShots>>();
const shots = ref<ExcerptShot[]>([]);
const payload = ref<PresentationPayload>();
const assetError = ref(false);
let serial = 0;

async function refreshAssets() {
  const id = ++serial;
  const project = projects.currentProject;
  assetError.value = false;
  if (!project) return;
  try {
    const data = await fetchPresentationManifest(project);
    if (id === serial) payload.value = data;
  } catch {
    if (id === serial) assetError.value = true;
  }
}
watch(() => projects.currentProject, () => {
  serial++;
  payload.value = undefined;
});

async function upload(file: File, row: number, candidate: boolean) {
  const project = projects.currentProject;
  if (!project || busy.value) return;
  const editor = trackEditor.value;
  const before = text.value;
  busy.value = true;
  status.value = '';
  try {
    const result = await uploadPresentationBackground(project, file, file.name, true);
    if (!result.asset?.id) throw new Error();
    if (projects.currentProject !== project) return;
    bus.emit('presentation-manifest-updated', { projectName: project, manifest: result.manifest });
    await refreshAssets();
    if (projects.currentProject !== project) return;
    if (editor && editor === trackEditor.value && before === text.value && rows.value[currentLine.value]?.id === row) {
      if (candidate) {
        editor.selectCandidate(result.asset.id);
        status.value = 'frameBoard.ready';
      } else {
        editor.setBackground(result.asset.id);
        status.value = 'shots.added';
      }
    } else status.value = 'shots.library';
  } catch {
    if (projects.currentProject === project) status.value = 'nodeEditor.presentation.uploadFailed';
  } finally {
    busy.value = false;
  }
}

function rewrite(next: string) {
  if (next === text.value) return;
  // 自由输入可能拆句或重排，只保留素材，不根据行号自动换绑。
  if (shots.value.some(shot => shot.line != null)) {
    shots.value = shots.value.map(shot => ({ ...shot, line: null }));
  }
  text.value = next;
}
const lockText = computed(() => !!locked.value.length || !!saved.value?.locked_lines?.length);
const script = computed(() => ({
  shots: shots.value,
  locked_lines: [...locked.value].sort((a, b) => a - b),
  speaker: speaker.value, text: text.value, fork: fork.value, branches: branches.value,
}));
const changed = computed(() => !!source.value && JSON.stringify(script.value) !== baseline.value);
const currentRevision = ref('');

function mayReplace() {
  return !busy.value && (!changed.value || window.confirm(t('excerpt.discard')));
}

function present() {
  void refreshAssets();
  if (dialog.value) dialog.value.scrollTop = 0;
  top = props.frame?.scrollTop ?? 0;
  currentRevision.value = scene.savedStoryRevision();
  dialog.value?.showModal();
}

const candidate = ref<Anchor>();
const review = ref<SavedExcerpt>();

function selectionOffset() {
  return selection.value && range && props.editor && typeof scene.scriptData === 'string'
    ? excerptOffset(props.editor, scene.scriptData, range, selection.value) : -1;
}

function compareSelection() {
  const path = scene.currentFilePath;
  const revision = scene.savedStoryRevision();
  const start = selectionOffset();
  if (!path || !revision || start < 0) {
    library.value = [];
    candidate.value = undefined;
    status.value = 'excerpt.reselect';
    present();
    return;
  }
  void browse({ path, revision, offset: start, matched: selection.value });
}

function choose(item: SavedExcerpt) {
  if (!mayReplace()) return;
  if (!candidate.value) return load(item);
  review.value = item;
  if (dialog.value) dialog.value.scrollTop = 0;
}

const suggestedLine = ref<number>();
function compareCandidate(hit: NovelHit, line: number | null) {
  if (!saved.value || busy.value || changed.value) return;
  const { unit_id, path, revision, matched, offset } = hit;
  candidate.value = { unit_id, path, revision, matched, offset };
  suggestedLine.value = line ?? undefined;
  review.value = saved.value;
  status.value = '';
  if (dialog.value) dialog.value.scrollTop = 0;
}

function reviewPrevious() {
  candidate.value = undefined;
  review.value = saved.value;
  status.value = '';
  if (dialog.value) dialog.value.scrollTop = 0;
}

function cancelReview() {
  suggestedLine.value = undefined;
  if (!library.value) candidate.value = undefined;
  review.value = undefined;
  status.value = '';
}

async function applyReview(request: Review) {
  if (!review.value || !projects.currentProject || busy.value) return;
  busy.value = true;
  status.value = '';
  try {
    const updated = await reviewExcerpt(projects.currentProject, review.value, request);
    cancelReview();
    load(updated);
    status.value = 'excerpt.saved';
  } catch (error) {
    status.value = error instanceof Error && error.message === '409' ? 'excerpt.reviewConflict' : 'excerpt.failure';
  } finally {
    busy.value = false;
  }
}

async function browse(anchor?: Anchor) {
  if (busy.value || !projects.currentProject) return;
  candidate.value = anchor;
  library.value = [];
  status.value = '';
  present();
  busy.value = true;
  controller = new AbortController();
  try {
    library.value = await listExcerpts(projects.currentProject, controller.signal);
  } catch {
    status.value = 'excerpt.failure';
  } finally {
    busy.value = false;
  }
}
defineExpose({ browse });

function load(item: SavedExcerpt) {
  candidate.value = undefined;
  library.value = null;
  saved.value = item;
  sourceRevision = item.hit.revision;
  offset.value = item.hit.offset;
  source.value = item.hit.matched;
  text.value = item.text;
  speaker.value = item.speaker;
  shots.value = (item.shots ?? []).map(shot => ({ ...shot }));
  locked.value = [...(item.locked_lines ?? [])];
  fork.value = item.fork;
  branches.value = item.branches.map(b => ({ ...b }));
  baseline.value = JSON.stringify(script.value);
  status.value = '';
  range = undefined;
  if (props.editor && item.hit.display_path === scene.currentFilePath &&
      currentRevision.value === item.hit.revision && typeof scene.scriptData === 'string') {
    range = locateNovelHit(props.editor, scene.scriptData, item.hit) ?? undefined;
    if (range) top = undefined;
  }
  if (dialog.value) dialog.value.scrollTop = 0;
}

async function save() {
  const project = projects.currentProject;
  const path = scene.currentFilePath;
  if (!project || !path || busy.value) return;
  const previous = saved.value;
  const detach = !!links.value.length && previous?.text !== text.value;
  if (detach && !window.confirm(t('excerpt.detach'))) return;
  const revision = scene.savedStoryRevision();
  if (!previous && !sourceRevision && pendingBody === scene.scriptData && revision) {
    sourceRevision = revision;
    currentRevision.value = revision;
    pendingBody = undefined;
  }
  if (!previous && (!revision || offset.value < 0 || sourceRevision !== revision)) {
    status.value = 'excerpt.reselect';
    return;
  }
  busy.value = true;
  status.value = '';
  const snapshot = JSON.stringify(script.value);
  try {
    saved.value = await putExcerpt(project, previous?.id ?? requestId, previous?.version ?? 0, script.value,
      previous ? undefined : { path, revision, offset: offset.value, matched: source.value }, detach);
    baseline.value = snapshot;
    status.value = 'excerpt.saved';
  } catch (error) {
    status.value = error instanceof Error && error.message === '409' ? 'excerpt.conflict' : 'excerpt.failure';
  } finally {
    busy.value = false;
  }
}

watch(script, () => { if (status.value === 'excerpt.saved') status.value = ''; }, { deep: true });
onBeforeUnmount(() => controller?.abort());

function readSelection() {
  if (dialog.value?.open) return;
  const selected = window.getSelection();
  const current = selected?.rangeCount && !selected.isCollapsed ? selected.getRangeAt(0) : null;
  const inside = current && props.editor?.contains(current.commonAncestorContainer);
  selection.value = inside ? selected!.toString().replace(/\u00a0/g, ' ').trim() : '';
  if (selection.value && current) range = current.cloneRange();
  else if (props.editor === document.activeElement) range = undefined;
}

onMounted(() => document.addEventListener('selectionchange', readSelection));
onBeforeUnmount(() => document.removeEventListener('selectionchange', readSelection));

function open() {
  if (busy.value) return;
  const next = selectionOffset();
  if (selection.value && (selection.value !== source.value || next !== offset.value ||
      sourceRevision !== scene.savedStoryRevision() || (saved.value && saved.value.hit.display_path !== scene.currentFilePath))) {
    if (!mayReplace()) return;
    sourceRevision = scene.savedStoryRevision();
    pendingBody = !sourceRevision && typeof scene.scriptData === 'string' ? scene.scriptData : undefined;
    offset.value = next;
    saved.value = undefined;
    requestId = newRequestId();
    status.value = '';
    source.value = text.value = selection.value;
    speaker.value = '';
    shots.value = [];
    locked.value = [];
    fork.value = false;
    branches.value = [
      { label: t('excerpt.a'), outcome: t('excerpt.replyA') },
      { label: t('excerpt.b'), outcome: t('excerpt.replyB') },
    ];
    baseline.value = JSON.stringify(script.value);
  }
  library.value = null;
  present();
}

async function copySource(hit?: NovelHit) {
  const reference = hit && passageReference(hit);
  if (!reference) return;
  try {
    await navigator.clipboard.writeText(JSON.stringify(reference));
    bus.emit('toast', { type: 'success', message: t('excerpt.copiedSource') });
  } catch {
    status.value = 'arcRefs.copyFailed';
  }
}

function returnToSource(hit?: NovelHit) {
  if (!saved.value || busy.value || changed.value) return;
  top = range = undefined;
  dialog.value?.close();
  emit('source', hit ?? saved.value.hit);
}

function restore() {
  if (review.value) cancelReview();
  candidate.value = undefined;
  if (!props.frame) return;
  if (range && props.editor?.contains(range.commonAncestorContainer) && !range.collapsed) {
    focusNovelRange(props.editor, props.frame, range, top);
  } else if (top !== undefined) {
    props.frame.scrollTop = top;
  }
}

const links = computed(() => Object.entries(saved.value?.line_sources ?? {}));
const reference = computed(() => saved.value && !links.value.length ? passageReference(saved.value.hit) : null);
const attachSource = ref(false);
watch(reference, () => { attachSource.value = false; });
const draft = computed(() => compileExcerpt(t('excerpt.scene'), speaker.value, text.value, fork.value ? branches.value : [],
  attachSource.value ? reference.value ?? undefined : undefined, shots.value));
function download() {
  if (draft.value) downloadBlob(new Blob([draft.value.arc], { type: 'text/plain;charset=utf-8' }), 'excerpt.arc');
}
</script>

<style scoped>
button, input, textarea { font: inherit; color: inherit; border: 0; }
button { cursor: pointer; border-radius: 6px; padding: 9px 14px; background: transparent; }
button:enabled:hover { outline: 1px solid var(--spark-revision-mark); }
button:focus-visible, input:focus-visible, textarea:focus-visible { outline: 2px solid var(--spark-revision-mark); }
button:disabled { opacity: .5; cursor: default; }
.script button { border: 1px solid var(--spark-revision-rule); }
.play-excerpt, .script button.save {
  background: var(--action-paper); color: var(--action-ink); border: 1px solid var(--action-edge); display: flex; gap: 8px; align-items: center; justify-content: center;
}
.excerpt-actions {
  position: absolute; z-index: 4; right: 16px; bottom: 54px; display: flex; max-width: calc(100% - 32px);
  background: var(--spark-revision-paper); color: var(--spark-revision-ink); border-radius: 6px; box-shadow: var(--spark-shadow-sm);
}
dialog {
  padding: 0; margin: auto; width: min(1080px, 94vw); max-height: 92dvh;
  font-family: var(--spark-font); accent-color: var(--spark-primary); border: 1px solid var(--spark-border); border-radius: var(--spark-radius); background: var(--spark-revision-paper); color: var(--spark-revision-ink); overflow: auto; overscroll-behavior: contain;
}
dialog::backdrop { background: color-mix(in srgb, var(--spark-stage-bg) 68%, transparent); backdrop-filter: blur(5px); }
header { border-bottom: 1px solid var(--spark-border); z-index: 2; position: sticky; top: 0; background: inherit; display: flex; align-items: center; justify-content: space-between; padding: 10px 16px; }
h2 { font: 600 18px var(--spark-font); margin: 0; }
.library { padding: 12px 20px 24px; }
.library button { display: grid; width: 100%; text-align: left; gap: 6px; border-bottom: 1px solid var(--spark-revision-rule); }
.library strong, .library small { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.spread { display: grid; grid-template-columns: 1.3fr 1fr; }
.script { display: flex; flex-direction: column; min-width: 0; gap: 12px; padding: clamp(16px, 3vw, 36px); overflow-wrap: anywhere;
  box-sizing: border-box; max-height: 72dvh; overflow: auto; }
summary, .toggle { cursor: pointer; }
.locks { max-height: 26dvh; overflow: auto; }
.locks .toggle { margin-top: 8px; align-items: baseline; }
textarea:read-only { opacity: .75; }
blockquote { margin: 8px 0; white-space: pre-wrap; }
label, .branch { display: grid; gap: 6px; }
input:not([type=checkbox]), textarea { background: var(--spark-revision-paper); border: 1px solid var(--spark-revision-rule); border-radius: 5px; padding: 8px; min-width: 0; resize: vertical; }
.toggle { display: flex; align-items: center; }
.branch { grid-template-columns: auto 1fr; align-items: center; }
.branch textarea { grid-column: 2; }
.source-row { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 4px; }
.script .source-link { background: var(--spark-revision-wash); color: var(--spark-revision-mark); width: 100%; margin: 6px 0; justify-content: start; text-align: left; }
small { color: var(--spark-text); }
@media (max-width: 680px) {
  .spread { display: block; }
  .script { max-height: none; overflow: visible; }
}
</style>
