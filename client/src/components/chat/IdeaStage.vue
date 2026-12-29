<template>
  <IdeaStageButton v-if="!detached" @click="open()" />
  <Teleport to="body">
    <dialog ref="dialog" aria-labelledby="idea-stage-title">
      <header>
        <h2 id="idea-stage-title">{{ t(linking ? 'sequence.title' : reviewing ? 'gameTrial.title' : 'ideaStage.title') }}</h2>
        <div class="actions">
          <button type="button" :disabled="reading" :title="t('ideaStage.openFile')+' · .json / .arc / .yarn'" @click="picker?.click()"><FolderOpen :size="16" />{{ t('ideaStage.openFile') }}</button>
          <button v-if="!reviewing && !linking" type="button" :disabled="!compiled || !content.seed.trim()" :title="t('ideaStage.fileScope')" @click="exportIdea"><Download :size="16" />{{ t('ideaStage.exportFile') }}</button>
          <button v-if="!linking && (sequenceUsed || tab===2)" type="button" @click="showSequence()">
            <Waypoints :size="16"/>{{ t('sequence.title') }}
          </button>
          <input hidden ref="picker" type="file" multiple accept=".arc,.yarn,.json,application/json" @change="importIdea" />
        </div>
        <button class="close" :aria-label="t('playtest.close')" @click="dialog?.close()"><X :size="18" /></button>
      </header>
      <div class="drafts" v-if="!linking && (slots.length > 1 || review)">
        <button v-for="(slot, index) in slots" :key="slot.id" :aria-pressed="!reviewing && active === index"
          @click="switchTo(index)">{{ t(slot.id===cut?.id ? 'sequence.copy' : index ? 'ideaStage.imported' : 'ideaStage.original') }}<span>{{ slot.content.scene }}</span></button>
        <button v-if="review" :aria-pressed="reviewing" @click="reviewing = true; notice = ''">{{ t('gameTrial.title') }}
          <span v-if="reviews.length === 1 && review.title">{{ review.title }}</span>
        </button>
        <label class="collection" v-if="reviewing && reviews.length > 1">
          <small>{{ t('gameTrial.collection') }} · {{ reviewIndex + 1 }} / {{ reviews.length }}</small>
          <select v-model="reviewIndex" @change="notice = ''">
            <option v-for="(item, i) in reviews" :key="item.id" :value="i">{{ i + 1 }} · {{ item.title || item.filename }}</option>
          </select>
        </label>
      </div>
      <p v-if="notice" class="notice" role="status">{{ t(notice, { name: problemFile }) }}</p>
      <YarnReport ref="report" />
      <KeepAlive v-if="review" :key="reviews[0].id">
        <GameTrialDesk :project="project" v-show="reviewing" :key="review.id" :draft="review" />
      </KeepAlive>
      <SequenceDesk :project="project" v-if="current" v-show="linking" ref="sequence" :current="content" :active="linking"
        :editing="current.id===cut?.id ? editSource : undefined"
        @back="showSequence(false)" @edit="editAct" />
      <div class="spread" v-if="current" v-show="!reviewing && !linking">
        <ExcerptStage ref="stage" v-if="!reviewing && !linking" :key="playback" :scenes="compiled?.scenes" />
        <section class="desk">
          <StageTabs v-model="tab" />
          <div v-if="!project && createProject && tab !== 3" class="actions">
            <button type="button" :disabled="reading || !content.seed.trim()" @click="startProject">
              {{ t('ideaStage.startProject') }}
            </button>
            <small>{{ t('ideaStage.localOnly') }}</small>
          </div>
          <ReadingLetter :compile-candidate="compileCandidate" :active="tab === 3" :key="playback" :project="project" :scenes="compiled?.scenes" :arc="compiled?.arc" :routes="compiled?.routes"
          :branches="content.fork ? content.branches : undefined" @update:branches="content.branches = $event" @locate="(line,branch)=>stage?.followReply(line,branch)" @line="stage?.followReply($event, null)" @branch="stage?.followReply(0, $event)" />
          <div v-if="project" v-show="tab !== 3">
            <p class="notice" role="status" v-if="bindingFailed">
              {{ t('writingScope.failed', { project }) }}
              <button @click="bindWork">{{ t('writingScope.retry') }}</button>
            </p>
            <IdeaShelf v-for="(slot, index) in slots" :key="slot.id" v-show="index === active"
              :scope="scope" :project="project" :content="slot.content"
              :temporary="!!(slot.reviewNote?.trim() || slot.alternative?.trim())" @load="load(slot, $event)" />
          </div>
          <div v-show="tab === 0" class="page">
            <StoryStarts :disabled="reading" @choose="openStarter" />
            <DraftReturn v-if="drafts.length > 1 && active<2 && current.id!==cut?.id" :key="drafts[0].id + ':' + drafts[1].id"
              :working="drafts[0].content" :base="drafts[1].base" :incoming="drafts[1].content" @transfer="bringBack" />
            <label>{{ t(current.sample ? 'ideaStage.sample' : 'ideaStage.seed') }}
              <textarea class="seed" v-model="content.seed" rows="2" maxlength="8192" @input="current.sample = false" />
            </label>
            <label>{{ t('ideaStage.opening') }}
              <textarea v-model="content.novel" rows="6" maxlength="8192" />
            </label>
            <small>{{ t(project ? 'ideaShelf.hint' : 'ideaStage.local') }}</small>
            <div class="actions">
              <button :disabled="!content.novel.trim()" @click="download(content.novel, 'opening.txt')">{{ t('ideaStage.text') }}</button>
              <button class="primary" :disabled="!content.novel.trim()" @click="tab = 1">{{ t('ideaStage.adapt') }} <ArrowRight :size="15" /></button>
            </div>
            <OpeningChapter v-if="project && novelMode" :key="playback" :project="project" :text="content.novel"
              @committed="emit('committed', $event)" />
            <PocketWriting :ready="!!compiled && !!content.seed.trim()" :content="content" />
          </div>
          <div v-show="tab === 1" class="page">
            <label>{{ t('ideaStage.sceneName') }}<input v-model="content.scene" maxlength="128" /></label>
            <label>{{ t('excerpt.speaker') }}<input v-model="content.speaker" :placeholder="t('excerpt.narrator')" maxlength="64" /></label>
            <label>{{ t('excerpt.dialogue') }}<textarea v-model="dialogue" rows="3" maxlength="8192" /></label>
            <small>{{ t(content.dialogue == null ? 'ideaStage.linked' : 'ideaStage.independent') }}</small>
            <button v-if="content.dialogue != null" @click="restore">{{ t('ideaStage.relink') }}</button>
            <label class="toggle"><input v-model="content.fork" type="checkbox" />{{ t('excerpt.fork') }}</label>
            <template v-if="content.fork">
              <div class="branch" v-for="(branch, i) in content.branches" :key="i">
                <b>{{ i ? 'B' : 'A' }}</b>
                <input v-model="branch.label" :placeholder="t('excerpt.choice')" :aria-label="t('excerpt.choice') + (i + 1)" maxlength="128" />
                <textarea v-model="branch.outcome" rows="2" :placeholder="t('excerpt.outcome')" :aria-label="t('excerpt.outcome') + (i + 1)" maxlength="2048" />
              </div>
            </template>
            <div class="actions">
              <button :disabled="!compiled" @click="download(compiled!.arc, 'story.arc')">{{ t('excerpt.download') }}</button>
              <button class="primary" :disabled="!compiled" @click="tab = 2">{{ t('ideaStage.game') }} <ArrowRight :size="15" /></button>
            </div>
          </div>
          <div v-show="tab === 2" class="page">
            <PlayOpening @revise="consequences?.reviseBranch($event)" :draft="compiled" :branches="content.fork ? content.branches : []" :project="project"/>
            <button v-if="current.sample && content.fork && content.branches.every(b => !b.consequence)"
              class="primary" @click="tryQuest">{{ t('questExample.demo') }}</button>
            <BranchConsequences ref="consequences" :draft="compiled" :novel="content.novel" :dialogue="dialogue" @preview="stage?.followReply(0, $event)" v-if="content.fork" v-model="content.branches" lighting :key="playback" />
            <GamePackageExport :compile-candidate="compileCandidate" v-model:intent="content.intent" :key="playback" :arc="compiled?.arc" :routes="compiled?.handoffRoutes"
              :branches="content.fork ? content.branches : undefined" @update:branches="content.branches = $event" :idea="content.seed" :novel="content.novel" />
          </div>
          <details v-show="tab !== 3">
            <summary>{{ t('firstReader.title') }}</summary>
            <div class="destinations">
              <button type="button" :aria-pressed="!external" @click="external=false">{{ t('firstReader.here') }}</button>
              <button type="button" :aria-pressed="external" @click="external=true">{{ t('handoffDesk.title') }}</button>
            </div>
            <template v-if="external">
              <div class="readers">
                <button v-for="[,key] in ideaReaders" :key="key" type="button" :aria-pressed="key===outsideTask"
                  @click="outsideTask=key">{{ t('firstReader.'+key) }}</button>
              </div>
              <p>{{ t('firstReader.outsideHint') }}</p>
            </template>
            <div v-else-if="readers?.length" class="readers">
              <button v-for="reader in readers" type="button" :key="reader.id" :disabled="reader.disabled"
                :aria-pressed="recipient===reader.id" @click="recipient=reader.id">
                <AgentAvatar :agent-id="reader.id" :size="26" aria-hidden="true"/>
                <span>{{ t('firstReader.'+reader.task) }}<small>{{ reader.name }}</small></span>
              </button>
            </div>
            <p v-if="!external">{{ t(project ? 'firstReader.cost' : 'ideaStage.handoff') }}
              <template v-if="project && recipient==='agent_director'">{{ t('firstReader.multi') }}</template>
            </p>
            <template v-if="task==='review'">
              <textarea rows="2" v-model="reviewNote" :placeholder="t('studio.focusHint')" :aria-label="t('studio.focus')" maxlength="1800" />
              <ReadingCard v-model="reviewNote" :limit="1800"/>
            </template>
            <details class="letter-preview" :open="manual || external">
              <summary>{{ t('firstReader.contents',{n:brief.length}) }}</summary>
              <textarea :value="brief" rows="5" readonly :aria-label="t('firstReader.title')" @focus="selectText"/>
            </details>
            <template v-if="external">
              <button type="button" :disabled="!brief" @click="copy">{{ t('voiceEdit.external') }}</button>
              <small v-if="manual || copied" role="status">{{ t(copied?'voiceEdit.copied':'voiceEdit.copyManual') }}</small>
            </template>
            <small v-else-if="unavailable" role="status">{{ t('firstReader.unavailable') }}</small>
            <button type="button" v-if="!external" :disabled="unavailable || !brief" @click="prepare">
              {{ reader ? t('firstReader.prepare',{name:reader.name}) : t('ideaStage.prepare') }}
            </button>
            <details v-if="active===0" :key="current.id" class="letter-preview">
              <summary>{{ t('firstReader.compare') }}</summary>
              <small>{{ t('firstReader.compareHint') }}</small>
              <textarea v-model="current.alternative" rows="4" :aria-label="t('firstReader.compare')"/>
              <small v-if="(current.alternative?.length??0)>8192" role="alert">{{ t('firstReader.tooLong') }}</small>
              <DraftReturn v-else-if="current.alternative?.trim()" pasted
                :working="content" :incoming="alternateOpening" @transfer="bringBack"/>
            </details>
          </details>
        </section>
      </div>
    </dialog>
  </Teleport>
