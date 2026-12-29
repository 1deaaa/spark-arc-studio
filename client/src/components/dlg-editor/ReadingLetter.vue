<template>
  <section v-show="active" class="letter">
    <div v-if="opened" class="sheet">
      <label v-if="original && (original.lines.length>1 || original.branches.length || scope!=='all')" class="scope">
        {{ t('letter.sendScope') }}
        <select v-model="scope" :disabled="busy">
          <option v-if="!edition && scope!=='prefix'" :value="scope" disabled>{{ t('letter.missingScope') }}</option>
          <option value="all">{{ fullLabel }}</option>
          <option v-if="original.lines.length>1 || scope==='prefix'" value="prefix">{{ t('letter.prefix') }}</option>
          <option v-if="original.branches.length" value="opening">{{ t('letter.openingOnly') }}</option>
          <option v-for="branch in original.branches" :key="branch.label" :value="'only:'+branch.label">
            {{ t('letter.onePath',{label:branch.label}) }}
          </option>
        </select>
      </label>
      <label v-if="original && scope==='prefix' && original.lines.length>1">
        {{ t('letter.lastSent') }}
        <select v-model="limit" :disabled="busy">
          <option v-if="!edition" :value="limit" disabled>{{ t('letter.cutChanged') }}</option>
          <option v-for="(line,i) in original.lines.slice(0,-1)" :key="i" :value="i+1">{{ i+1 }} · {{ line.slice(0,30) }}</option>
        </select>
      </label>
      <p v-if="!copy" role="alert">{{ t(!original ? 'batch.incomplete' : scope==='prefix' ? 'letter.cutChanged' : 'letter.missingScope') }}</p>
      <template v-else>
        <div class="switch">
          <button v-for="item in panes" :key="item" :aria-pressed="pane === item" @click="pane=item">
            {{ t('postDesk.'+item) }}<b v-if="item === 'answers' && replies.length">{{ replies.length }}</b>
          </button>
        </div>
        <p v-if="unavailable" role="status">{{ t('letter.unavailable') }}</p>
        <div v-show="pane === 'compose'" class="sheet">
          <label>{{ t('letter.heading') }}
            <input v-model="title" maxlength="80" :placeholder="t('letter.letter')"/>
          </label>
          <label v-if="scope!=='prefix' && !copy.branches.length && copy.lines.length > 1">
            {{ t('letter.stop') }}
            <select :value="copy.pause" @change="pause = Number(($event.target as HTMLSelectElement).value)">
              <option v-for="(line,i) in copy.lines" :value="i+1" :key="i">{{ i+1 }} · {{ line.slice(0,30) }}</option>
            </select>
            <small v-if="copy.pause<copy.lines.length">{{ t('letter.revealLater',{n:copy.lines.length-copy.pause}) }}</small>
          </label>
          <small v-if="scope==='prefix'" role="status">{{ t('letter.excluded',{n:copy.lines.length}) }}</small>
          <label>{{ t('letter.ask') }}
            <textarea v-model="question" rows="2" maxlength="240" :placeholder="suggestion"/>
          </label>
          <LetterClues v-if="project && chapter" :key="JSON.stringify([project,chapter])" :project="project" :chapter="chapter" @change="lead=$event" />
          <small v-if="lead.length">{{ t('clueMail.attached',{n:lead.length}) }}</small>
          <details class="enclosure">
            <summary><Eclipse :size="16"/>{{ t('studioTask.extras') }}<b v-if="copy.imprint">✓</b></summary>
            <label>{{ t('studioTask.hint') }}
              <input v-model="imprint" :placeholder="t('studioTask.example')" maxlength="64" />
            </label>
          </details>
          <small v-if="copy.imprint">{{ t('studioTask.extras') }} · {{ copy.imprint }}</small>
          <small>{{ t(copy.branches[0]?.turns?'sequenceMail.scope':'letter.scope', { lines:copy.lines.length, forks:copy.branches.length }) }}</small>
          <details class="enclosure">
            <summary><BookOpen :size="15"/>{{ t(copy.branches[0]?.turns?'sequenceMail.proof':'letter.checkScope') }}</summary>
            <small>{{ t('letter.manualScope') }}</small>
            <ReadingProof :copy="copy" />
          </details>
          <small>{{ t('letter.offline') }}</small>
          <label v-if="languages.length">{{ t('letter.attachLanguage') }}
            <select v-model="language">
              <option value="">{{ t('letter.originalOnly') }}</option>
              <option v-for="tag in languages" :key="tag" :value="tag">{{ tag }}</option>
            </select>
          </label>
          <details v-if="translations" class="enclosure">
            <summary>{{ t('letter.attached', { n:included.length }) }}</summary>
            <small>{{ t('letter.translateScope') }}</small>
            <p v-for="(text, i) in included" :key="i">{{ text }}</p>
          </details>
          <div class="row">
            <button :disabled="!version" @click="preview()"><BookOpen :size="15"/>{{ t('letter.preview') }}</button>
            <button :disabled="!version" @click="download"><Download :size="15"/>{{ t('letter.export') }}</button>
          </div>
          <ReadingLinks v-if="project && version" :snapshot="snapshot" @compare="compareSent" />
        </div>
        <p v-if="!unavailable && !version && pane !== 'compose'">{{ t('postDesk.loading') }}</p>
        <ReadingCompare ref="comparison" v-show="version && pane === 'compare'" :copy="copy" :version="version" :replies="replies"
          :title="title.trim() || t('letter.letter')" :question="question.trim() || suggestion"
          @line="emit('line',$event)" @restore="restore" @revisit="preview"
          @locate="(line,branch)=>emit('locate',line,sourceBranch(branch))" />
        <div v-show="pane === 'answers'" class="sheet">
          <small>{{ t('letter.local') }}</small>
          <div v-if="version && bundles.length" class="bundles">
            <small>{{ t('letter.sorted') }}</small>
            <button v-for="row in bundles" type="button" :key="row.scope" :disabled="busy" @click="scope=row.scope">
              <Inbox :size="14" />{{ row.label }} · {{ t('letter.letters',{n:row.count}) }}
            </button>
          </div>
          <div class="row">
            <input hidden ref="file" type="file" multiple accept=".json,application/json" @change="read"/>
            <button :disabled="!version || busy" @click="file?.click()"><Inbox :size="15"/>{{ t('letter.receive') }}</button>
            <button :aria-expanded="pasting" @click="pasting = !pasting">{{ t('letter.paste') }}</button>
          </div>
          <template v-if="pasting">
            <textarea v-model="pasted" rows="2" maxlength="16384" :aria-label="t('letter.paste')"/>
            <button :disabled="!version || !pasted.trim()" @click="acceptPaste">{{ t('letter.read') }}</button>
          </template>
          <p v-if="status" role="status">{{ status }}</p>
          <button v-if="selected.length" @click="decisionDesk?.scrollIntoView({ block:'nearest' })">
            {{ t('postDesk.selection',{ n:selected.length }) }}
          </button>
          <template v-if="replies.length">
            <small v-if="copy.imprint">{{ t('studioTask.stats',{n:inspections,total:replies.length}) }}</small>
            <div v-for="(fork,i) in copy.branches" :key="i" class="bar"
              :style="{'--portion': (100 * counts[i] / replies.length) + '%'}">
              <span>{{ branchMark(i) }} · {{ fork.label }}</span><b>{{ counts[i] }} / {{ replies.length }}</b>
            </div>
            <section v-if="marks.length" class="marks">
              <small>{{ t('letter.influence') }}</small>
              <button v-for="mark in marks" :key="mark.line" :aria-pressed="filter === mark.line"
                @click="filter = filter === mark.line ? null : mark.line">
                <span>{{ mark.line+1 }} · {{ copy.lines[mark.line] }}</span>
                <b v-if="!copy.branches.length">✦ {{ mark.total }}</b>
                <b v-for="(n,k) in mark.counts" v-else :key="k">{{ branchMark(k) }} {{ n }}</b>
              </button>
            </section>
            <details v-if="grouped.length" class="agreement">
              <summary>{{ t('letter.common',{n:grouped.length}) }}</summary>
              <details v-for="group in grouped" :key="group.key">
                <summary>
                  <b>{{ t('letter.letters',{n:group.replies.size}) }}</b>
                  {{ group.prefix ? group.prefix + ' · ' : '' }}{{ group.quote }}
                </summary>
                <template v-for="reply in matching" :key="reply.id">
                  <template v-for="i in group.replies.get(reply.id) ?? []" :key="i">
                    <p v-if="reply.margins">
                      <button v-if="reply.branch !== null && copy.branches[reply.branch].turns && group.at >= copy.lines.length + (copy.lead?.length ?? 0)"
                        type="button" @click="emit('locate',group.at-copy.lines.length-(copy.lead?.length ?? 0),sourceBranch(reply.branch))">
                        {{ copy.branches[reply.branch].label }} <ArrowUpRight :size="14"/>
                      </button>
                      <small v-else-if="reply.branch !== null">{{ copy.branches[reply.branch].label }}　</small>
                      {{ reply.margins[i].comment }}
                      <span v-if="reply.margins[i].suggestion"> → {{ reply.margins[i].suggestion }}</span>
                    </p>
                  </template>
                </template>
              </details>
            </details>
            <small v-if="hasMargins">{{ t('letter.saveReview') }}</small>
            <button v-if="hasMargins" :aria-pressed="pendingOnly" @click="pendingOnly=!pendingOnly">
              {{ t(pendingOnly ? 'letter.seeAll' : 'letter.pending',{n:openCount}) }}
            </button>
            <small v-if="pendingOnly && !filtered.length">{{ t('letter.noPending') }}</small>
            <article v-for="(reply,i) in filtered" :key="reply.id">
              <label class="pick" v-if="canRetest"><input type="checkbox" v-model="chosen" :value="reply.id" />{{ t('three.pick') }}</label>
              <div class="reply-title"><small>№ {{ i+1 }}　{{ reply.question }}</small>
                <button :aria-label="t('postDesk.forget')" :title="t('postDesk.forget')" @click="forget(reply.id)"><X :size="14"/></button>
              </div>
              <button v-if="reply.line !== null" class="quote" @click="emit('line',reply.line)">
                <Bookmark :size="14"/> {{ reply.line+1 }} · {{ copy.lines[reply.line] }}
              </button>
              <slot v-if="reply.line !== null" name="origin" :line="reply.line" :quote="copy.lines[reply.line]" />
              <button type="button" @click="preview(reply)">
                <BookOpen :size="15"/>{{ t('letter.revisit') }}
                <small v-if="reply.paper">{{ reply.paper.size }} px
                  {{ reply.paper.ink ? t('letter.readingInk') : '' }} {{ reply.paper.still ? t('letter.readingStill') : '' }}
                </small>
              </button>
              <small v-if="reply.inspection">{{ t('studioTask.' + reply.inspection) }}</small>
              <p v-if="reply.before"><b>{{ t('letter.first') }}</b>　{{ reply.before }}</p>
              <button v-if="reply.branch !== null" @click="emit('branch',sourceBranch(reply.branch))">
                <GitFork :size="15"/>{{ copy.branches[reply.branch].label }} <ArrowUpRight :size="14"/>
              </button>
              <small v-if="reply.suspicion !== undefined">{{ t('letter.suspect') }} · {{ readingPath(copy,reply.branch)[reply.suspicion] }}</small>
              <small v-if="reply.confirmation !== undefined">{{ t('letter.certain') }} · {{ readingPath(copy,reply.branch)[reply.confirmation] }}</small>
              <p v-if="reply.after"><b>{{ t('letter.after') }}</b>　{{ reply.after }}</p>
              <ReplyMargins :copy="copy" :reply="reply" :pending-only="pendingOnly" @toggle="toggle(reply,$event)"
                @locate="(line,branch)=>emit('locate',line,branch===null ? null : sourceBranch(branch))">
                <template v-if="scenes && !passage" #stage="{ line, branch, quote, text }">
                  <TrialStage :scenes="scenes" :payload="payload" :index="line"
                    :route="branch===null ? -1 : sourceBranch(branch)" :replacement="{ quote,text }" />
                </template>
                <template #revise="suggestion"><slot name="revise" v-bind="suggestion" /></template>
                <template #origin="position"><slot name="origin" v-bind="position" /></template>
              </ReplyMargins>
            </article>
            <div ref="decisionDesk" v-if="canRetest && selected.length">
              <LetterDecision :routes="retestRoutes" :arc="arc!" :positions="positions" :copy="copy"
                :replies="selected" :version="version" :branches="branches" :compile-candidate="compileCandidate" @update:branches="emit('update:branches',$event)" />
            </div>
          </template>
          <small v-if="version && older">{{ t('letter.older', { n:older }) }}</small>
        </div>
      </template>
    </div>
    <dialog ref="viewer" @close="clearPreview" :aria-label="t('letter.preview')">
      <div class="viewer-head">
        <small v-if="archive">{{ t('batch.history') }} · {{ archive.version.slice(0,8) }}</small>
        <nav v-if="notes.length>1" :aria-label="t('letter.margins')">
          <button v-for="(note,k) in notes" :key="k" type="button" :aria-pressed="k===currentNote"
            :aria-label="t('letter.pickQuote')+' '+(note.at+1)" @click="showNote(k)">{{ k+1 }}</button>
        </nav>
        <button @click="viewer?.close()"><X :size="18"/>{{ t('letter.back') }}</button>
      </div>
      <div v-if="notes[currentNote]" class="viewer-note">
        <small>{{ t('letter.pickQuote') }} · {{ notes[currentNote].at+1 }}</small>
        {{ notes[currentNote].comment }}
        <p v-if="notes[currentNote].suggestion">{{ t('letter.proposal') }} · {{ notes[currentNote].suggestion }}</p>
      </div>
      <iframe v-if="page" sandbox="allow-scripts allow-downloads" :title="t('letter.preview')" :srcdoc="page"/>
    </dialog>
  </section>
