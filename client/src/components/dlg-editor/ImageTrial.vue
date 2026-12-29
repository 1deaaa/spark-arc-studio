<template>
  <details class="trial" @toggle="opened=($event.target as HTMLDetailsElement).open">
    <summary><ScanEye :size="16"/> {{ t(local ? 'imageTrial.local' : 'imageTrial.title') }}</summary>
    <template v-if="opened">
      <small v-if="!rehearsal.current || !candidate">{{ t('imageTrial.incomplete') }}</small>
      <template v-else>
        <div class="controls">
          <button type="button" :aria-pressed="!after" @click="after=false">{{ t('frameBoard.before') }}</button>
          <button type="button" :aria-pressed="after" @click="after=true">{{ t('frameBoard.after') }}</button>
          <button v-if="changes.length" class="skip" type="button" @click="nextChange">
            {{ t('imageTrial.jump',{n:changes.length}) }} <ArrowRight :size="14"/>
          </button>
        </div>
        <div class="controls formats" role="group" :aria-label="t('imageTrial.format')">
          <button v-for="choice in formats" :key="choice" type="button" :aria-pressed="format===choice"
            @click="format=choice">
            <component :is="icons[choice]" :size="15" aria-hidden="true" />
            {{ t('imageTrial.'+choice) }}
          </button>
        </div>
        <div class="options" v-if="format!=='read' || rehearsal.captions">
          <label v-if="format!=='read'">{{ t('playerReading.size') }}
            <select v-model.number="scale">
              <option v-for="size in sizes" :key="size" :value="size">{{ size }}%</option>
            </select>
          </label>
          <label v-if="rehearsal.captions">
            <input type="checkbox" v-model="subtitles" />{{ t('recording.translation') }}
          </label>
        </div>
        <ExcerptStage :scenes="after ? candidate : rehearsal.current" :payload="stagePayload"
          :captions="subtitles ? rehearsal.captions : undefined" :still="{route,index,format,scale}"/>
        <nav v-if="forks.length" class="controls" :aria-label="t('excerpt.choice')">
          <button type="button" :aria-pressed="route<0" @click="route=-1">{{ t('excerpt.opening') }}</button>
          <button v-for="(fork,i) in forks" :key="i" type="button" :aria-pressed="route===i"
            @click="route=i;step=0">{{ fork.optn }}</button>
        </nav>
        <div v-if="length>1" class="controls transport">
          <button type="button" :aria-label="t('excerpt.previousLine')" :disabled="index===0" @click="index--"><ChevronLeft :size="16"/></button>
          <div class="strip">
            <div aria-hidden="true" class="marks" v-if="route<0">
              <i v-for="(span,i) in spans" :key="i" :class="span.kind" :style="{flexGrow:span.size}"/>
            </div>
            <input v-model.number="index" type="range" min="0" :max="length-1" :aria-label="t('imageTrial.scrub')"/>
          </div>
          <span>{{ index+1 }} / {{ length }}</span>
          <button type="button" :aria-label="t('excerpt.next')" :disabled="index>=length-1" @click="index++"><ChevronRight :size="16"/></button>
        </div>
        <small role="status" v-if="impact">
          {{ t(impact.changed ? (route>=0 || impact.inherited ? 'imageTrial.inherit':'imageTrial.replace') : 'imageTrial.same') }}
          <template v-if="impact.covered"> · {{ t('imageTrial.overlay') }}</template>
          <template v-if="impact.locked"> · {{ t(impact.changed?'imageTrial.stop':'frameLock.fixed') }}</template>
        </small>
      </template>
    </template>
  </details>
</template>

<script lang="ts">
import type {ArcScene} from '@/services/arcParser';
import type {FrameFocus,PresentationPayload} from '@/services/presentationService';
import type {Captions} from '@/services/recordingSheet';
import type {ExcerptShot} from '@/services/excerptScene';

export interface ImageRehearsal {
  current?:ArcScene[];
  captions?:Captions;
  preview:(track:ExcerptShot[])=>ArcScene[]|undefined;
  payload?:PresentationPayload;
}
</script>

