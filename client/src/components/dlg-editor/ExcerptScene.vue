<template>
  <div v-if="selection || source" class="excerpt-actions">
    <button v-if="selection" class="compare-selection" @pointerdown.stop.prevent @click.stop="compareSelection">
      {{ t('excerpt.compare') }}
    </button>
    <button class="play-excerpt" type="button" @pointerdown.stop.prevent @click.stop="open">
      <Clapperboard :size="17" />{{ t(selection && selection !== source ? 'excerpt.play' : 'excerpt.resume') }}
    </button>
  </div>
  <Teleport :to="linkedHost ?? 'body'" :disabled="!linkedHost">
  <dialog ref="dialog" aria-labelledby="excerpt-title" @close="restore" @cancel="busy && $event.preventDefault()">
    <header>
      <h2 id="excerpt-title">{{ t(review ? 'excerpt.compare' : library ? 'excerpt.library' : 'excerpt.title') }}</h2>
      <button v-if="fromRetakes && !library && !review" :disabled="busy || recordingDirty || changed || hasLineEdits"
        @click="browse()">{{ t('retakes.back') }}</button>
      <button :disabled="busy" @click="dialog?.close()">{{ t('excerpt.back') }} ×</button>
    </header>
    <ExcerptReview v-if="review" :item="review" :payload="payload" :anchor="candidate" :suggested-line="suggestedLine" :busy="busy" :status="status"
      @cancel="cancelReview" @apply="applyReview" />
    <section v-else-if="library" class="library">
      <BookRetakes v-if="!candidate && library.length" :items="library" :disabled="busy"
        v-model:filter="retakeFilter" @locate="openRetake" />
      <p v-if="library.length && status" role="alert">{{ t(status) }}</p>
      <ProjectImageUse v-if="!candidate && library.length && projects.currentProject" :project="projects.currentProject" @locate="locateImage"/>
      <p v-if="candidate && library.length">{{ t('excerpt.pick') }}</p>
      <p v-if="!library.length">{{ t(status || (busy ? 'excerpt.loading' : 'excerpt.empty')) }}</p>
      <button v-for="item in library" :key="item.id" @click="choose(item)">
        <small>{{ item.hit.display_path }} · {{ item.hit.line }} · v{{ item.version }}</small>
        <strong>{{ item.speaker }} {{ item.text || item.hit.matched }}</strong>
      </button>
    </section>
    <div v-else class="spread">
      <ExcerptStage ref="stage" :key="source" :captions="tab === 1 && !trial ? recording?.captions : undefined" :payload="payload" :scenes="trial?.scenes ?? draft?.scenes" @focus-line="currentLine = $event"
        @rehearsed="recording?.stopPace()" @focus-dialogue="(line,branch)=>recording?.focus(line,branch)" />
      <section class="script">
        <StageTabs v-model="tab" excerpt :attention="shotWarning" />
        <button v-if="recordingDirty && tab!==1" class="pending-line" @click="tab=1">{{ t('recording.unsaved') }}</button>
        <div v-if="hasLineEdits" class="draft-tools">
          <button class="pending-line" @click="visitPending(nextPending)">
            {{ t(pendingRows.length>1?'lineBrief.next':'frameLock.draft',{n:pendingRows.length}) }}
          </button>
          <button v-if="tab===1" :disabled="busy" class="pending-line" :aria-pressed="!!trial"
            @click="toggleTrial">{{ t(trial?'lineBrief.end':'lineBrief.rehearse') }}</button>
        </div>
        <LineImpacts v-if="saved && trial" trial :item="{...saved, shots, speaker, locked_frames:protectedFrames}"
          :text="trial.dialogue" :targets="pendingRows.map(i=>rows[i].id)" :disabled="busy"
          @seek="stage?.showLine($event)" />
        <LineImpacts v-if="saved && checkedLines.length && !changed && tab<=1" saved :item="saved" :text="saved.text"
          :targets="checkedLines" :disabled="busy || recordingDirty || hasLineEdits" @visit="inspectLine"/>
        <div v-show="tab === 0" class="task">
          <small v-if="saved">{{ saved.hit.display_path }} · {{ saved.hit.line }} · v{{ saved.version }}
            <b v-if="saved.hit.display_path !== scene.currentFilePath || currentRevision !== saved.hit.revision">
              {{ t('excerpt.stale') }}
            </b>
          </small>
          <label>{{ t('excerpt.speaker') }}<input v-model="speaker" :readonly="recordingDirty" :placeholder="t('excerpt.narrator')" /></label>
          <label>{{ t('excerpt.dialogue') }}<textarea :value="text" rows="3" :readonly="lockText || freezeLayout || hasLineEdits || recordingDirty" @input="rewrite(($event.target as HTMLTextAreaElement).value)" /></label>
          <details v-if="rows.length" class="locks">
            <summary>{{ t('excerpt.lockLines') }} · {{ locked.length }}</summary>
            <label v-for="row in rows" :key="row.id" class="toggle">
              <input v-model="locked" type="checkbox" :value="row.id"
                :disabled="busy || (locked.length >= 128 && !locked.includes(row.id))" />
              <span>{{ row.id + 1 }} · {{ row.text }}</span>
            </label>
          </details>
          <small v-if="freezeLayout">{{ t('frameLock.layout') }}</small>
          <small v-if="lockText">{{ t('excerpt.lockHint') }}</small>
          <label class="toggle"><input type="checkbox" v-model="fork" :disabled="recordingDirty" />{{ t('excerpt.fork') }}</label>
          <template v-if="fork">
            <div v-for="(branch, i) in branches" :key="i" class="branch">
              <b>{{ i ? 'B' : 'A' }}</b>
              <input :readonly="recordingDirty" v-model="branch.label" :aria-label="t('excerpt.choice') + (i + 1)" />
              <textarea :readonly="recordingDirty" v-model="branch.outcome" :aria-label="t('excerpt.outcome') + (i + 1)" rows="2" />
            </div>
          </template>
          <StageComparison v-if="saved" :item="saved" :payload="payload" :disabled="busy || changed || hasLineEdits || recordingDirty"
            @save="operation=>applyReview({action:'reference',operation})" />
          <details class="source-tools">
            <summary>{{ t('studioTask.source') }}</summary>
            <button v-if="saved" :disabled="busy || changed || hasLineEdits || recordingDirty" @click="returnToSource()">
              {{ t('excerpt.returnToSource') }}
            </button>
            <button v-if="reference" :disabled="busy" @click="copySource(saved?.hit)">
              {{ t('excerpt.copySource') }}
            </button>
            <button v-if="saved?.previous" :disabled="busy || changed || !!saved.locked_lines?.length || freezeLayout || hasLineEdits || recordingDirty" @click="reviewPrevious">
              {{ t('excerpt.previous') }}
            </button>
            <ExcerptSources v-if="saved && projects.currentProject && !changed && !hasLineEdits && !recordingDirty" :key="saved.id + ':' + saved.version"
              :project="projects.currentProject" :item="saved" :payload="payload" :busy="busy" :current="currentLine"
              @seek="stage?.showLine($event)" @source="returnToSource" @compare="compareCandidate" @relink="applyReview" @draft="draftReplies"
              @visit="inspectLine" @detached="inspectDetached" />
            <details v-if="links.length">
              <summary>{{ t('excerpt.links') }} · {{ links.length }}</summary>
              <div v-for="([row, hit]) in links" :key="row" class="source-row">
                <button :disabled="busy || changed || hasLineEdits || recordingDirty" class="source-link"
                  @click="returnToSource(hit)">#{{ Number(row) + 1 }} · {{ hit.display_path }} · {{ hit.matched }}</button>
                <button v-if="passageReference(hit)" :disabled="busy || changed" @click="copySource(hit)">
                  {{ t('excerpt.copySource') }}
                </button>
              </div>
            </details>
            <details><summary>{{ t('excerpt.source') }}</summary><blockquote>{{ source }}</blockquote></details>
          </details>
        </div>
        <div v-show="tab === 1" class="task">
          <ExcerptStoryboard v-if="draft?.scenes[0] && payload && shots.length" :active="tab===1" :rows="rows" :lines="draft.scenes[0].dia"
            :shots="shots" :payload="payload" :current="currentLine" @seek="stage?.showLine($event)" />
          <ExcerptShots :project="projects.currentProject || undefined" v-model:protected-frames="protectedFrames" :stored-locks="saved?.locked_frames ?? []"
            :fork="fork" :rehearsal="rehearsal" ref="trackEditor" @upload="upload" :current="currentLine" :rows="rows" :shots="shots" :payload="payload" :error="assetError"
            :busy="busy" @change="shots = $event" @seek="stage?.showLine($event)">
            <template #default="{row}">
              <RecordingDesk :draft="!changed && draft ? draft : undefined" :project="projects.currentProject || ''" v-if="saved" ref="recording" :key="saved.id" :item="saved" :current="currentLine"
                :busy="busy" :visible="tab===1" :blocked="hasLineEdits || unsavedDialogue" :shots="shots"
                @route="stage?.rehearseRoute($event)" @rehearse="(start,end,branch,takes)=>stage?.rehearse(start,end,branch,takes)" @stop-pace="stage?.stopPace()"
                @seek="(line,branch)=>stage?.followReply(line,branch)" @save="applyReview" />
              <details v-if="saved && !recordingDirty" class="revise">
                <summary>{{ t('frameLock.rewrite') }}</summary>
                <p v-if="changed">{{ t('frameLock.first') }}</p>
                <p v-else-if="saved.locked_lines?.includes(row.id)">{{ t('excerpt.lockHint') }}</p>
                <template v-else>
                  <input :value="lineEdits[row.id] ?? row.text" :disabled="busy" maxlength="8192"
                    :aria-label="t('frameLock.rewrite')" @input="editLine(row,($event.target as HTMLInputElement).value)" />
                  <small v-if="saved.line_sources?.[row.id]">{{ t('frameLock.detach') }}</small>
                  <button :disabled="busy || !lineEdits[row.id]?.trim()"
                    @click="applyReview({action:'rewrite',target:row.id,text:lineEdits[row.id]})">{{ t('frameLock.commit') }}</button>
                  <button v-if="lineEdits[row.id]!=null" :disabled="busy" @click="delete lineEdits[row.id]">{{ t('excerpt.cancel') }}</button>
                </template>
              </details>
            </template>
          </ExcerptShots>
        </div>
        <div v-show="tab === 2" class="task" :inert="recordingDirty">
          <PlayOpening @revise="consequences?.reviseBranch($event)" :draft="draft" :branches="fork ? branches : []" :project="projects.currentProject"/>
          <BranchConsequences ref="consequences" :draft="draft" :novel="source" :dialogue="text" @preview="stage?.followReply(0, $event)" v-if="fork" v-model="branches" :key="'rules-' + (saved?.id ?? requestId)" />
          <label v-if="reference" class="toggle">
            <input type="checkbox" v-model="attachSource" />{{ t('excerpt.attachSource') }}
          </label>
          <small v-if="links.length">{{ t('excerpt.mixed') }}</small>
          <button :disabled="!draft" @click="download">{{ t('excerpt.download') }}</button>
          <GamePackageExport :compile-candidate="compileCandidate" v-model:intent="intent" :key="saved?.id ?? requestId" :arc="draft?.arc" :routes="draft?.handoffRoutes"
            :branches="fork ? branches : undefined" @update:branches="branches = $event" />
        </div>
        <ReadingLetter :recorded="!changed && !hasLineEdits && !recordingDirty ? saved ?? undefined : undefined"
          :compile-candidate="compileCandidate" :payload="payload" :inert="recordingDirty" :active="tab === 3" :key="saved?.id ?? requestId" :project="projects.currentProject || undefined" :chapter="saved?.hit.display_path ?? scene.currentFilePath ?? undefined" :scenes="draft?.scenes" :arc="draft?.arc" :routes="draft?.routes"
          :branches="fork ? branches : undefined" @update:branches="branches = $event" @locate="(line,branch)=>stage?.followReply(line,branch)" @line="stage?.followReply($event, null)" @branch="stage?.followReply(0, $event)">
          <template v-if="tab===3 && saved && projects.currentProject && !changed && !hasLineEdits && !recordingDirty"
            #origin="{ line, quote }">
            <ReplyOrigin :project="projects.currentProject" :item="saved" :line="line" :quote="quote"
              :busy="busy" @source="returnToSource" />
          </template>
          <template v-if="tab===3 && saved && !changed && !recordingDirty" #revise="{line,quote,suggestion}">
            <small v-if="saved.locked_lines?.includes(rows[line]?.id)">{{ t('excerpt.lockHint') }}</small>
            <small v-else-if="lineEdits[rows[line]?.id] != null">{{ t('frameLock.keepDraft') }}</small>
            <button v-else type="button" :disabled="busy" @click="draftReply(line,quote,suggestion)">
              {{ t('frameLock.tryDraft') }}
            </button>
          </template>
        </ReadingLetter>
        <details v-if="recordingRisks.length" v-show="tab !== 3" class="recording-risk">
          <summary>{{ t('recording.branchRisk',{n:recordingRisks.length}) }}</summary>
          <small>{{ t('recording.reconnectHint') }}</small>
          <p v-for="row in recordingRisks" :key="row.key">
            <strong>{{ row.label }}</strong> · {{ row.languages.join(' / ') }}　{{ row.source }}
          </p>
        </details>
        <RetakeDesk v-if="tab !== 3 && saved && projects.currentProject && !hasLineEdits && !recordingDirty &&
            saved.cues?.some(cue => Object.keys(cue.takes).length)" :key="saved.id + ':' + saved.version"
          :item="saved" :project="projects.currentProject" :script="script" :preview="changed"
          :disabled="busy" @visit="visitRetake" @accept="applyReview" />
        <div v-show="tab !== 3" class="save-row">
          <small v-if="tab === 0">{{ t('excerpt.hint') }}</small>
          <span v-if="status" role="status">{{ t(status) }}</span>
          <button :disabled="busy || recordingDirty || (!!saved && !changed)" class="save" @click="save">{{ t('excerpt.save') }}</button>
        </div>
      </section>
    </div>
  </dialog>
  </Teleport>