</template>
<script setup lang="ts">
import { computed, ref, shallowRef, watch, defineAsyncComponent } from 'vue';
import { useI18n } from 'vue-i18n';
import { ArrowUpRight, Bookmark, BookOpen, Download, GitFork, Inbox, X, Eclipse } from '@lucide/vue';
import type { BranchCompiler } from '@/services/gameProposal';
import type { StageBranch } from '@/services/excerptScene';
import type { LetterRoute } from '@/services/readingDecision';
import LetterDecision from './LetterDecision.vue';
import TrialStage from './TrialStage.vue';
import type { PresentationPayload } from '@/services/presentationService';
import type { ArcScene } from '@/services/arcParser';
import { readingPassage, readerPosition, letterEdition, readingPath, type ReaderCopy, letterKeys, letterEditions, parseReply, printLetter, readerCopy } from '@/services/readingLetter';
const ReadingLinks = defineAsyncComponent(() => import('./ReadingLinks.vue'));
const LetterClues = defineAsyncComponent(() => import('./LetterClues.vue'));
import ReplyMargins from './ReplyMargins.vue';
import { commonMargins, type ReviewedReply, type ReadingBatch } from '@/services/readingBatch';
import type {ReadingPositions} from '@/services/readingDecision';
import ReadingProof from './ReadingProof.vue';
import ReadingCompare from './ReadingCompare.vue';
import { downloadBlob } from '@/utils/downloadBlob';