</template>

<script setup lang="ts">
import {useBriefCopy} from '@/composables/useBriefCopy';
import {ideaReaders,type Reader} from './ideaReaders';
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import ReadingCard from '@/components/share/ReadingCard.vue';
import AgentAvatar from '@/components/share/AgentAvatar.vue';
import IdeaStageButton from './IdeaStageButton.vue';
import SequenceDesk from './SequenceDesk.vue';
import { sequenceFormat, type ActIdea } from '@/services/ideaSequence';
import { Waypoints, ArrowRight, Download, FolderOpen, X } from '@lucide/vue';
import { ideaScope, type IdeaContent, type SavedIdea } from '@/services/ideaDrafts';
import OpeningChapter from './OpeningChapter.vue';
import StoryStarts from './StoryStarts.vue';
import PocketWriting from './PocketWriting.vue';
import DraftReturn from './DraftReturn.vue';
import IdeaShelf from './IdeaShelf.vue';
import StageTabs from '@/components/dlg-editor/StageTabs.vue';
import ReadingLetter from '@/components/dlg-editor/ReadingLetter.vue';
import ExcerptStage from '@/components/dlg-editor/ExcerptStage.vue';
import PlayOpening from '../dlg-editor/PlayOpening.vue';
import type { BranchCompiler } from '@/services/gameProposal';
import GamePackageExport from '@/components/dlg-editor/GamePackageExport.vue';
import BranchConsequences from '@/components/dlg-editor/BranchConsequences.vue';
import { openPocketCopy, type PocketFields } from '@/services/pocketReturn';
import { compileIdea, ideaFormat, ideaMaxBytes, parseIdeaFile } from '@/services/ideaFile';
import { downloadBlob } from '@/utils/downloadBlob';
import YarnReport from './YarnReport.vue';
import { importYarn } from '@/services/yarnBridge';
import GameTrialDesk from './GameTrialDesk.vue';
import { reviewDraft, type ReviewDraft } from '@/services/gameTrial';