</template>

<script setup lang="ts">
import type { OpenLinkedExcerpt } from './linkedExcerpt';
import { computed, nextTick, ref, shallowRef, watch, onMounted, onBeforeUnmount } from 'vue';
import { useI18n } from 'vue-i18n';
import { Clapperboard } from '@lucide/vue';
import PlayOpening from './PlayOpening.vue';
import { branchRecordingRisks } from '@/services/recordingSheet';
import type { BranchCompiler } from '@/services/gameProposal';
import GamePackageExport from './GamePackageExport.vue';
import BranchConsequences from './BranchConsequences.vue';
import ReplyOrigin from './ReplyOrigin.vue';
import ExcerptSources from './ExcerptSources.vue';
import ExcerptStoryboard from './ExcerptStoryboard.vue';
import ExcerptShots from './ExcerptShots.vue';
import { fetchPresentationManifest, uploadPresentationBackground, type FrameFocus, type PresentationPayload } from '@/services/presentationService';
import { compileExcerpt, excerptRows, lineDraftText, prepareLineDrafts, type LineSuggestion, type ExcerptShot, type ExcerptBranch } from '@/services/excerptScene';
import StageTabs from './StageTabs.vue';
import ReadingLetter from './ReadingLetter.vue';
import ExcerptStage from './ExcerptStage.vue';
import { downloadBlob } from '@/utils/downloadBlob';

