<template>
  <details ref="drawer" class="recording" @toggle="opened=($event.currentTarget as HTMLDetailsElement).open">
    <summary>
      <Languages :size="16" /> {{ t('recording.title') }}
      <b v-if="dirty"> · {{ t('recording.unsaved') }}</b>
      <b v-if="reviews.length && !blocked"> · {{ t('recording.check',{n:reviews.length}) }}</b>
    </summary>
    <details v-if="reviews.length && !blocked" ref="reviewList" class="review-list"
      @toggle="reviewing=($event.currentTarget as HTMLDetailsElement).open">
      <summary>{{ t('recording.versions',{n:reviewLanguages.size}) }}</summary>
      <template v-if="reviewing">
        <small>{{ t(dirty ? 'recording.unsaved' : 'recording.savedOnly') }}</small>
        <label v-if="reviewLanguages.size>1">{{ t('recording.language') }}
          <select v-model="reviewLanguage">
            <option value="">{{ t('recording.allLanguages') }}</option>
            <option v-for="language in reviewLanguages" :key="language" :value="language">{{ language }}</option>
          </select>
        </label>
        <div class="review-scroll">
          <article v-for="row in filtered" :key="row.key">
            <small>{{ title(row.track) }} · {{ row.index+1 }}</small>
            <p>{{ row.speaker }} {{ row.source }}</p>
            <button v-for="{language:lang,take} in row.takes" :key="lang" type="button"
              :disabled="busy || dirty" @click="visitReview(row.track,row.index,lang)">
              <span>{{ lang }} {{ take.actor }}
                <small>{{ t('recording.old') }} · {{ take.speaker }} {{ take.source }}</small>
                <span v-if="take.translation">{{ take.translation }}</span>
              </span>
              <ChevronRight :size="16" aria-hidden="true"/>
            </button>
          </article>
        </div>
      </template>
    </details>
    <details ref="detachedList" v-if="!blocked && orphans.length && !dirty" class="review-list detached"
      @toggle="finding=($event.currentTarget as HTMLDetailsElement).open">
      <summary>{{ t('recording.orphan',{n:orphans.length}) }}</summary>
      <template v-if="finding && orphan">
        <select v-if="orphans.length>1" :aria-label="t('recording.selectOld')" v-model="oldKey">
          <option v-for="(cue,i) in orphans" :key="cue.key" :value="cue.key">
            {{ i+1 }} · {{ title(cue.track ?? 'main') }} · {{ Object.values(cue.takes)[0]?.source }}
          </option>
        </select>
        <small>{{ title(orphan.track ?? 'main') }}</small>
        <p v-for="(take,lang) in orphan.takes" :key="lang">{{ lang }} · {{ take.speaker }} {{ take.source }} → {{ describe(take) }}</p>
        <p>{{ t(targets.length?'recording.findSame':'recording.noSame',{n:targets.length}) }}</p>
        <div class="review-scroll">
          <button v-for="target in targets" :key="target.track+'-'+target.line" type="button" :disabled="busy"
            :aria-pressed="target.track===track.key && target.index===current"
            @click="switchTrack(target.track,target.index)">
            <span>
              <b>{{ title(target.track) }} · {{ target.index+1 }}</b>
              <small v-if="target.occupied">{{ t('recording.taken') }}</small>
              <small v-else-if="target.review.length">{{ t('recording.reviewAfter',{languages:target.review.join(', ')}) }}</small>
              <small>{{ target.before }}</small>
              {{ target.speaker }} {{ target.source }}
              <small>{{ target.after }}</small>
            </span>
          </button>
        </div>
        <template v-if="active && valid && rows.length<=256">
          <p>{{ t('recording.destination') }} · {{ title(track.key) }} · {{ current+1 }}　{{ active.speaker }} {{ active.source }}</p>
          <button type="button" :disabled="busy || !canBind" @click="submit([],orphan.key)">{{ t('recording.bind',{n:current+1}) }}</button>
          <small v-if="!canBind">{{ t('recording.occupied') }}</small>
        </template>
      </template>
    </details>
    <label v-if="!blocked && tracks.length>1">{{ t('recording.part') }}
      <select :value="track.key" :disabled="busy || dirty" @change="switchTrack(($event.target as HTMLSelectElement).value)">
        <option v-for="part in tracks" :key="part.key" :value="part.key">{{ title(part.key) }}</option>
      </select>
    </label>
    <p v-if="blocked">{{ t('frameLock.first') }}</p>
    <p v-else-if="!rows.length || rows.length>256">{{ t('recording.limit') }}</p>
    <template v-else>
      <small>{{ t('recording.scope') }}</small>
      <label>{{ t('recording.language') }}
        <input v-model.trim="tag" list="recording-languages" maxlength="35" :disabled="busy || dirty" />
        <datalist id="recording-languages"><option v-for="lang in languages" :key="lang" :value="lang"></option></datalist>
      </label>
      <p v-if="!valid" role="alert">{{ t('recording.badLanguage') }}</p>
      <template v-else-if="!complete">
        <template v-if="active?.stale">
          <p>{{ current+1 }} / {{ rows.length }} · {{ active.source }}</p>
          <p class="warning">{{ t('recording.old') }} {{ active.take?.speaker }} · {{ active.take?.source }}</p>
        </template>
        <button :disabled="busy" @click="submit([])">{{ t('recording.prepare') }}</button>
      </template>
      <template v-else-if="active?.key">
        <div class="rail">
          <button :disabled="!current" @click="seek(current-1)" :aria-label="t('excerpt.previousLine')"><ChevronLeft :size="16"/></button>
          <button @click="seek(current)">{{ current+1 }} / {{ rows.length }} · {{ active.speaker }} {{ active.source }}</button>
          <button :disabled="current>=rows.length-1" @click="seek(current+1)" :aria-label="t('excerpt.next')"><ChevronRight :size="16"/></button>
        </div>
        <button class="warning" v-if="warnings.length" @click="nextWarning">{{ t('recording.next',{n:warnings.length}) }}</button>
        <p v-if="active.stale" class="warning">{{ t('recording.old') }} {{ active.take?.speaker }} · {{ active.take?.source }}</p>
        <fieldset :disabled="busy || !!incoming">
          <PaceStudy v-if="opened && !invalidTime" :plan="timingPlan" @preview="previewPace" @apply="fillTimes"
            @seek="seek" @stop="stopPace"/>
          <label>{{ t('recording.translation') }}
            <textarea :value="fields.translation" @input="update({translation:($event.target as HTMLInputElement).value})" rows="2" maxlength="2048" :placeholder="t('recording.preview')" />
          </label>
          <div class="pair">
            <label>{{ t('recording.actor') }}<input maxlength="80" :value="fields.actor" @input="update({actor:($event.target as HTMLInputElement).value})"/></label>
            <label>{{ t('recording.duration') }}<input type="number" min="0.3" max="120" step="0.001" v-model="seconds" :placeholder="String(suggested)"/></label>
          </div>
          <small v-if="invalidTime" class="warning">{{ t('recording.timeRange') }}</small>
          <small v-else-if="tooFast" class="warning">{{ t('recording.long',{n:suggested}) }}</small>
          <label>{{ t('recording.pronunciation') }}<input maxlength="320" :value="fields.pronunciation" @input="update({pronunciation:($event.target as HTMLInputElement).value})" /></label>
          <VoiceLookup v-if="project && visible && opened" :key="JSON.stringify([project,item.version,track.key,language])"
            :project="project" :language="language" :current="current" :rows="rows" :changes="changes"
            @apply="applyVoices" />
          <LocalRecording :draft="!dirty ? draft : undefined" :item="item" :language="language" @route="previewRoute" :key="JSON.stringify([project,item.id,language])" :changes="changes" @fill="fillTimes" :rows="rows" :current="current" :track="track.key"
            @rehearse="previewPace(current, [], $event)" @stop="stopPace"
            :visible="visible && opened" :timing="fields.duration_ms" @timing="update({duration_ms:$event})" />
          <label v-if="active.stale" class="review-line">
            <input type="checkbox" v-model="reviewed" :value="active.key" />
            {{ t('recording.confirm') }}
          </label>
          <div class="actions">
            <button v-if="pending.length" class="warning" @click="seek(pending[0])">
              {{ t('recording.pending',{n:pending.length}) }}
            </button>
            <button :disabled="invalidTime || !dirty || !!pending.length" @click="save">{{ t('recording.save') }}</button>
            <button v-if="dirty" @click="reset">{{ t('excerpt.cancel') }}</button>
          </div>
        </fieldset>
        <div v-if="!dirty" class="actions">
          <button :disabled="busy" @click="download"><Download :size="15"/>{{ t('recording.export') }}</button>
          <button :disabled="busy" @click="file?.click()"><Upload :size="15"/>{{ t('recording.import') }}</button>
          <input hidden type="file" ref="file" accept=".json,application/json" @change="read"/>
        </div>
        <section v-if="incoming">
          <p>{{ t('recording.returned',{count:incoming.candidates.length,skipped:incoming.skipped}) }}</p>
          <article v-for="candidate in incoming.candidates" :key="candidate.incoming.key">
            <label><input type="checkbox" :value="candidate.incoming.key" v-model="selected" :disabled="busy"/>
              {{ candidate.index+1 }} · {{ candidate.source }}
            </label>
            <small v-if="candidate.original">{{ t('recording.before') }} · {{ describe(candidate.original) }}</small>
            <p>{{ t('recording.after') }} · {{ describe(candidate.incoming) }}</p>
          </article>
          <div class="actions">
            <button v-if="incoming.candidates.length" :disabled="busy || !selected.length" @click="accept">{{ t('recording.use',{n:selected.length}) }}</button>
            <button :disabled="busy" @click="reset">{{ t('excerpt.cancel') }}</button>
          </div>
        </section>
      </template>
      <details v-if="valid && !dirty" class="caption-plan" @toggle="planning=($event.currentTarget as HTMLDetailsElement).open">
        <summary>{{ t('captionDesk.title') }} · WebVTT</summary>
        <template v-if="planning && opened">
          <label v-if="choices.length">{{ t('captionDesk.scope') }}
            <select v-model="route">
              <option value="">{{ t('captionDesk.part') }} · {{ title(track.key) }}</option>
              <option v-for="part in choices" :key="part.key" :value="part.label">
                {{ t('recording.shared') }} → {{ part.label }}
              </option>
            </select>
          </label>
          <label>{{ t('captionDesk.text') }}
            <select v-model="mode">
              <option v-for="key in modes" :key="key" :value="key">{{ t('captionDesk.'+key) }}</option>
            </select>
          </label>
          <small>{{ t('captionDesk.timing',{language}) }}</small>
          <small v-if="!plan" role="alert">{{ t('captionDesk.empty') }}</small>
          <template v-else-if="plan.issues.length">
            <p>{{ t('captionDesk.gaps',{n:plan.issues.length,total:plan.count}) }}</p>
            <button type="button" :disabled="busy" @click="locateGap">
              {{ t('captionDesk.'+plan.issues[0].reason) }} · {{ title(plan.issues[0].part) }}
              · {{ plan.issues[0].index+1 }} · {{ plan.issues[0].source.slice(0,40) }} ↗
            </button>
          </template>
          <button v-else type="button" :disabled="busy || !plan.file" @click="exportCaptions">
            <Download :size="15"/>{{ t('captionDesk.download',{n:plan.count,s:plan.seconds}) }}
          </button>
        </template>
      </details>
      <p v-if="error" role="alert">{{ t('recording.invalid') }}</p>
    </template>
  </details>