import { letterCaptions, letterLanguages } from '@/services/letterCaptions';
import type { SavedExcerpt } from '@/services/excerptDrafts';

const props = defineProps<{ recorded?:SavedExcerpt; active:boolean; payload?:PresentationPayload; positions?:ReadingPositions; passage?:ReaderCopy; scenes?: ArcScene[]; project?:string; chapter?:string; arc?:string; routes?: readonly LetterRoute[]; compileCandidate?:BranchCompiler; branches?:StageBranch[] }>();
const emit = defineEmits<{ locate:[line:number,branch:number|null]; line:[index:number]; branch:[index:number]; 'update:branches':[items:StageBranch[]] }>();
const { t, locale } = useI18n();
const panes = ['compose','answers','compare'] as const;
const pane = ref<typeof panes[number]>('compose');
const comparison = ref<InstanceType<typeof ReadingCompare>>();
function compareSent(batch:ReadingBatch) {
  if (version.value && comparison.value?.openArchive(batch)) pane.value = 'compare';
}
const opened = ref(false);
watch(() => props.active, active => { if (active) opened.value = true; }, { immediate:true });
const decisionDesk = ref<HTMLElement>();
const title = ref('');
const question = ref('');
const pause = ref<number>();
const viewer = ref<HTMLDialogElement>();
const page = ref('');
const scope=ref('all');
const limit=ref(1);
const versions=shallowRef<Awaited<ReturnType<typeof letterEditions>>>([]);
const version=computed(()=>versions.value.find(entry=>entry.scope===scope.value)?.version ?? '');
const unavailable = ref(false);
const file = ref<HTMLInputElement>();
const status = ref('');
const inbox = ref<ReviewedReply[]>([]);
const chosen = ref<string[]>([]);
const isSequence=computed(()=>!!props.passage?.branches[0]?.turns);
const selected = computed(() => replies.value.filter(item => chosen.value.includes(item.id)).map(note=>({
  ...note,branch:note.branch===null || isSequence.value ? note.branch : sourceBranch(note.branch),
})));
watch([() => props.arc, version], () => { chosen.value = []; });
const pasting = ref(false);
const pasted = ref('');
const busy = ref(false);
const lead = ref<string[]>([]);
const imprint = ref('');
watch([() => props.project, () => props.chapter], () => { lead.value=[]; imprint.value=''; });
const original = computed<ReaderCopy|null>(() => {
  if (props.passage) {
    const {lines}=props.passage;
    if (!lines.length) return null;
    const branches=props.passage.branches;
    const result=readingPassage(lines,branches,pause.value);
    if (imprint.value.trim()) result.imprint=imprint.value.trim();
    return result;
  }
  const count = props.scenes?.[0]?.dia.length;
  if (!count || !props.scenes) return null;
  const result: ReaderCopy = readerCopy(props.scenes, pause.value ?? count - 1);
  if (props.project && props.chapter && lead.value.length) result.lead = lead.value;
  if (imprint.value.trim()) result.imprint = imprint.value.trim();
  return result;
});
const fullLabel=computed(()=>{
  const branches=original.value?.branches;
  if (!branches?.length) return t('letter.whole');
  return branches[0].turns ? t('sequenceMail.included',{n:branches.length}) : t('letter.allPaths');
});
const edition=computed(()=>original.value && letterEdition(original.value,scope.value,pause.value,limit.value));
const copy=computed(()=>edition.value?.copy ?? null);
const language = ref('');
const languages = computed(() => props.active && props.recorded ? letterLanguages(props.recorded) : []);
watch([scope, limit, () => props.recorded, () => props.active], () => { language.value = ''; }, { flush:'sync' });
const translations = computed(() => props.recorded && copy.value && languages.value.includes(language.value)
  ? letterCaptions(props.recorded, copy.value, language.value) : undefined);