import { useSceneStore } from '@/components/stores/sceneStore';
import { useProjectStore } from '@/components/stores/projectStore';
import { newRequestId } from '@/utils/requestId';
import { focusNovelRange, locateNovelHit, passageReference, type NovelHit } from '@/services/novelSearch';
import bus from '@/eventBus';
import ProjectImageUse from './ProjectImageUse.vue';
import StageComparison from './StageComparison.vue';
import LineImpacts from './LineImpacts.vue';
import BookRetakes from './BookRetakes.vue';
import RetakeDesk from './RetakeDesk.vue';
import RecordingDesk from './RecordingDesk.vue';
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
const retakeFilter = ref({ open:false, language:'', excerpt:'' });
const fromRetakes = ref(false);
const busy = ref(false);
const status = ref('');
const saved = ref<SavedExcerpt>();
const recording = ref<InstanceType<typeof RecordingDesk>>();
const recordingDirty = computed(()=>!!recording.value?.dirty);
const intent = ref('');
const offset = ref(-1);
let requestId = '';
let controller: AbortController | undefined;
const baseline = ref('');
let sourceRevision = '';
const locked = ref<number[]>([]);
const protectedFrames = ref<number[]>([]);
const freezeLayout = computed(() => !!protectedFrames.value.length || !!saved.value?.locked_frames?.length);
const rows = computed(() => excerptRows(text.value));
const stage = ref<InstanceType<typeof ExcerptStage>>();
const consequences = ref<InstanceType<typeof BranchConsequences>>();
const currentLine = ref(0);
const lineEdits = ref<Record<number,string>>({});
function editLine(row:{id:number;text:string},next:string) {
  if (next===row.text) delete lineEdits.value[row.id];
  else lineEdits.value[row.id]=next;
}
const hasLineEdits = computed(()=>Object.keys(lineEdits.value).length>0);
const trackEditor = ref<InstanceType<typeof ExcerptShots>>();
const shots = ref<ExcerptShot[]>([]);
const tab = ref(0);
const checkedLines=ref<number[]>([]);
watch(()=>saved.value?.id,()=>{checkedLines.value=[];},{flush:'sync'});
async function inspectDetached(index:number) {
  if (busy.value || recordingDirty.value || hasLineEdits.value || changed.value || shots.value[index]?.line !== null) return;
  tab.value=1;
  await nextTick();
  trackEditor.value?.focusDetached(index);
}
async function visitRetake(row: import('@/services/recordingSheet').Retake) {
  if (busy.value || changed.value || hasLineEdits.value || recordingDirty.value) return;
  tab.value = 1;
  await nextTick();
  recording.value?.inspectRetake(row);
}
async function inspectLine(index:number,language?:string) {
  if (busy.value || recordingDirty.value || hasLineEdits.value || changed.value) return;
  tab.value=1;
  await nextTick();
  stage.value?.showLine(index);
  await nextTick();
  if (language) recording.value?.inspectLanguage(language);
  else trackEditor.value?.focusFrame();
}
function draftReply(line:number,quote:string,suggestion:string) {
  draftReplies([{index:line,quote,suggestion}]);
}
function draftReplies(suggestions:LineSuggestion[]) {
  if (!saved.value || busy.value || changed.value || recordingDirty.value) return;
  const drafts=prepareLineDrafts(text.value,suggestions,saved.value.locked_lines ?? [],lineEdits.value);
  if (!drafts) {
    bus.emit('toast',{ type:'warning', message:t('frameLock.singleOnly') });
    return;
  }
  lineEdits.value=drafts;
  void visitPending(suggestions[0].index);
}