</template>
<script setup lang="ts">
import { computed,ref,shallowRef,watch } from 'vue';
import { ChevronLeft,ChevronRight,Download,Languages,Upload } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import PaceStudy from './PaceStudy.vue';
import {pacePlan,type PacePoint} from '@/services/rehearsalPace';
import type {ExcerptShot} from '@/services/excerptScene';
import VoiceLookup from './VoiceLookup.vue';
import type { VoiceSource } from '@/services/gameVoice';
import type { VoiceRoute } from '@/services/clipTimes';
import LocalRecording from './LocalRecording.vue';
import { downloadBlob } from '@/utils/downloadBlob';
import type { SavedExcerpt } from '@/services/excerptDrafts';
import { recordingTrackTitle,recordingRows,recordingSheet,validClipTime,captionPlan,type CaptionMode,returnedSheet,takeFields,languageTag,readingDuration,maxSheetBytes,
  recordingTracks,recordingReviews,recordingTargets,stageCaptions,type VoiceReference,type RecordingRequest,type CueEdit,type TakeFields } from '@/services/recordingSheet';

const props=defineProps<{draft?:VoiceSource;shots?:ExcerptShot[];project:string;item:SavedExcerpt;current:number;busy:boolean;blocked:boolean;visible:boolean}>();
const emit=defineEmits<{route:[plan:VoiceRoute];rehearse:[start:number,end:number,branch:number|null,takes?:(File|undefined)[]];stopPace:[];seek:[index:number,branch:number|null];save:[request:RecordingRequest]}>();
const { t,locale }=useI18n();
const opened=ref(false);
const tag=ref(locale.value.startsWith('en')?'zh-CN':'en-US');
const language=computed(()=>tag.value.toLowerCase());
const valid=computed(()=>languageTag.test(language.value));
const languages=computed(()=>[...new Set(['en-us','zh-cn','ja-jp','ko-kr',...(props.item.cues??[]).flatMap(c=>Object.keys(c.takes))])]);
const tracks=computed(()=>recordingTracks(props.item));
const selectedPart=ref('main');
const track=computed(()=>tracks.value.find(t=>t.key===selectedPart.value) ?? tracks.value[0]);
const localLine=ref(0);
const rows=computed(()=>recordingRows(props.item,language.value,track.value.key));
const current=computed(()=>Math.max(0,Math.min(rows.value.length-1,track.value.branch===null ? props.current : localLine.value)));
const suffix=computed(()=>track.value.branch===null?'':'-'+(track.value.branch+1)+'-'+track.value.phase);

