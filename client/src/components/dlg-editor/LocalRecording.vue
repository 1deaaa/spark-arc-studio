<template>
  <details ref="desk" @toggle="expanded=($event.target as HTMLDetailsElement).open">
    <summary>{{ t('listen.title') }} <small>{{ count }} / {{ rows.length }}</small></summary>
    <small>{{ t('listen.scope') }}</small>
    <div class="tools">
      <button type="button" @click="one?.click()"><Headphones :size="15"/>{{ t('listen.one') }}</button>
      <input ref="one" type="file" hidden :accept="extensions" @change="pick($event,true)" />
      <button type="button" @click="many?.click()">{{ t('listen.many') }}</button>
      <input ref="many" type="file" hidden multiple :accept="extensions" @change="pick($event,false)" />
    </div>
    <small v-if="result" role="status">{{ t('listen.result',result) }}</small>
    <div v-if="available" class="timing">
      <button type="button" :disabled="scanning" @click="rehearse">
        <Headphones :size="15"/>{{ t('listen.stage',{ n: available, total: takes.length }) }}
      </button>
      <small>{{ t('listen.stageHint') }}</small>
    </div>
    <details v-if="routes.length" class="route">
      <summary>{{ t('listen.route') }}</summary>
      <small>{{ t('listen.routeHint') }}</small>
      <div v-for="item in routes" :key="item.route.label">
        <button type="button" :disabled="scanning || !item.voiced" @click="playRoute(item.route)">
          <Headphones :size="15"/>
          {{ item.route.label }} · {{ item.voiced }}/{{ item.total }}
        </button>
        <details v-if="item.gaps.length">
          <summary>{{ t('listen.gaps',{ n:item.gaps.length }) }}</summary>
          <ol class="takes">
            <li v-for="gap in item.gaps" :key="gap.phase+gap.index">
              {{ t(gap.stale ? 'listen.reviewTake' : 'listen.silent') }} ·
              {{ t(gap.phase==='main'?'recording.shared':gap.phase==='choice'?'recording.immediate':'recording.later') }}
              {{ gap.index+1 }} · {{ gap.source }}
            </li>
          </ol>
        </details>
      </div>
    </details>
    <VoiceHandoff v-if="draft && expanded && visible" :draft="draft" :item="item" :language="language" :clips="clips" />
    <div v-if="canBatch" class="timing">
      <button v-if="!measurements && !scanning" type="button" @click="scan">{{ t('listen.measureAll',{n:untimed.length}) }}</button>
      <button v-if="scanning" type="button" @click="cancel">{{ t('common.cancel') }} · {{ progress }}/{{ untimed.length }}</button>
      <template v-if="measurements">
        <small role="status">{{ t('listen.review',{n:untimed.length-measurements.size}) }}</small>
        <div class="takes">
          <label v-for="{key,index,clip:take} in untimed" :key="key">
            <input type="checkbox" v-model="picked" :disabled="!measurements.has(key)" :value="key"/>
            <span>{{ index+1 }} · {{ take.file.name }}</span>
            <span>{{ measurements.has(key)?measurements.get(key)!/1000+' s':'—' }}</span>
          </label>
        </div>
        <div class="tools">
          <button type="button" @click="cancel">{{ t('common.cancel') }}</button>
          <button type="button" :disabled="!picked.length" @click="apply">{{ t('listen.fill',{n:picked.length}) }}</button>
        </div>
      </template>
    </div>
    <template v-if="clip">
      <div class="tools">
        <span>{{ clip.file.name }}</span>
        <button type="button" @click="remove">{{ t('listen.forget') }}</button>
      </div>
      <small v-if="stale" role="alert">{{ t('listen.changed') }}</small>
      <audio ref="audio" v-if="src" :key="src" controls preload="metadata" @play="emit('stop')" :src="src" @loadedmetadata="measure"
        @error="failed=true" :aria-label="clip.file.name" />
      <small v-if="failed" role="alert">{{ t('listen.failed') }}</small>
      <button type="button" v-else-if="duration && !stale" :disabled="duration===timing"
        @click="emit('timing',duration)">{{ t('listen.adopt',{n:duration/1000}) }}</button>
    </template>
  </details>
</template>

<script setup lang="ts">
import {computed,ref,shallowRef,watch,onMounted,onBeforeUnmount} from 'vue';
import {Headphones} from '@lucide/vue';
import {useI18n} from 'vue-i18n';
import VoiceHandoff from './VoiceHandoff.vue';
import type { VoiceSource } from '@/services/gameVoice';
import type { SavedExcerpt } from '@/services/excerptDrafts';
import {voiceRoutes,type VoiceRoute,rehearsalClips,matchesClip,readClipTime,untimedClips} from '@/services/clipTimes';
import {localClips,validClipTime,type TakeFields,type LocalClip,type recordingRows} from '@/services/recordingSheet';