const props = defineProps<{ readers?:Reader[]; draft: string; project?: string; novelMode?: boolean; detached?: boolean;
  createProject?: (mode: 'novel' | 'script') => Promise<void> }>();
const emit = defineEmits<{ prepare: [text: string, id:string]; committed: [project: string] }>();
const { t } = useI18n();
const dialog = ref<HTMLDialogElement>();
const tab = ref(0);
interface Desk {
  id: number;
  sample: boolean;
  content: Required<IdeaContent>;
  base?: PocketFields;
  reviewNote?:string;
  alternative?:string;
}

const drafts = ref<Desk[]>([]);
const reviews = ref<(ReviewDraft & { id: number; filename: string })[]>([]);
const reviewIndex = ref(0);
const review = computed(() => reviews.value[reviewIndex.value]);
const reviewing = ref(false);
const report = ref<InstanceType<typeof YarnReport>>();
const active = ref(0);
const cut = ref<Desk>();
const editSource=shallowRef<ActIdea>();
const slots = computed(() => cut.value ? [...drafts.value,cut.value] : drafts.value);
const current = computed(() => slots.value[active.value]);
const sequence = ref<InstanceType<typeof SequenceDesk>>();
const linking = ref(false);
const sequenceUsed = ref(false);
const content = computed(() => current.value.content);
const stage = ref<InstanceType<typeof ExcerptStage>>();
const playback = ref(0);
const consequences = ref<InstanceType<typeof BranchConsequences>>();
function tryQuest() {
  const task = t('questExample.name');
  content.value.branches = content.value.branches.map((branch,i)=>({
    ...branch,
    consequence:{
      cost:'', reward:i ? '' : t('questExample.reward'), event:i ? '' : t('questExample.signal'),
      text:t(i ? 'questExample.lost' : 'questExample.safe'),
      quest:{name:task,step:i?'fail':'complete',
        requires:i?'':t('questExample.requires'), excludes:i?'':t('questExample.excludes')},
    },
  }));
  consequences.value?.selectBranch(0);
}
const notice = ref('');
const problemFile = ref('');
const reading = ref(false);
const picker = ref<HTMLInputElement>();
let serial = 0;
let previous: string | undefined;
let prepared: string | undefined;