function title(key:string) {
  return recordingTrackTitle(key,t);
}
function seek(line:number) {
  localLine.value=line;
  emit('seek',line+track.value.start,track.value.branch);
}
function switchTrack(key:string,index=0) {
  if (dirty.value || props.busy) return;
  selectedPart.value=key;
  error.value=false;
  seek(index);
}
function focus(line:number,branch:number|null) {
  if (followingRoute.value || !opened.value || props.blocked || dirty.value || props.busy) return;
  const part=[...tracks.value].reverse().find(t=>t.branch===branch && t.start<=line);
  if (!part) return;
  selectedPart.value=part.key;
  localLine.value=line-part.start;
}
const complete=computed(()=>rows.value.every(row=>row.key));
const active=computed(()=>rows.value[current.value]);
const orphans=computed(()=>props.item.cues?.filter(c=>c.line===null) ?? []);
const finding=ref(false);
const oldKey=ref('');
const orphan=computed(()=>orphans.value.find(c=>c.key===oldKey.value) ?? orphans.value[0]);
watch(orphan,chosen=>{oldKey.value=chosen?.key??'';},{immediate:true});
const targets=computed(()=>orphan.value ? recordingTargets(props.item,orphan.value) : []);
const canBind=computed(()=>!Object.keys(props.item.cues?.find(c=>c.key===active.value?.key)?.takes ?? {}).length);
const reviewed=ref(new Set<string>());
const reviewList=ref<HTMLDetailsElement>();
const reviewing=ref(false);
const reviewLanguage=ref('');
const reviews=computed(()=>recordingReviews(props.item));
const reviewLanguages=computed(()=>new Set(reviews.value.flatMap(row=>row.takes.map(t=>t.language))));
watch(reviewLanguages, available=>{
  if (!available.has(reviewLanguage.value)) reviewLanguage.value='';
});
const filtered=computed(()=>!reviewLanguage.value ? reviews.value : reviews.value.flatMap(row=>{
  const takes=row.takes.filter(t=>t.language===reviewLanguage.value);
  return takes.length ? [{...row,takes}] : [];
}));
function visitReview(key:string,index:number,lang:string) {
  if (props.busy || props.blocked || dirty.value) return;
  tag.value=lang;
  switchTrack(key,index);
  if (reviewList.value) {
    reviewList.value.open=false;
    reviewList.value.querySelector('summary')?.focus();
  }
}
const warnings=computed(()=>rows.value.flatMap((row,i)=>
  row.stale && row.key && !reviewed.value.has(row.key) ? [i] : []));