const included = computed(() => translations.value
  ? [...translations.value.main, ...translations.value.branches.flat()].filter(Boolean) : []);
// 多幕的公开编号随寄送范围重排。只向复测交出该版本已核对过的路线。
const retestRoutes=computed(()=>{
  const routes=props.routes ?? [];
  if (!isSequence.value) return routes;
  if (!edition.value) return [];
  const {indices,copy}=edition.value;
  const included=indices.map(i=>routes[i]);
  return included.every((route,i)=>route && JSON.stringify(route.choices)===
    JSON.stringify(copy.branches[i]?.turns?.map(turn=>turn.label))) ? included : [];
});
const canRetest=computed(()=>!!props.arc && !!retestRoutes.value.length && scope.value!=='opening' && scope.value!=='prefix');
function branchMark(index:number) {
  return copy.value?.branches[index]?.turns ? String(sourceBranch(index)+1) : String.fromCharCode(65+sourceBranch(index));
}
function sourceBranch(index:number) {
  return edition.value!.indices[index];
}
// 编辑中的空白可能使编译稿短暂失效。不可悄悄把已不可见的铺垫附到下一封信里。
watch(copy, next => { if (!next && lead.value.length) lead.value = []; });
const suggestion = computed(() => t(copy.value?.branches.length===1 ? 'letter.oneAsk'
  : copy.value?.branches.length ? 'letter.forkAsk'
  : copy.value?.pause === copy.value?.lines.length ? 'letter.endAsk' : 'letter.nextAsk'));