const props=defineProps<{item:SavedExcerpt;draft?:VoiceSource;language:string;rows:ReturnType<typeof recordingRows>;current:number;track:string;changes:Record<string,TakeFields>;timing:number|null;visible:boolean}>();
const emit=defineEmits<{route:[plan:VoiceRoute];rehearse:[takes:(File|undefined)[]]; stop:[]; timing:[ms:number]; fill:[updates:{index:number;ms:number}[]]}>();
const {t}=useI18n();
const extensions='.wav,.mp3,.ogg,.m4a,.flac';
const one=ref<HTMLInputElement>(), many=ref<HTMLInputElement>();
const desk=ref<HTMLDetailsElement>();
const audio=ref<HTMLAudioElement>();
const expanded=ref(false);
const clips=shallowRef(new Map<string,LocalClip>());
const result=ref<{added:number;skipped:number}>();
const row=computed(()=>props.rows[props.current]);
const clip=computed(()=>row.value?.key && clips.value.get(row.value.key) || undefined);
const count=computed(()=>props.rows.filter(r=>r.key && clips.value.has(r.key)).length);
const stale=computed(()=>!!clip.value && !matchesClip(clip.value,row.value,props.track));
const untimed=computed(()=>untimedClips(props.rows,props.track,clips.value,props.changes));
const routes=computed(()=>expanded.value && props.visible && clips.value.size
  ? voiceRoutes(props.item,props.language,clips.value) : []);
function playRoute(plan:VoiceRoute) {
  audio.value?.pause();
  emit('route',plan);
}
const takes=computed(()=>rehearsalClips(props.rows,props.track,clips.value).slice(props.current));
const available=computed(()=>takes.value.filter(Boolean).length);
function rehearse() {
  audio.value?.pause();
  emit('rehearse',takes.value);
}
watch([clips,expanded],()=>emit('stop'));
const canBatch=computed(()=>count.value>1 && untimed.value.length>0);
const scanning=ref(false);
const progress=ref(0);
const measurements=shallowRef<Map<string,number>>();
const picked=ref<string[]>([]);
let reading:AbortController|undefined;
function cancel(){
  reading?.abort();
  reading=undefined;
  scanning.value=false;
  measurements.value=undefined;
  picked.value=[];
}
watch([untimed,expanded,()=>props.visible],cancel,{flush:'sync'});
onBeforeUnmount(cancel);
async function scan(){
  cancel();
  const control=reading=new AbortController();
  const times=new Map<string,number>();
  progress.value=0;
  scanning.value=true;
  for(const {key,clip} of untimed.value){
    const ms=await readClipTime(clip.file,control.signal).catch(()=>null);
    if(control.signal.aborted)return;
    if(ms!==null)times.set(key,ms);
    progress.value++;
  }
  measurements.value=times;
  picked.value=[...times.keys()];
  scanning.value=false;
  reading=undefined;
}
function apply(){
  const updates=untimed.value.flatMap(({key,index})=>{
    const ms=measurements.value?.get(key);
    return ms && picked.value.includes(key)?[{index,ms}]:[];
  });
  cancel();
  if(updates.length)emit('fill',updates);
}
const failed=ref(false);
const src=ref('');
const duration=ref(0);

function clear() {
  clips.value=new Map();
  result.value=undefined;
}
let parent:HTMLDialogElement|null;
onMounted(()=>{
  parent=desk.value?.closest('dialog') ?? null;
  parent?.addEventListener('close',clear);
});
onBeforeUnmount(()=>parent?.removeEventListener('close',clear));
watch(()=>props.track,()=>{result.value=undefined;});
watch([clip,expanded,()=>props.visible],([active,open,visible],_,cleanup)=>{
  src.value='';
  failed.value=false;
  duration.value=0;
  if (!active || !open || !visible) return;
  const url=URL.createObjectURL(active.file);
  src.value=url;
  cleanup(()=>{
    audio.value?.pause();
    URL.revokeObjectURL(url);
  });
});
function pick(event:Event,single:boolean) {
  const input=event.target as HTMLInputElement;
  const files=Array.from(input.files??[]);
  input.value='';
  if (!files.length || !row.value?.key) return;
  const next=localClips(files,props.rows,props.track,clips.value,single ? row.value.key : undefined);
  clips.value=next.clips;
  result.value={added:next.added,skipped:next.skipped};
}
function remove() {
  if (!row.value?.key) return;
  const copy=new Map(clips.value);
  copy.delete(row.value.key);
  clips.value=copy;
  result.value=undefined;
}
function measure(event:Event) {
  const player=event.target as HTMLAudioElement;
  if (player.src!==src.value) return;
  const ms=Math.round(player.duration*1000);
  if (validClipTime(ms)) duration.value=ms;
  else failed.value=true;
}
</script>

<style scoped>
.timing {margin-block:10px}
.takes {max-height:12em;overflow:auto}
.takes label {display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:6px;align-items:center;
  padding:6px 0;font-size:14px;overflow-wrap:anywhere;cursor:pointer}
.takes input {accent-color:var(--spark-revision-mark)}

details {padding-block:6px;border-block:1px dashed var(--spark-revision-rule);margin-block:10px}
summary,button {cursor:pointer;color:var(--spark-revision-mark)}
small {line-height:1.65;color:var(--spark-text-muted)}
.tools,button {display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.tools {justify-content:space-between;margin:6px 0;font-size:14px}
button {border:0;font:inherit;background:linear-gradient(110deg,var(--spark-revision-wash),transparent);padding:7px;text-align:start}
button:disabled {opacity:.6;cursor:default}
audio {display:block;max-width:100%;width:100%;height:38px;margin-block:8px}
[role=alert] {color:var(--spark-revision-cut)}
</style>