function showSequence(value=true) {
  sequenceUsed.value = true;
  reviewing.value = false;
  linking.value = value;
  notice.value = '';
  if (dialog.value) dialog.value.scrollTop = 0;
}

function editAct(source: ActIdea|null, n:number) {
  if (cut.value && !window.confirm(t('sequence.discard'))) return;
  editSource.value=source??undefined;
  cut.value = {id:++serial, sample:false, content:source ? parseIdeaFile(source).content : {
    scene:t('sequence.newLabel',{n}), seed:'', novel:'', intent:'', speaker:'', dialogue:null, fork:false,
    branches:[{label:'',outcome:''},{label:'',outcome:''}],
  }};
  switchTo(drafts.value.length);
  tab.value = source ? 1 : 0;
  if (dialog.value) dialog.value.scrollTop = 0;
}

function switchTo(index: number) {
  linking.value = false;
  reviewing.value = false;
  active.value = index;
  playback.value++;
  tab.value = 0;
  notice.value = '';
}

function bringBack(fields: Pick<IdeaContent, 'seed' | 'novel'>) {
  const slot = drafts.value[0];
  Object.assign(slot.content, fields);
  slot.sample = false;
  if (active.value !== 0) switchTo(0);
}

function load(slot: Desk, item: SavedIdea) {
  const { seed, novel, dialogue, speaker, fork, branches, scene, intent } = item;
  slot.base = undefined;
  slot.reviewNote = undefined;
  slot.alternative = undefined;
  slot.content = { scene: scene || t('excerpt.scene'), intent: intent ?? '', seed, novel, dialogue, speaker, fork, branches };
  slot.sample = false;
  switchTo(active.value);
}