async function visitPending(index = rows.value.findIndex(row=>lineEdits.value[row.id]!=null)) {
  tab.value = 1;
  if (index < 0) return;
  stage.value?.showLine(index);
  await nextTick();
  const panel = dialog.value?.querySelector<HTMLDetailsElement>('.revise');
  if (!panel || currentLine.value!==index) return;
  panel.open = true;
  panel.querySelector('input')?.focus();
}
const shotWarning = computed(() => {
  const lines = new Map(rows.value.map(r => [r.id,r.text]));
  return shots.value.some(s => s.line === null || lines.get(s.line) !== s.caption) ? t('shots.review') : '';
});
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

async function upload(file: File, row: number, candidate: boolean, focus?: FrameFocus) {
  const project = projects.currentProject;
  if (!project || busy.value) return;
  const editor = trackEditor.value;
  const before = text.value;
  busy.value = true;
  status.value = '';
  try {
    const result = await uploadPresentationBackground(project, file, file.name, true, focus);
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
        status.value = editor.setBackground(result.asset.id) ? 'shots.added' : 'shots.library';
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
  intent: intent.value,
  shots: shots.value,
  locked_frames: [...protectedFrames.value].sort((a,b) => a-b),
  locked_lines: [...locked.value].sort((a, b) => a - b),
  speaker: speaker.value, text: text.value, fork: fork.value, branches: branches.value,
}));
const changed = computed(() => !!source.value && JSON.stringify(script.value) !== baseline.value);
const recordingRisks=computed(()=>saved.value ? branchRecordingRisks(saved.value,branches.value) : []);
const unsavedDialogue=computed(()=>{
  const item=saved.value;
  return !!item && (item.text!==text.value || item.speaker!==speaker.value || item.fork!==fork.value ||
    (item.fork && JSON.stringify(item.branches)!==JSON.stringify(branches.value)));
});
const currentRevision = ref('');

