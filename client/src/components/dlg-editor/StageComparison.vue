<template>
  <details class="reference">
    <summary>{{ t('stagePair.title') }} <small v-if="item.reference">· v{{ item.reference.version }}</small></summary>
    <p>{{ t('stagePair.scope') }}</p>
    <p v-if="disabled">{{ t('frameLock.first') }}</p>
    <div class="actions">
      <button v-if="item.reference" type="button" :disabled="disabled" @click="open">{{ t('stagePair.compare') }}</button>
      <button type="button" :disabled="disabled" @click="save('pin')">{{ t(item.reference?'stagePair.replace':'stagePair.pin') }}</button>
      <button v-if="item.reference" type="button" :disabled="disabled" @click="save('clear')">{{ t('stagePair.clear') }}</button>
    </div>
    <Teleport to="body">
      <dialog ref="desk" :aria-label="t('stagePair.compare')" @close="visible=false">
        <template v-if="visible && item.reference">
          <header>
            <b>{{ t('stagePair.compare') }}</b>
            <button type="button" @click="desk?.close()">{{ t('walkIn.back') }} <X :size="15"/></button>
          </header>
          <div class="sheet">
            <div class="actions">
              <select v-model="route" :aria-label="t('excerpt.choice')">
                <option v-for="part in routes" :key="part.key" :value="part.key">
                  {{ part.phase==='main' ? t('excerpt.opening') : part.label + (part.phase==='after' ? ' · '+t('stagePair.after') : '') }}
                </option>
              </select>
              <select v-if="languages.length" v-model="lang" :aria-label="t('recording.language')">
                <option v-for="name in languages" :key="name">{{ name }}</option>
              </select>
            </div>
            <div class="actions">
              <button type="button" :disabled="!at" :aria-label="t('excerpt.previousLine')" @click="at--"><ChevronLeft :size="17"/></button>
              <span>{{ at+1 }} / {{ total }}</span>
              <button type="button" :disabled="at+1>=total" :aria-label="t('excerpt.next')" @click="at++"><ChevronRight :size="17"/></button>
              <button v-if="current.every(Boolean)" class="paceButton" type="button" @click="pulse++">{{ t('stagePair.pace') }}</button>
              <small role="status">{{ t('stagePair.'+method) }}</small>
            </div>
            <div class="switch">
              <button v-for="(name,i) in sides" :key="name" type="button" :aria-pressed="side===i" @click="side=i">
                {{ t('stagePair.'+name) }}
              </button>
            </div>
            <div class="pair">
              <article v-for="(version,i) in versions" :key="version.version" :class="{inactiveSide:side!==i}">
                <b class="edition">{{ t('stagePair.'+sides[i]) }} · v{{ version.version }}</b>
                <select :aria-label="t('stagePair.'+sides[i])" :value="positions[i]" :disabled="!rows[i].length"
                  @change="select(i,Number(($event.target as HTMLSelectElement).value))">
                  <option v-if="!current[i]" :value="-1" disabled>{{ t('stagePair.absent') }}</option>
                  <option v-for="(row,j) in rows[i]" :key="row.line" :value="j">{{ j+1 }} · {{ row.source.slice(0,48) }}</option>
                </select>
                <template v-if="current[i]">
                  <ExcerptStage :scenes="scenes[i]" :payload="payload" :still="current[i]!.still" :captions="captions[i]"/>
                  <div class="meter" aria-hidden="true">
                    <i v-if="pulse" :key="pulse" :style="{animationDuration:(current[i]!.duration ?? current[i]!.estimate)+'ms'}"></i>
                  </div>
                  <small v-if="current[i]!.stale">{{ t('recording.old') }} · {{ current[i]!.take?.source }}</small>
                  <small v-else-if="lang && !current[i]!.take">{{ t('stagePair.noTake') }}</small>
                  <small>{{ t(current[i]!.duration===null ? 'stagePair.estimate':'stagePair.duration') }}
                    · {{ ((current[i]!.duration ?? current[i]!.estimate)/1000).toFixed(2) }} s</small>
                </template>
                <p v-else>{{ t('stagePair.absent') }}</p>
              </article>
            </div>
            <p v-if="timing" class="difference" role="status">
              {{ t(timing.delta>0?'stagePair.longer':timing.delta<0?'stagePair.shorter':'stagePair.equal',
                {seconds:(Math.abs(timing.delta)/1000).toFixed(2)}) }}
              <small v-if="timing.estimated"> · {{ t('stagePair.includesEstimate') }}</small>
            </p>
            <p>{{ t('stagePair.scope') }}</p>
          </div>
        </template>
      </dialog>
    </Teleport>
  </details>
</template>

<script setup lang="ts">
import {computed, nextTick, ref, watch, onDeactivated} from 'vue';
import {ChevronLeft,ChevronRight,X} from '@lucide/vue';
import {useI18n} from 'vue-i18n';
import type {StageReference} from '@/services/excerptDrafts';
import type {PresentationPayload} from '@/services/presentationService';
import {compileExcerpt} from '@/services/excerptScene';
import {recordingTracks,stageCaptions} from '@/services/recordingSheet';
import {comparisonTrack,pairLines} from '@/services/stageComparison';
import ExcerptStage from './ExcerptStage.vue';