const replies = computed(() => inbox.value.filter(note => note.version === version.value));
const inspections = computed(() => replies.value.filter(r => r.inspection === 'text' || r.inspection === 'light').length);
const filter = ref<number | null>(null);
const pendingOnly = ref(false);
const matching = computed(() => replies.value.filter(note => filter.value === null || note.line === filter.value));
const pending = (reply:ReviewedReply) => (reply.margins?.length ?? 0) - (reply.resolved?.length ?? 0);
const hasMargins = computed(()=>replies.value.some(r=>r.margins?.length));
const grouped = computed(()=>copy.value ? commonMargins(copy.value,matching.value) : []);
const openCount = computed(()=>matching.value.reduce((sum,r)=>sum+pending(r),0));
const filtered = computed(()=>pendingOnly.value ? matching.value.filter(r=>pending(r)>0) : matching.value);
function toggle(reply:ReviewedReply,index:number) {
  const resolved = new Set(reply.resolved);
  if (resolved.has(index)) resolved.delete(index);
  else resolved.add(index);
  reply.resolved = [...resolved];
}
const marks = computed(() => {
  const grouped = new Map<number, { line:number; total:number; counts:number[] }>();
  for (const note of replies.value) {
    if (note.line === null) continue;
    const entry = grouped.get(note.line) ?? { line:note.line, total:0, counts:copy.value?.branches.map(() => 0) ?? [] };
    entry.total++;
    if (note.branch !== null) entry.counts[note.branch]++;
    grouped.set(note.line, entry);
  }
  return [...grouped.values()].sort((a,b) => b.total - a.total || a.line - b.line);
});
const counts = computed(() => copy.value?.branches.map((_, i) => replies.value.filter(note => note.branch === i).length) ?? []);