const dialogue = computed({
  get: () => content.value.dialogue ?? content.value.novel,
  set: (value: string) => { content.value.dialogue = value === content.value.novel ? null : value; },
});
const alternateOpening=computed(()=>({seed:content.value.seed,novel:current.value.alternative??''}));
const compileCandidate:BranchCompiler = next=>compileIdea({...content.value,branches:next},content.value.scene ?? '');
const compiled = computed(() => current.value && compileIdea(content.value, content.value.scene ?? ''));
const recipient=ref('agent_director');
const reviewNote=computed({
  get:()=>current.value.reviewNote ?? '',
  set:(value:string)=>{current.value.reviewNote=value;},
});
const reader=computed(()=>props.readers?.find(item=>item.id===recipient.value));
const unavailable=computed(()=>reader.value?.disabled ?? (recipient.value!=='agent_director' || !!props.readers?.length));
const external=ref(false);
const outsideTask=ref<Reader['task']>('seed');
const task=computed(()=>external.value?outsideTask.value:reader.value?.task);
watch(()=>current.value?.content,()=>{outsideTask.value='seed';});
const brief = computed(() => {
  if (!current.value)return '';
  const body=assignment(task.value);
  return external.value && body ? t('firstReader.textOnly')+'\n\n'+body : body;
});
const {copy,copied,manual,selectText}=useBriefCopy(brief);
function assignment(task?:Reader['task']) {
  if (task==='seed') return !content.value.seed.trim()?'':[t('firstReader.seedTask'),content.value.seed].join('\n\n');
  if (task==='rewrite') return !dialogue.value.trim()?'':[t('firstReader.rewriteTask'),dialogue.value].join('\n\n');
  return [
    t(task==='review' ? 'firstReader.reviewTask' : 'ideaStage.assignment'),
    ...(task==='review' && reviewNote.value.trim() ? [reviewNote.value.trim()] : []),
    content.value.seed, t('ideaStage.opening'), content.value.novel,
    t('ideaStage.script'), compiled.value?.arc ?? dialogue.value,
    ...(content.value.intent?.trim() ? [t('gameExport.intent'), content.value.intent.trim()] : []),
  ].join('\n\n');
}