<script setup lang="ts">
import {computed,ref,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {BookOpen,Monitor,Smartphone,ArrowRight,ChevronLeft,ChevronRight,ScanEye} from '@lucide/vue';
import {excerptForks,imageTrial,type excerptFrames,type excerptRows,type ShotKey} from '@/services/excerptScene';
import {sizes} from '@/composables/useReadingOptions';
import ExcerptStage from './ExcerptStage.vue';

const props=defineProps<{
  rehearsal:ImageRehearsal; rows:ReturnType<typeof excerptRows>; original:ReturnType<typeof excerptFrames>;
  local?: {id:string; url:string; focus?:FrameFocus};
  proposed:ExcerptShot[]; locks:number[]; track:ShotKey; current:number;
}>();
const {t}=useI18n();
const formats = ['read','wide','portrait'] as const;
const scale = ref(100);
const subtitles = ref(true);
const icons = {read:BookOpen,wide:Monitor,portrait:Smartphone};
const format = ref<typeof formats[number]>('read');
const opened=ref(false);
const after=ref(true);
// 切换候选和焦点只替换试演图层，保持当前路线和台词。
const stagePayload = computed<PresentationPayload | undefined>(() => {
  const payload = props.rehearsal.payload;
  if (!after.value || !props.local) return payload;
  const { id, url, focus } = props.local;
  return { ...payload, manifest:{ ...payload?.manifest, assets:{
    ...payload?.manifest?.assets, [id]:{ id, type:'background', url, focus },
  } } };
});
const route=ref(-1);
const line=ref(0);
const step=ref(0);
// 收起时不编译第二份剧本，试演只读当前挂点，不触发主舞台定位或保存。
const candidate=computed(()=>opened.value ? props.rehearsal.preview(props.proposed) : undefined);
const forks=computed(()=>excerptForks(candidate.value ?? []));
const frames=computed(()=>opened.value ? imageTrial(props.rows,props.original,props.proposed,props.track,props.locks) : []);
const changes=computed(()=>frames.value.flatMap((frame,i)=>frame.changed ? [i] : []));
const length=computed(()=>forks.value[route.value]?.dia.length ?? frames.value.length);
const index=computed({
  get:()=>route.value<0 ? line.value : step.value,
  set:(i:number)=>{if (route.value<0) line.value=i; else step.value=i;},
});
const impact=computed(()=>{
  if (route.value<0) return frames.value[line.value];
  // 分支沿用开场末句的底图，不继承该句的角色立绘和编辑锁。
  const last=frames.value.at(-1);
  return last && {...last,locked:false,changed:props.track!=='sprite' && last.changed};
});
const spans=computed(()=>{
  const result:{kind:string;size:number}[]=[];
  for (const frame of frames.value) {
    const kind=frame.locked?'locked':frame.changed?'changed':'';
    const last=result.at(-1);
    if (last?.kind===kind) last.size++;
    else result.push({kind,size:1});
  }
  return result;
});
function nextChange() {
  route.value=-1;
  line.value=changes.value.find(i=>i>line.value) ?? changes.value[0] ?? props.current;
}
watch([candidate,()=>props.current],()=>{
  route.value=-1;
  after.value=true;
  line.value=changes.value.includes(props.current) ? props.current : changes.value[0] ?? props.current;
});
</script>

<style scoped>
.trial {margin-block:12px;border-block:1px dashed var(--spark-revision-rule);padding:8px 0;min-width:0}
summary {cursor:pointer;color:var(--spark-revision-mark);padding-block:5px}
summary svg {display:inline;vertical-align:middle}
.controls {display:flex;align-items:center;gap:5px;flex-wrap:wrap;margin-block:6px}
button {background:transparent;color:inherit;border:0;font:inherit;display:inline-flex;gap:4px;align-items:center;
  padding:6px 9px;border-radius:6px;min-height:34px;cursor:pointer;overflow-wrap:anywhere}
button[aria-pressed=true],button:enabled:hover {background:linear-gradient(105deg,var(--spark-revision-wash),transparent);color:var(--spark-revision-mark)}
button:disabled {opacity:.45;cursor:default}
.formats { justify-content:center; font-size:14px; }
.formats button { flex:1 1 auto; justify-content:center; padding-inline:4px; }
.skip {margin-inline-start:auto;font-size:14px}
.transport {justify-content:center;font-size:14px}
.strip {position:relative;flex:1;min-width:60px;display:grid;align-items:center}
.marks {position:absolute;inset:0 7px;display:flex;align-items:center;pointer-events:none}
.marks i {height:5px;background:var(--spark-revision-rule)}
.marks .changed {background:var(--spark-revision-mark)}
.marks .locked {background:repeating-linear-gradient(120deg,var(--spark-text-muted) 0 2px,transparent 2px 4px)}
.options {display:flex;align-items:center;justify-content:center;flex-wrap:wrap;gap:.5em 1em;margin-block:.6em;font-size:14px}
.options label {display:flex;align-items:center;gap:.45em;cursor:pointer}
.options select {background:var(--spark-revision-paper);color:inherit;border:1px solid var(--spark-revision-rule);
  font:inherit;border-radius:6px;padding:4px 8px;min-height:32px}
.options input {accent-color:var(--spark-revision-mark);width:17px;height:17px}
.strip input {position:relative;width:100%;margin:0;cursor:pointer;accent-color:var(--spark-revision-mark)}
.marks+input {appearance:none;background:transparent;height:32px}
.marks+input::-webkit-slider-thumb {appearance:none;height:18px;width:12px;border-radius:4px;background:var(--spark-revision-paper);border:2px solid var(--spark-revision-mark)}
small {display:block;font-size:14px;color:var(--spark-text-muted);line-height:1.6}
.trial :deep(.stage) {min-height:0;padding-block:6px}
.trial :deep(.art) {height:clamp(112px,18dvh,190px);margin-block:4px}
.trial :deep(.dialogue) {padding-block:6px}
</style>