function mayReplace() {
  return !busy.value && ((!changed.value && !hasLineEdits.value && !recordingDirty.value) || window.confirm(t('excerpt.discard')));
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
    if (recordingDirty.value && !mayReplace()) return;
    library.value = [];
    candidate.value = undefined;
    status.value = 'excerpt.reselect';
    present();
    return;
  }
  void browse({ path, revision, offset: start, matched: selection.value });
}

async function locateImage(item:SavedExcerpt,index:number,detached:number) {
  if (!library.value || candidate.value || !mayReplace()) return;
  load(item);
  await nextTick();
  if (detached>=0) await inspectDetached(detached);
  else await inspectLine(index);
}

async function openRetake(item: SavedExcerpt, row: import('@/services/recordingSheet').Retake) {
  const project = projects.currentProject;
  if (!project || !library.value || candidate.value || !mayReplace()) return;
  busy.value = true;
  status.value = '';
  const request = controller = new AbortController();
  try {
    const fresh = await listExcerpts(project, request.signal);
    if (request.signal.aborted || projects.currentProject !== project || !dialog.value?.open) return;
    const current = fresh.find(entry => entry.id === item.id);
    if (!current || current.version !== item.version) {
      library.value = fresh;
      status.value = 'excerpt.reviewConflict';
      return;
    }
    load(current);
    fromRetakes.value = true;
  } catch {
    if (!request.signal.aborted) status.value = 'excerpt.failure';
    return;
  } finally {
    busy.value = false;
  }
  await visitRetake(row);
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
  if (request.action==='translations' && (changed.value || recordingDirty.value || hasLineEdits.value)) return;
  const metadata = request.action==='translations' || request.action==='recording' || request.action==='reference' || request.action==='relink';
  const item = request.action === 'rewrite' || metadata ? saved.value : review.value;
  const project = projects.currentProject;
  if (!item || !project || busy.value || (request.action==='rewrite' && changed.value)) return;
  busy.value = true;
  status.value = '';
  try {
    const snapshot = JSON.stringify(script.value);
    const updated = await reviewExcerpt(project, item, request);
    if (project !== projects.currentProject) return;
    if (metadata) {
      if (saved.value?.id!==item.id) return;
      saved.value=updated;
      if(request.action==='relink' && request.line===null) syncSource(updated);
      status.value=request.action==='relink'?'sourceAudit.relinked':'excerpt.saved';
      return;
    }
    if (request.action === 'rewrite') {
      saved.value = updated;
      text.value = updated.text;
      delete lineEdits.value[request.target];
      if (!checkedLines.value.includes(request.target)) checkedLines.value.push(request.target);
      baseline.value = JSON.stringify({ ...JSON.parse(snapshot), text:updated.text });
      status.value = 'excerpt.saved';
      return;
    }
    cancelReview();
    load(updated);
    if (request.action==='lines') checkedLines.value=request.pairs.map(pair=>pair.target);
    status.value = 'excerpt.saved';
  } catch (error) {
    status.value = error instanceof Error && error.message === '409' ? 'excerpt.reviewConflict' : 'excerpt.failure';
  } finally {
    busy.value = false;
  }
}