const scope = ref('');
const bindingFailed = ref(false);
let binding: AbortController | undefined;
onBeforeUnmount(() => binding?.abort());

async function bindWork() {
  if (!props.project || scope.value || binding) return;
  binding = new AbortController();
  bindingFailed.value = false;
  try {
    scope.value = await ideaScope(props.project, binding.signal);
  } catch {
    bindingFailed.value = true;
  } finally {
    binding = undefined;
  }
}

defineExpose({ open });

async function startProject() {
  if (!props.createProject || props.project || !dialog.value?.open || reading.value) return;
  // 原生模态框会让外部的创建窗口无法交互。只临时关闭，不重新解析或替换手稿。
  dialog.value.close();
  try {
    await props.createProject(tab.value === 0 ? 'novel' : 'script');
  } finally {
    // 等本次 Escape 的浏览器默认关闭动作结束，否则它会把刚恢复的原生窗口一起关闭。
    await new Promise(resolve => setTimeout(resolve, 0));
    if (dialog.value?.isConnected) {
      dialog.value.showModal();
      void bindWork();
    }
  }
}

function open(idea?: string) {
  if (!bindingFailed.value) void bindWork();
  const draft = (idea ?? props.draft).trim();
  if ((draft || previous == null || idea != null) && draft !== previous && draft !== prepared && (previous == null || window.confirm(t('ideaStage.replace')))) {
    previous = draft;
    prepared = undefined;
    drafts.value[0] = { id: ++serial, sample: !draft, content: {
      scene: t('excerpt.scene'), intent: '', seed: draft || t('ideaStage.example'),
      novel: draft || t('ideaStage.prose'), dialogue: null, speaker: '', fork: !draft,
      branches: ['a', 'b'].map(key => ({
        lightMain: !draft && key === 'b',
        label: draft ? '' : t(`ideaStage.${key}`),
        outcome: draft ? '' : t(`ideaStage.${key}End`),
      })),
    } };
    switchTo(0);
  }
  dialog.value?.showModal();
}

function openCopy(value:unknown) {
  const { content: incoming, base } = openPocketCopy(value);
  if (drafts.value[1] && !window.confirm(t('ideaStage.replaceFile'))) return;
  // 每份来稿独立挂载草稿架，保存时不能继承当前项目草稿的 ID 与版本。
  drafts.value[1] = { id: ++serial, sample: false, content: incoming, base };
  switchTo(1);
  notice.value = 'ideaStage.fileOpened';
}

function openStarter(value:unknown) {
  if (reading.value) return;
  try { openCopy(value); }
  catch { notice.value='ideaStage.badFile'; }
}