const props=defineProps<{item:StageReference & {reference?:StageReference};payload?:PresentationPayload;disabled:boolean}>();
const emit=defineEmits<{save:[operation:'pin'|'clear']}>();
const {t}=useI18n();
const desk=ref<HTMLDialogElement>();
const visible=ref(false);
const sides=['reference','current'];
const side=ref(1);
const pulse=ref(0);
const route=ref('main');
const lang=ref('');
const at=ref(0);
const manual=ref<number>();
const versions=computed(()=>props.item.reference ? [props.item.reference,props.item] : []);
const routes=computed(()=>[...new Map(versions.value.flatMap(recordingTracks).map(track=>[track.key,track])).values()]);
const languages=computed(()=>[...new Set(versions.value.flatMap(v=>(v.cues??[]).flatMap(c=>Object.keys(c.takes))))].sort());
const scenes=computed(()=>versions.value.map(v=>compileExcerpt(t('excerpt.scene'),v.speaker,v.text,v.fork?v.branches:[],undefined,v.shots)?.scenes));
const captions=computed(()=>versions.value.map(v=>stageCaptions(v,lang.value,{})));
const rows=computed(()=>versions.value.map(v=>comparisonTrack(v,route.value,lang.value)));
const pairs=computed(()=>pairLines(rows.value[0],rows.value[1]));
const total=computed(()=>rows.value[1].length || rows.value[0].length);
const positions=computed(()=>[manual.value ?? pairs.value[at.value]?.index ?? at.value,rows.value[1].length ? at.value : -1]);
const current=computed(()=>rows.value.map((lines,i)=>lines[positions.value[i]]));
const timing=computed(()=>{
  const [before,after]=current.value;
  if (!before || !after) return null;
  return {delta:(after.duration ?? after.estimate)-(before.duration ?? before.estimate),
    estimated:before.duration===null || after.duration===null};
});
const method=computed(()=>!current.value.every(Boolean) ? 'absent' : manual.value!==undefined ? 'manual' : pairs.value[at.value]?.via);
watch([at,manual,lang,route],()=>{pulse.value=0;});
watch(route,()=>{at.value=0; manual.value=undefined;});
watch(at,()=>{manual.value=undefined;});
watch(()=>props.item,()=>{if(desk.value?.open) desk.value.close();});
onDeactivated(()=>{if(desk.value?.open) desk.value.close();});
function select(i:number,value:number) {
  if (i===1 || !rows.value[1].length) at.value=value;
  else manual.value=value;
}
function save(operation:'pin'|'clear') {
  if (props.disabled) return;
  if (props.item.reference && !window.confirm(t(operation==='pin'?'stagePair.replaceAsk':'stagePair.clearAsk'))) return;
  emit('save',operation);
}
async function open() {
  route.value='main';
  lang.value=languages.value[0]??'';
  at.value=0;
  side.value=1;
  manual.value=undefined;
  visible.value=true;
  await nextTick();
  desk.value?.showModal();
}
</script>

<style scoped>
.reference {margin:10px 0;border-block-start:1px dashed var(--spark-revision-rule)}
summary,button {cursor:pointer;color:var(--spark-revision-mark)}
summary {padding-block:10px}
button,select {background:var(--spark-revision-paper);font:inherit;padding:7px 10px;border:1px solid var(--spark-revision-rule);border-radius:7px;max-width:100%;min-width:0}
select {color:inherit;text-overflow:ellipsis}
button {display:inline-flex;align-items:center;gap:5px}
button:disabled {cursor:default;opacity:.5}
button:hover,button[aria-pressed=true] {background:var(--spark-revision-wash)}
dialog {margin:auto;inset:0;width:min(96vw,1050px);max-height:92dvh;padding:0;border:1px solid var(--spark-revision-rule);border-radius:14px;background:var(--spark-revision-paper);color:var(--spark-text);overflow:auto;overscroll-behavior:contain}
dialog::backdrop {background:color-mix(in srgb,var(--spark-text) 30%,transparent)}
header,.actions,.switch {display:flex;gap:8px;flex-wrap:wrap;align-items:center}
header {position:sticky;top:0;z-index:3;padding:10px 18px;background:var(--spark-revision-paper);justify-content:space-between}
.sheet {padding:0 18px 16px}
.actions {margin-bottom:10px}
.pair {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
article {display:grid;grid-template-columns:minmax(0,1fr);gap:8px;align-content:start}
p,small {color:var(--spark-text-muted);font-size:14px;line-height:1.7;overflow-wrap:anywhere}
.difference {margin-block:10px 4px;color:var(--spark-revision-mark);font-size:16px}
.meter {height:4px;background:var(--spark-revision-wash)}
.meter i {display:block;height:100%;background:var(--spark-revision-mark);transform-origin:left;animation:pace linear both}
@keyframes pace {from {transform:scaleX(0)} to {transform:scaleX(1)}}
@media(prefers-reduced-motion:reduce){.meter,.paceButton {display:none}}
.switch {display:none}
@media(max-width:760px){.pair {grid-template-columns:minmax(0,1fr)}.switch {display:flex;margin-bottom:10px}.switch button {flex:1;justify-content:center}.edition {font-size:14px}.inactiveSide {display:none}}
</style>