function nextWarning() {
  seek(warnings.value.find(n=>n>current.value) ?? warnings.value[0]);
}

const changes=ref<Record<string,TakeFields>>({});
const file=ref<HTMLInputElement>();
const incoming=shallowRef<ReturnType<typeof returnedSheet>>();
const selected=ref<string[]>([]);
const error=ref(false);
// 批量填入演员、时长等资料并不代表作者核对过新的台词。
const pending=computed(()=>warnings.value.filter(i=>changes.value[rows.value[i].key!]));
const dirty=computed(()=>!!incoming.value || reviewed.value.size>0 || Object.keys(changes.value).length>0);
const fields=computed(()=>{
  const row=active.value;
  return row?.key ? (changes.value[row.key] ?? takeFields(row.take)) : takeFields();
});
function fillTimes(updates:{index:number;ms:number}[]){
  if(props.busy||props.blocked||incoming.value)return;
  for(const {index,ms} of updates)update({duration_ms:ms},index);
}
function applyVoices(reference:VoiceReference,indices:number[]) {
  if (props.busy || props.blocked || incoming.value) return;
  for (const index of indices) update({[reference.field]:reference.value},index);
}
function update(patch:Partial<TakeFields>,index=current.value) {
  const row=rows.value[index];
  if (!row?.key) return;
  const value={...(changes.value[row.key] ?? takeFields(row.take)),...patch};
  if (JSON.stringify(value)===JSON.stringify(takeFields(row.take))) delete changes.value[row.key];
  else changes.value[row.key]=value;
}
const seconds=computed({
  get:()=>fields.value.duration_ms===null?'':fields.value.duration_ms/1000,
  set:(n:string|number)=>update({duration_ms:n===''?null:Math.round(Number(n)*1000)}),
});
const suggested=computed(()=>Math.ceil(readingDuration(fields.value.translation || active.value?.source || '')/100)/10);
const invalidTime=computed(()=>Object.values(changes.value).some(row=>row.duration_ms!==null &&
  !validClipTime(row.duration_ms)));