async function importIdea() {
  const files = Array.from(picker.value?.files ?? []);
  const file = files[0];
  if (!file || reading.value) return;
  picker.value!.value = '';
  notice.value = '';
  reading.value = true;
  const arc = /\.arc$/i.test(file.name);
  let multi = arc || /\.handoff\.json$/i.test(file.name);
  let currentFile = file;
  try {
    if (files.length > 128 || files.reduce((n, item) => n + item.size, 0) > 16 * 1024 * 1024) {
      notice.value = 'gameTrial.collectionLimit';
      return;
    }
    if (files.some(item=>/\.yarn$/i.test(item.name))) {
      if (files.length!==1 || file.size>256*1024) {
        notice.value='yarn.single';
        return;
      }
      const raw=await file.text();
      if (!dialog.value?.open) return;
      const yarn=importYarn(raw);
      if (yarn.blocked) {report.value?.show(yarn);return;}
      if (review.value && !window.confirm(t('gameTrial.replace'))) return;
      reviewIndex.value=0;
      reviews.value=[{...reviewDraft(yarn.source),yarn,routes:yarn.routes,id:++serial,filename:file.name,title:file.name}];
      linking.value=false;
      reviewing.value=true;
      return;
    }
    async function read(item: File) {
      currentFile = item;
      if (item.size > 2 * 1024 * 1024) throw new Error('size');
      const raw = await item.text();
      return /\.arc$/i.test(item.name) ? raw : JSON.parse(raw);
    }
    const value = await read(file);
    if (!dialog.value?.open) return;
    if (files.length === 1 && value?.format === sequenceFormat) {
      try {
        if (file.size > ideaMaxBytes) throw new Error('size');
        if (sequence.value?.load(value)) showSequence();
      } catch { notice.value = 'sequence.bad'; }
      return;
    }
    if (files.length > 1 || arc || value?.format === 'sparkarc.handoff.v1') {
      multi = true;
      const next: typeof reviews.value = [];
      for (const item of files) {
        const data = item === file ? value : await read(item);
        if (!dialog.value?.open) return;
        if (typeof data === 'string' && !/\.arc$/i.test(item.name)) throw new Error('format');
        next.push({ ...reviewDraft(data), filename: item.name, id: ++serial });
      }
      if (review.value && !window.confirm(t('gameTrial.replace'))) return;
      reviewIndex.value = 0;
      reviews.value = next;
      linking.value=false;
      reviewing.value = true;
      return;
    }
    if (file.size > ideaMaxBytes) throw new Error('size');
    openCopy(value);
  } catch {
    problemFile.value = currentFile.name;
    notice.value = files.length > 1 ? 'gameTrial.collectionError'
      : multi ? 'gameTrial.fileError' : 'ideaStage.badFile';
  } finally {
    reading.value = false;
  }
}

function exportIdea() {
  try {
    const file = { format: ideaFormat, ...content.value };
    parseIdeaFile(file);
    const blob = new Blob([JSON.stringify(file, null, 2)], { type: 'application/json' });
    if (blob.size > ideaMaxBytes) throw new Error('size');
    downloadBlob(blob, 'SparkArc.idea.json');
    notice.value = 'ideaStage.fileScope';
  } catch {
    notice.value = 'ideaStage.badFile';
  }
}

function restore() {
  if (window.confirm(t('ideaStage.restore'))) content.value.dialogue = null;
}
function prepare() {
  if (external.value || unavailable.value || !brief.value) return;
  if (props.draft.trim() && props.draft.trim() !== previous && props.draft.trim() !== prepared &&
      !window.confirm(t('firstReader.replace'))) return;
  prepared = brief.value;
  emit('prepare', prepared, recipient.value);
  dialog.value?.close();
}
function download(body: string, name: string) {
  downloadBlob(new Blob([body], { type: 'text/plain;charset=utf-8' }), name);
}
</script>

<style scoped>
button { cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 6px; font: inherit;
  color: inherit; background: transparent; border: 1px solid var(--spark-revision-rule); padding: 8px 12px; border-radius: var(--spark-radius-sm); }
button:disabled { opacity: .5; cursor: default; }
button:enabled:hover, button:focus-visible { outline: 1px solid var(--spark-revision-mark); }
dialog { width: min(1040px, 95vw); padding: 0; margin: auto; border: 1px solid var(--spark-revision-rule);
  border-radius: var(--spark-radius); color: var(--spark-revision-ink); background: var(--spark-revision-paper);
  max-height: 93dvh; font: 14px/1.55 var(--spark-font); overflow: auto; overscroll-behavior: contain; }
