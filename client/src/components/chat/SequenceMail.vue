<template>
  <button v-if="eligible.length" type="button" class="invite" @click="room?.showModal()">
    <Mail :size="16"/>{{ t('sequenceMail.open') }}
  </button>
  <Teleport to="body">
    <dialog ref="room" :aria-label="t('sequenceMail.open')" @close="close">
      <header>
        <strong>{{ t('sequenceMail.open') }}</strong>
        <button type="button" @click="room?.close()">{{ t('walkIn.back') }} <X :size="15"/></button>
      </header>
      <div class="content">
        <details :open="!letter">
          <summary>{{ t('sequenceMail.select',{n:selected.length,total:eligible.length}) }}</summary>
          <small>{{ t('sequenceMail.limit') }}</small>
          <label v-for="route in eligible" :key="route.id">
            <input type="checkbox" v-model="selected" :value="route.id" :disabled="pending"/>
            <span>{{ route.choices.join(' → ') }}<small>{{ route.ending }}</small></span>
          </label>
          <button v-if="!letter" class="prepare" type="button" :disabled="pending || !selected.length" @click="prepare">
            <BookOpen :size="16"/>{{ t(pending?'excerpt.loading':'sequenceMail.prepare') }}
          </button>
          <small role="alert" v-if="failed">{{ t('sequenceMail.failed') }}</small>
        </details>
        <ReadingLetter v-if="prepared" :key="project" :passage="letter?.copy" :project="project"
          :arc="sequence.arc" :routes="reviewRoutes" :positions="positions" :active="active && !!letter"
          @branch="i=>seek(null,i)" @line="i=>seek(i,null)" @locate="seek"/>
      </div>
    </dialog>
  </Teleport>
</template>
<script setup lang="ts">
import {computed,defineAsyncComponent,onBeforeUnmount,onDeactivated,ref,shallowRef,watch} from 'vue';
import {BookOpen,Mail,X} from '@lucide/vue';
import {useI18n} from 'vue-i18n';
import type {compileSequence} from '@/services/ideaSequence';
import type {ReviewRoute} from '@/services/gameTrial';
import {sequenceLetter} from '@/services/sequenceReading';

const ReadingLetter=defineAsyncComponent(()=>import('../dlg-editor/ReadingLetter.vue'));
const props=defineProps<{sequence:ReturnType<typeof compileSequence>;project?:string;active:boolean}>();
const emit=defineEmits<{seek:[route:ReviewRoute,visit?:number]}>();
const {t}=useI18n();
const room=ref<HTMLDialogElement>();
const eligible=computed(()=>props.sequence.routes.filter(row=>row.ending && row.choices.length));
const selected=ref<string[]>([]);
const pending=ref(false);
const prepared=ref(false);
const failed=ref(false);
const letter=shallowRef<Awaited<ReturnType<typeof sequenceLetter>>>();
// 复测沿用逐条预演得到的原始路线，保留事件、开局与结算，顺序与读者稿一致。
const reviewRoutes=computed(()=>letter.value?.paths.map(path=>path.route));
const positions=computed(()=>new Map(letter.value?.paths.map(path=>[path.route.id,path.positions])));
let controller:AbortController|undefined;
function close() {
  controller?.abort();
  pending.value=false;
  if (room.value?.open) room.value.close();
}
watch([()=>props.project,()=>props.sequence],()=>{
  close();
  selected.value=[];
},{flush:'sync'});
watch(selected,()=>{letter.value=undefined;failed.value=false;},{flush:'sync'});
watch(()=>props.active,value=>{if (!value) close();});
onBeforeUnmount(close);
onDeactivated(close);
async function prepare() {
  if (pending.value || !selected.value.length) return;
  failed.value=false;
  pending.value=true;
  controller=new AbortController();
  const {signal}=controller;
  try {
    const result=await sequenceLetter(props.sequence,selected.value,signal);
    if (!signal.aborted) {
      letter.value=result;
      prepared.value=true;
    }
  } catch {
    if (!signal.aborted) failed.value=true;
  } finally {
    if (!signal.aborted) pending.value=false;
  }
}
function seek(line:number|null,branch:number|null) {
  const data=letter.value;
  if (!data) return;
  const path=data.paths[branch ?? 0];
  if (!path) return;
  const position=line===null ? undefined : path.offsets[line+(branch===null ? 0 : data.copy.lines.length)];
  if (line!==null && position===undefined) return;
  close();
  emit('seek',path.route,position);
}
</script>
<style scoped>
button,summary {font:inherit;cursor:pointer;color:var(--spark-revision-mark)}
button {display:inline-flex;align-items:center;justify-content:center;gap:8px;padding:8px;border:0;border-radius:7px;background:none}
button:disabled {opacity:.45;cursor:default}
.invite,.prepare,button:enabled:hover,label:has(input:checked) {background:linear-gradient(104deg,var(--spark-revision-wash),transparent)}
dialog {margin:auto;inset:0;width:min(94vw,710px);max-height:90dvh;overflow:auto;overscroll-behavior:contain;
  background:var(--spark-revision-paper);color:var(--spark-text);padding:0;border:1px solid var(--spark-revision-rule);border-radius:12px}
dialog::backdrop {background:color-mix(in srgb,var(--spark-text) 28%,transparent)}
header {display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;padding:10px 16px;
  background:var(--spark-revision-paper);position:sticky;top:0;z-index:2}
.content {padding:0 16px 18px;line-height:1.65;overflow-wrap:anywhere}
summary {padding-block:8px}
label {display:flex;align-items:baseline;gap:10px;border-block-end:1px dashed var(--spark-revision-rule);padding:10px 6px;cursor:pointer}
input {flex:none;accent-color:var(--spark-revision-mark)}
small {display:block;color:var(--spark-text-muted);font-size:14px}
.prepare {margin-top:12px}
</style>