const tooFast=computed(()=>seconds.value!=='' && Number(seconds.value)<suggested.value);
const timingPlan=computed(()=>pacePlan(rows.value,changes.value,props.shots??props.item.shots??[],track.value.phase));
const preview=shallowRef<Record<string,TakeFields>>();
const followingRoute=ref(false);
function previewRoute(plan:VoiceRoute) {
  if (!opened.value || props.busy || props.blocked || incoming.value || invalidTime.value) return;
  followingRoute.value=true;
  preview.value={...changes.value};
  emit('route',plan);
}
function stopPace() {
  followingRoute.value=false;
  if (!preview.value) return;
  preview.value=undefined;
  emit('stopPace');
}
function previewPace(at:number,points:PacePoint[],takes?:(File|undefined)[]) {
  if (!opened.value || props.busy || props.blocked || incoming.value || invalidTime.value) return;
  followingRoute.value=false;
  const overlay={...changes.value};
  for (const {index,ms} of points) {
    const row=rows.value[index];
    if (row?.key) overlay[row.key]={...takeFields(overlay[row.key]??row.take),duration_ms:ms};
  }
  preview.value=overlay;
  localLine.value=at;
  const part=track.value;
  const span=[part.start+at,part.start+rows.value.length-1,part.branch] as const;
  if (takes) emit('rehearse',...span,takes);
  else emit('rehearse',...span);
}
watch([opened,()=>props.visible,()=>props.blocked,track,language,incoming,invalidTime],stopPace);
watch(changes,stopPace,{deep:true});
const captions=computed(()=>!opened.value || !valid.value || props.blocked || invalidTime.value ? undefined :
  stageCaptions(props.item,language.value,preview.value??changes.value));