const bundles=computed(()=>{
  const totals=new Map<string,number>();
  const rows:{scope:string;label:string;count:number}[]=[];
  for (const note of inbox.value) totals.set(note.version,(totals.get(note.version)??0)+1);
  for (const entry of versions.value) {
    const count=totals.get(entry.version);
    if (!count || entry.version===version.value) continue;
    totals.delete(entry.version);
    const label=entry.scope==='all' ? fullLabel.value : entry.scope==='prefix'
      ? t('letter.firstLines',{n:entry.copy.lines.length}) : entry.scope==='opening'
      ? t('letter.openingOnly') : entry.copy.branches[0].label;
    rows.push({scope:entry.scope,label,count});
  }
  return rows;
});
const older=computed(()=>inbox.value.length-replies.value.length-bundles.value.reduce((n,row)=>n+row.count,0));

watch(version,()=>{
  filter.value=null;
  pendingOnly.value=false;
  status.value='';
},{flush:'sync'});
// 切换页签仍保留作者选好的回信，只有稿件内容变化才让原版本失效。
watch([()=>opened.value ? original.value : null,()=>props.active,pause,limit], async ([data,active,stop,end], previous, cleanup) => {
  if (data===previous?.[0] && stop===previous?.[2] && end===previous?.[3] && versions.value.length) return;
  versions.value=[];
  unavailable.value = false;
  if (!data || !active) return;
  let cancelled = false;
  cleanup(() => { cancelled = true; });
  try {
    const entries=await letterEditions(data,stop,end);
    if (!cancelled) versions.value=entries;
  } catch {
    if (!cancelled) unavailable.value = true;
  }
}, { flush:'sync', immediate:true });