async function browse(anchor?: Anchor) {
  if (busy.value || !projects.currentProject || (recordingDirty.value && !mayReplace())) return;
  fromRetakes.value = false;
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
// 放进试改弹层的焦点范围，保留试改输入、回信和阅读位置，不创建第二个改编编辑器。
const linkedHost = shallowRef<HTMLElement>();
let release: (() => void) | undefined;
const openLinked: OpenLinkedExcerpt = async (project, use, host, signal) => {
  if (project !== projects.currentProject || busy.value || dialog.value?.open || linkedHost.value) return 'cancelled';
  busy.value = true;
  const request = controller = new AbortController();
  let item: SavedExcerpt | undefined;
  try {
    const records = await listExcerpts(project, request.signal);
    item = records.find(row => row.id === use.excerpt);
  } finally {
    busy.value = false;
  }
  if (signal.aborted || !host.isConnected || project !== projects.currentProject || request.signal.aborted) return 'cancelled';
  if (!item || item.version !== use.version) return 'stale';
  const resume = saved.value?.id === item.id && saved.value.version === item.version && !library.value;
  if (!resume && !mayReplace()) return 'cancelled';
  linkedHost.value = host;
  const closeLinked = () => {
    dialog.value?.close();
    release?.();
  };
  signal.addEventListener('abort', closeLinked, { once: true });
  try {
    await nextTick();
    if (signal.aborted || !dialog.value || !host.isConnected) return 'cancelled';
    if (!resume) load(item);
    present();
    const closed = new Promise<void>(resolve => { release = resolve; });
    await nextTick();
    const index = rows.value.findIndex(row => row.id + 1 === use.lines[0]);
    if (index >= 0) stage.value?.showLine(index);
    await closed;
    return 'returned';
  } finally {
    signal.removeEventListener('abort', closeLinked);
    linkedHost.value = undefined;
    release = undefined;
  }
};
onBeforeUnmount(() => release?.());
defineExpose({ browse, openLinked });

function syncSource(item: SavedExcerpt) {
  sourceRevision = item.hit.revision;
  offset.value = item.hit.offset;
  source.value = item.hit.matched;
  range = undefined;
  if (props.editor && item.hit.display_path === scene.currentFilePath &&
      currentRevision.value === item.hit.revision && typeof scene.scriptData === 'string') {
    range = locateNovelHit(props.editor, scene.scriptData, item.hit) ?? undefined;
    if (range) top = undefined;
  }
}

function load(item: SavedExcerpt) {
  checkedLines.value=[];
  lineEdits.value = {};
  tab.value = 0;
  candidate.value = undefined;
  library.value = null;
  saved.value = item;
  intent.value = item.intent ?? '';
  syncSource(item);
  text.value = item.text;
  speaker.value = item.speaker;
  shots.value = (item.shots ?? []).map(shot => ({ ...shot }));
  locked.value = [...(item.locked_lines ?? [])];
  protectedFrames.value = [...(item.locked_frames ?? [])];
  fork.value = item.fork;
  // 后续与任务也是可编辑对象，不能和保存下来的录制依据共享引用。
  branches.value = JSON.parse(JSON.stringify(item.branches));
  baseline.value = JSON.stringify(script.value);
  status.value = '';
  if (dialog.value) dialog.value.scrollTop = 0;
}

async function save() {
  const project = projects.currentProject;
  const path = scene.currentFilePath;
  if (!project || !path || busy.value) return;
  if (recordingDirty.value) return;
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
    if (previous?.text !== saved.value.text) checkedLines.value = [];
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
    lineEdits.value = {};
    tab.value = 0;
    requestId = newRequestId();
    intent.value = '';
    status.value = '';
    source.value = text.value = selection.value;
    speaker.value = '';
    shots.value = [];
    locked.value = [];
    protectedFrames.value = [];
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
  fromRetakes.value = false;
  retakeFilter.value = { open:false, language:'', excerpt:'' };
  release?.();
  if (review.value) cancelReview();
  candidate.value = undefined;
  if (linkedHost.value || !props.frame) return;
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
function compileStage(track:ExcerptShot[],dialogue=text.value,choices=branches.value) {
  return compileExcerpt(t('excerpt.scene'), speaker.value, dialogue, fork.value ? choices : [],
    attachSource.value ? reference.value ?? undefined : undefined, track);
}
const compileCandidate:BranchCompiler = next=>compileStage(shots.value,text.value,next);
const draft = computed(() => compileStage(shots.value));
const pendingRows=computed(()=>rows.value.flatMap(({id},i)=>lineEdits.value[id]!=null?[i]:[]));
const nextPending=computed(()=>pendingRows.value.find(i=>i>currentLine.value) ?? pendingRows.value[0]);
const trial=shallowRef<{dialogue:string;scenes:NonNullable<ReturnType<typeof compileStage>>['scenes']}>();
watch([tab,draft],()=>{trial.value=undefined;});
watch(lineEdits,()=>{trial.value=undefined;},{deep:true});
function toggleTrial(){
  if (trial.value) {
    trial.value=undefined;
    return;
  }
  const dialogue=lineDraftText(text.value,lineEdits.value);
  const preview=dialogue && Array.from(dialogue).length<=8192 ? compileStage(shots.value,dialogue) : null;
  if (!dialogue || !preview) {
    bus.emit('toast',{type:'warning',message:t('lineBrief.invalidDraft')});
    return;
  }
  trial.value={dialogue,scenes:preview.scenes};
  stage.value?.showLine(pendingRows.value.includes(currentLine.value)?currentLine.value:pendingRows.value[0]);
}
const rehearsal = computed(() => ({
  current:draft.value?.scenes, payload:payload.value,
  // 译文变化只刷新字幕，避免试演副本重新编译并跳回开场。
  get captions() { return recording.value?.captions; },
  preview:(track:ExcerptShot[])=>compileStage(track)?.scenes,
}));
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
.library > button { display: grid; width: 100%; text-align: left; gap: 6px; border-bottom: 1px solid var(--spark-revision-rule); }
.library > button strong, .library > button small { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.spread { display: grid; grid-template-columns: 1.3fr 1fr; }
.script { display: flex; flex-direction: column; min-width: 0; gap: 12px; padding: 0 clamp(16px, 3vw, 32px) 20px; overflow-wrap: anywhere;
  box-sizing: border-box; max-height: 72dvh; overflow: auto; }
.task, .save-row { display:grid; grid-template-columns:minmax(0,1fr); gap:12px; flex-shrink:0; }
.source-tools[open] { display:grid; gap:10px; }
.source-tools > button { margin:6px 4px 0 0; }
.recording-risk { padding:8px 12px; background:var(--spark-revision-wash); overflow-wrap:anywhere; max-height:25dvh; overflow:auto; flex-shrink:0; }
.recording-risk summary { cursor:pointer; color:var(--spark-revision-mark); }
.recording-risk p { margin:6px 0; }
.source-tools summary { color:var(--spark-revision-mark); }
@media(prefers-reduced-motion:no-preference) {
  .task { animation:unfold .22s ease-out; }
  @keyframes unfold { from { opacity:.45; transform:translateY(3px); } }
}
summary, .toggle { cursor: pointer; }
.draft-tools { display:flex; gap:12px; flex-wrap:wrap; }
.pending-line[aria-pressed=true] { background:var(--spark-revision-wash); }
.pending-line { margin-block:6px; color:var(--spark-revision-mark); }
.revise { margin:10px 0; }
.revise input { width:100%; min-width:0; margin:8px 0; }
.revise small { display:block; margin-block:6px; }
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