const drawer=ref<HTMLDetailsElement>();
function inspectLanguage(language:string) {
  if (!drawer.value || dirty.value || props.busy || props.blocked) return;
  selectedPart.value='main';
  tag.value=language;
  drawer.value.open=true;
  drawer.value.querySelector('summary')?.focus();
}
const detachedList = ref<HTMLDetailsElement>();
function inspectRetake(row: import('@/services/recordingSheet').Retake) {
  if (!drawer.value || dirty.value || props.busy || props.blocked) return;
  drawer.value.open = true;
  if (row.index === null && detachedList.value) {
    oldKey.value = row.key;
    detachedList.value.open = true;
    detachedList.value.querySelector('summary')?.focus();
    return;
  }
  if (row.index !== null) visitReview(row.track, row.index, row.language);
  drawer.value.querySelector('summary')?.focus();
}
defineExpose({dirty,captions,focus,inspectLanguage,inspectRetake,stopPace});
function describe(fields:TakeFields) {
  return [fields.translation || '—',fields.actor,fields.pronunciation,fields.duration_ms ? fields.duration_ms/1000+' s':''].filter(Boolean).join(' · ');
}
function reset() {
  reviewed.value.clear();
  changes.value={};
  error.value=false;
  incoming.value=undefined;
  selected.value=[];
}
watch([()=>props.item.id,()=>props.item.version,language],()=>{
  if (track.value.key!==selectedPart.value) selectedPart.value='main';
  reset();
});
function submit(edits:CueEdit[],rebind?:string) {
  if (props.blocked || props.busy || !valid.value) return;
  emit('save',{action:'recording',language:language.value,edits,...(track.value.branch!==null && {track:track.value.key}),...(rebind?{rebind,target:active.value.line}:{})});
}
function save() {
  if (pending.value.length || invalidTime.value || incoming.value) return;
  const edits=rows.value.flatMap(({key,take})=>{
    if (!key || (!changes.value[key] && !reviewed.value.has(key))) return [];
    return [{key,...(changes.value[key] ?? takeFields(take))}];
  });
  if (edits.length) submit(edits);
}
function accept() {
  if (incoming.value) submit(incoming.value.candidates.filter(c=>selected.value.includes(c.incoming.key)).map(c=>c.incoming));
}
const planning=ref(false);
const modes=['translated','original','both'] as const;
const mode=ref<CaptionMode>('translated');
const route=ref('');
const choices=computed(()=>tracks.value.filter(part=>part.phase==='choice'));
const plan=computed(()=>captionPlan(props.item,language.value,
  route.value?{route:route.value}:{part:track.value.key},mode.value));