const snapshot = computed(() => {
  const color = getComputedStyle(document.body).getPropertyValue('--seed-primary').trim();
  return {
    title:title.value.trim() || t('letter.letter'), question:question.value.trim() || suggestion.value,
    color:/^#[0-9a-f]{6}$/i.test(color) ? color : '#335d98', passage:copy.value!,
  };
});
const archive=shallowRef<ReadingBatch>();
const previewReply=shallowRef<ReviewedReply>();
const currentNote=ref(0);
const notes=computed(()=>{
  const reply=previewReply.value;
  return reply?.margins?.filter((_,i)=>archive.value || !pendingOnly.value || !reply.resolved?.includes(i))??[];
});
function clearPreview(){
  page.value='';
  archive.value=undefined;
  previewReply.value=undefined;
  currentNote.value=0;
}
watch([version,()=>props.active],()=>{
  if(viewer.value?.open)viewer.value.close();
  clearPreview();
});
function showNote(index:number){
  currentNote.value=index;
  page.value=render(previewReply.value,notes.value[index]?.at,archive.value);
}
function render(reply?:ReviewedReply,at?:number,source?:ReadingBatch) {
  const passage=source?.copy??copy.value!;
  const edition=source?.version??version.value;
  const words = Object.fromEntries(letterKeys.map(key => [key,t('letter.'+key)])) as Record<typeof letterKeys[number],string>;
  return printLetter(passage, edition, {
    ...(!reply && !source && included.value.length && { translations:translations.value,
      translationLabel:t('letter.bilingual') }),
    title:source?.title??snapshot.value.title, question:reply?.question ?? snapshot.value.question,
    ...(reply && {revisit:{...readerPosition(passage,reply),...(at!==undefined && {focus:at})}}),
    locale:locale.value, words, color:snapshot.value.color,
  });
}
function preview(reply?:ReviewedReply,source?:ReadingBatch) {
  if(reply && reply.version!==(source?.version??version.value))return;
  archive.value=source;
  previewReply.value=reply;
  showNote(0);
  viewer.value?.showModal();
}
function download() {
  downloadBlob(new Blob([render()], { type:'text/html;charset=utf-8' }), 'SparkArc-'+version.value.slice(0,8)+(included.value.length ? '-'+language.value : '')+'.html');
}
function forget(id:string) {
  if (!window.confirm(t('postDesk.forgetAsk'))) return;
  inbox.value = inbox.value.filter(r => r.id !== id);
  if (!hasMargins.value) pendingOnly.value = false;
  chosen.value = chosen.value.filter(value => value !== id);
  filter.value = null;
}
function restore(items: ReviewedReply[]) {
  pane.value = 'answers';
  const known = new Set(inbox.value.map(note => note.id));
  inbox.value.push(...items.filter(note => note.version === version.value && !known.has(note.id)));
  filter.value = null;
}
function receive(raw: string) {
  if (!version.value || !copy.value) throw new Error('different');
  const reply = parseReply(raw, version.value, copy.value,versions.value);
  if (inbox.value.some(item => item.id === reply.id)) throw new Error('duplicate');
  inbox.value.push(reply);
}
function reason(err: unknown) {
  const code = err instanceof Error ? err.message : '';
  if (/^pause:\d+$/.test(code)) return t('letter.otherPause', { n:code.slice(6) });
  return t(code === 'different' ? 'letter.different' : code === 'duplicate' ? 'letter.duplicate' : 'letter.invalid');
}
function acceptPaste() {
  try {
    receive(pasted.value);
    pasted.value = '';
    pasting.value = false;
    status.value = '';
  } catch (err) { status.value = reason(err); }
}
async function read() {
  const files = Array.from(file.value?.files ?? []);
  file.value!.value = '';
  if (files.length > 100) { status.value = t('letter.limit'); return; }
  const original = version.value;
  const issues = new Set<string>();
  busy.value = true;
  try {
    for (const item of files) {
      try {
        if (item.size > 16384) throw new Error('invalid');
        const raw = await item.text();
        if (original !== version.value) return;
        receive(raw);
      } catch (err) { issues.add(reason(err)); }
    }
    status.value = [...issues].join(' ');
  } finally { busy.value = false; }
}
</script>
<style scoped>
.letter { min-width:0; margin:0 0 16px; font-size:15px; color:var(--spark-text); }
summary,.row,button,.bar { display:flex; align-items:center; gap:8px; }
.agreement summary { display:list-item; cursor:pointer; color:var(--spark-revision-mark); padding:6px 0; }
.agreement details { padding-inline-start:12px; border-inline-start:2px solid var(--spark-revision-rule); }
.agreement p { margin:6px 0; padding:6px; background:linear-gradient(110deg,var(--spark-revision-wash),transparent); }
.enclosure summary { cursor:pointer; color:var(--spark-revision-mark); }
.bundles {display:flex;flex-wrap:wrap;gap:5px}
.bundles small {width:100%}
.bundles button {max-width:100%;overflow-wrap:anywhere}
.scope {display:grid;gap:5px;padding:10px 12px;background:linear-gradient(110deg,var(--spark-revision-wash),transparent)}
.scope select {width:100%;min-width:0}
.enclosure label { font-size:14px; margin-top:8px; }
small { font-size:13px; color:var(--spark-text-muted); }
.switch,.reply-title { display:flex; gap:6px; align-items:center; justify-content:space-between; width:100%; }
.switch button { flex:1; justify-content:center; border:0; font-size:14px; padding:6px 0; background:none; border-radius:0; }
.switch button[aria-pressed=true] { color:var(--spark-primary); box-shadow:inset 0 -2px; background:linear-gradient(to top,var(--spark-revision-wash),transparent); }
.reply-title button { padding:3px; border:none; background:none; }
.sheet,label { display:grid; grid-template-columns:minmax(0,1fr); gap:10px; }
.sheet { padding:12px 4px; line-height:1.65; overflow-wrap:anywhere; }
label { gap:4px; }
input:not([hidden]),select,textarea,button { color:inherit; font:inherit; max-width:100%; min-width:0; border:1px solid var(--spark-revision-rule); padding:7px 10px; border-radius:6px; background:var(--spark-revision-paper); }
textarea { resize:vertical; }
button,summary { cursor:pointer; }
button { text-align:start; margin:0; color:var(--spark-revision-mark); background:linear-gradient(135deg,var(--spark-revision-wash),transparent); }
button:disabled { opacity:.5; cursor:default; }
button:hover { border-color:var(--spark-revision-mark); }
.row { flex-wrap:wrap; }
.pick { display:flex; align-items:center; color:var(--spark-revision-mark); }
article { border-top:1px solid var(--spark-revision-rule); padding-top:12px; }
.bar { background:linear-gradient(105deg,var(--spark-revision-wash) var(--portion),transparent var(--portion)); padding:4px 8px; }
.marks { display:grid; grid-template-columns:minmax(0,1fr); gap:4px; }
.marks button { flex-wrap:wrap; width:100%; background:transparent; padding:6px; border-color:transparent; }
.marks button[aria-pressed=true] { border-color:var(--spark-revision-mark); background:var(--spark-revision-wash); }
.marks span { max-width:100%; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; margin-right:auto; }
.marks b { flex:none; font-size:13px; }
.bar b { flex:none; margin-left:auto; }
article { display:grid; grid-template-columns:minmax(0,1fr); gap:7px; justify-items:start; text-align:start; }
article p { white-space:pre-wrap; }
p { margin:0; }
b { color:var(--spark-revision-mark); }
.quote { display:-webkit-box; -webkit-line-clamp:3; -webkit-box-orient:vertical; overflow:hidden; }
dialog { margin:auto; padding:0; width:min(740px,96vw); height:90dvh; border:0; background:var(--spark-revision-paper); color:inherit; }
dialog[open] { display:flex; flex-direction:column; }
dialog::backdrop { background:#141b2b85; }
.viewer-head,.viewer-head nav { display:flex;align-items:center;gap:4px;flex-wrap:wrap }
.viewer-head { padding:6px 10px }
.viewer-head>button {margin-inline-start:auto}
.viewer-head nav button {min-width:34px;min-height:34px;justify-content:center}
.viewer-head nav button[aria-pressed=true] {background:var(--spark-revision-wash);border-color:var(--spark-revision-mark)}
.viewer-note {max-height:20dvh;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;
  padding:8px 16px;background:linear-gradient(105deg,var(--spark-revision-wash),transparent)}
.viewer-note small {margin-right:8px}
iframe { width:100%; border:none; flex:1; }
@media(prefers-reduced-motion:no-preference) {
  .arrow { transition:transform .25s; }
  .sheet { animation:openLetter .27s ease both; }
  @keyframes openLetter { from { opacity:0; transform:translateY(-4px); } }
}
</style>