dialog::backdrop { background: color-mix(in srgb, var(--spark-stage-bg) 68%, transparent); backdrop-filter: blur(5px); }
header, .actions { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
header { padding: 12px 18px; position: sticky; top: 0; background: inherit; z-index: 2; border-bottom: 1px solid var(--spark-revision-rule); }
header button { border: none; }
h2 { font-size: 18px; margin: 0; }
.destinations {display:flex;flex-wrap:wrap;gap:6px;margin-top:12px}
.destinations button {background:none;border:none;border-radius:0;border-bottom:2px solid transparent}
.destinations button[aria-pressed=true] {border-bottom-color:var(--spark-revision-mark)}
.letter-preview {margin:8px 0}
.letter-preview summary {padding:6px 0;cursor:pointer}
.readers {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,12em),1fr));gap:6px;margin-block:10px}
.readers button {justify-content:start;text-align:start;border-color:transparent;padding:6px;line-height:1.5}
.readers button[aria-pressed=true] {border-color:var(--spark-revision-rule);background:linear-gradient(105deg,var(--spark-revision-wash),transparent)}
.readers small {display:block;color:var(--spark-text-muted)}
.spread { display: grid; grid-template-columns: 1.1fr 1fr; }
.desk > nav { margin-bottom: 15px; }
.desk { min-width: 0; max-height: 72dvh; overflow: auto; padding: 0 clamp(16px, 3vw, 32px) 24px; box-sizing: border-box; }
b { font: 12px var(--spark-mono); color: var(--spark-revision-mark); }
.page { display: grid; gap: 12px; animation: enter .24s ease-out; }
.drafts { display: flex; flex-wrap: wrap; gap: 6px; padding: 8px 16px; background: var(--spark-revision-wash); }
.collection { display: flex; align-items: center; margin-inline-start: auto; gap: 10px; min-width: 0; }
.collection small { flex-shrink: 0; }
.collection select { min-width: 0; max-width: 24ch; color: inherit; font: inherit; padding: 5px 9px;
  border: 1px solid var(--spark-revision-rule); border-radius: var(--spark-radius-sm); background: var(--spark-revision-paper); }
.drafts button { min-width: 0; overflow-wrap: anywhere; border-color: transparent; padding-block: 4px; }
.drafts span { max-width: 14ch; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.drafts [aria-pressed=true] { border-color: var(--action-edge); color: var(--action-ink); background: var(--action-paper); }
.notice { margin: 6px 18px; font-size: 13px; }
textarea.seed { font-size: 18px; border: none; background: var(--spark-revision-wash); }
label { display: grid; gap: 6px; }
.toggle { display: flex; align-items: center; }
.branch { display: grid; align-items: center; gap: 6px 10px; grid-template-columns: auto minmax(0,1fr); }
.branch textarea { grid-column: 2; }
input:not([type=checkbox]), textarea { font: inherit; font-size: 16px; color: inherit; background: transparent; padding: 9px; width: 100%;
  box-sizing: border-box; border: 1px solid var(--spark-revision-rule); border-radius: var(--spark-radius-sm); resize: vertical; }
small, details { font-size: 13px; color: var(--spark-text); }
.primary { background: var(--action-paper); color: var(--action-ink); border: 1px solid var(--action-edge); }
details { margin-top: 18px; }
summary { cursor: pointer; }
@keyframes enter { from { opacity: 0; transform: translateY(5px); } }
@media (prefers-reduced-motion: reduce) { .page { animation: none; } }
@media (max-width: 740px) {
  header { padding: 6px 12px; gap: 0; }
  header .actions { order: 2; width: 100%; justify-content: start; gap: 0; }
  header button { padding: 6px; font-size: 13px; }
  .drafts { padding: 5px 10px; }
  .collection { width: 100%; justify-content: space-between; }
  .collection select { max-width: none; flex: 1; }
  .drafts button { flex: 1; flex-wrap: wrap; line-height: 1.2; }
  .drafts span { max-width: 9ch; font-size: 12px; }
  .spread { grid-template-columns: minmax(0,1fr); }
  .desk { max-height: none; overflow: visible; }
}
</style>