watch(()=>props.item.id,()=>{route.value='';mode.value='translated';});
function locateGap(){
  const gap=plan.value?.issues[0];
  if(!gap || props.busy || dirty.value)return;
  switchTrack(gap.part,gap.index);
  drawer.value?.scrollIntoView?.({block:'start'});
}
function exportCaptions() {
  if (!plan.value?.file || dirty.value || props.busy || props.blocked) return;
  const choice=choices.value.find(part=>part.label===route.value);
  const section=choice?'-route-'+(choice.branch!+1):suffix.value;
  const style=mode.value==='translated'?'':'-'+mode.value;
  downloadBlob(new Blob([plan.value.file],{type:'text/vtt;charset=utf-8'}),'SparkArc-'+language.value+section+style+'.vtt');
}
function download() {
  downloadBlob(new Blob([recordingSheet(props.item,language.value,track.value.key)],{type:'application/json'}),'SparkArc-'+language.value+suffix.value+'.recording.json');
}
async function read() {
  const picked=file.value?.files?.[0];
  if (!file.value || !picked) return;
  file.value.value='';
  const item=props.item, lang=language.value, part=track.value.key;
  try {
    if (picked.size>maxSheetBytes) throw new Error('size');
    const data=returnedSheet(await picked.text(),item,lang,part);
    if (props.item!==item || language.value!==lang || track.value.key!==part || dirty.value) return;
    error.value=false;
    incoming.value=data;
    selected.value=data.candidates.filter(c=>!c.original).map(c=>c.incoming.key);
  } catch { error.value=true; }
}
</script>
<style scoped>
.detached .review-scroll button { text-align:start; overflow-wrap:anywhere; }
.detached .review-scroll small { display:block; }
.detached [aria-pressed=true] { background:var(--action-paper); box-shadow:inset 2px 0 var(--spark-revision-mark); }
.review-list { margin-block:.6rem; padding:.5rem .7rem; background:linear-gradient(118deg,var(--spark-revision-wash),transparent); }
.review-scroll { max-height:42dvh; overflow:auto; overscroll-behavior:contain; }
.review-scroll button { width:100%; justify-content:space-between; margin-block:.2rem; overflow-wrap:anywhere; }
.review-scroll button span { min-width:0; }
.review-scroll button svg { flex:none; }
.caption-plan {margin-block:12px;border-top:1px dashed var(--spark-revision-rule);padding-top:8px}
.caption-plan summary {cursor:pointer;color:var(--spark-revision-mark)}
.caption-plan button {max-width:100%;overflow-wrap:anywhere}
.recording { border-top:1px dashed var(--spark-revision-rule); padding:10px 0; color:var(--spark-text); overflow-wrap:anywhere; }
summary,button { cursor:pointer; color:var(--spark-revision-mark); }
summary svg { vertical-align:middle; }
fieldset { border:0; margin:0; padding:0; min-width:0; display:grid; gap:8px; }
label,small { display:block; font-size:14px; margin:5px 0; }
small { color:var(--spark-text-muted); }
select,input:not([type=checkbox]):not([hidden]),textarea { display:block; width:100%; min-width:0; box-sizing:border-box; padding:7px 10px; border:1px solid var(--spark-revision-rule); background:var(--spark-revision-paper); font:inherit; color:inherit; border-radius:6px; }
button { display:inline-flex; align-items:center; gap:6px; font:inherit; padding:6px 8px; background:linear-gradient(110deg,var(--spark-revision-wash),transparent); border:1px solid var(--spark-revision-rule); border-radius:7px; text-align:start; }
button:disabled { opacity:.5; cursor:default; }
.rail,.pair { display:grid; gap:8px; margin:8px 0; }
.rail { grid-template-columns:auto minmax(0,1fr) auto; }
.pair { grid-template-columns:repeat(auto-fit,minmax(min(130px,100%),1fr)); }
.actions { display:flex; flex-wrap:wrap; gap:8px; margin:8px 0; }
.warning,[role=alert] { color:var(--spark-revision-cut); }
.review-line { display:flex; align-items:center; gap:8px; padding:8px 0; cursor:pointer; }
.review-line input { width:1em; margin:0; accent-color:var(--spark-revision-mark); }
article { border-block-start:1px solid var(--spark-revision-rule); padding:8px 0; }
p { margin:4px 0; white-space:pre-wrap; }
</style>
