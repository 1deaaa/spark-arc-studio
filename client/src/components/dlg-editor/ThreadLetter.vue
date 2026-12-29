<template>
  <small v-if="quotes.some(row=>row.reference)">{{ t('threads.fixedSeed') }}</small>
  <section v-if="quotes.length">
    <strong>{{ t('lineLink.previewThread',{n:quotes.length}) }}</strong>
    <div class="preview">
      <div v-for="row in quotes" :key="row.position">
        <small>{{ row.position }} · {{ t(row.role==='setup'?'notes.clue':'storyTime.payoff') }}</small>
        <span>{{ row.quote }}</span>
        <ins v-if="row.draft">{{ row.draft }}</ins>
      </div>
    </div>
    <details>
      <summary>{{ t('threads.paper') }}</summary>
      <small>{{ t('threads.excerpt') }}</small>
      <div class="paper-actions">
        <UiButton size="small" :disabled="disabled" @click="saveProof(false)">{{ t('threads.proof') }}</UiButton>
        <UiButton size="small" :disabled="disabled" @click="saveProof(true)">{{ t('threads.clean') }}</UiButton>
      </div>
    </details>
    <details @toggle="toggleReader">
      <summary>{{ t('threads.reader') }}</summary>
      <ThreadReader v-if="readerMounted" :active="readerOpen && !!local" :quotes="quotes" :marks="marks"
        @locate="emit('locate',$event)" />
    </details>
    <template v-if="quotes.some(row=>!row.reference)">
    <div v-if="withinLimit" class="native">
      <UiButton v-if="!waiting" size="small" :disabled="disabled || external || !!reply.trim()" @click="review">
        {{ t('lineLink.native') }}
      </UiButton>
      <UiButton v-else size="small" @click="stop">{{ t('lineLink.stopWaiting') }}</UiButton>
      <small role="status">{{ t('lineLink.'+(waiting?'nativePending':notice || 'nativeHint')) }}</small>
    </div>
    <details>
      <summary>{{ t('lineLink.manualThread') }}</summary>
      <ReadingBrief :text="letter" :disabled="disabled"/>
    </details>
    <LocalLineLink v-if="local && withinLimit" purpose="thread" :request="payload"
      :disabled="disabled || !!waiting || !!reply.trim()" @running="external=$event" @candidate="receive" />
    <small v-else-if="local && !withinLimit">{{ t('lineLink.limit') }}</small>
    <details ref="panel">
      <summary>{{ t('threads.receive') }}</summary>
      <UiButton v-if="automatic" size="small" @click="clearReply">{{ t('lineLink.discard') }}</UiButton>
      <textarea v-else v-model="reply" rows="3" maxlength="65536" :disabled="disabled || !!waiting || external"
        :aria-label="t('threads.receive')" :placeholder="t('threads.paste')"/>
      <small v-if="reply.trim() && !parsed" role="alert">{{ t('threads.invalid') }}</small>
      <small v-else-if="parsed && !suggestions.length" role="status">{{ t('lineLink.unchanged') }}</small>
      <label v-for="row in suggestions" :key="row.position">
        <input v-model="picked" type="checkbox" :disabled="disabled" :value="row.position"/>
        <span>
          <small>{{ row.position }} · {{ marks[row.position-1].hit.display_path }}</small>
          <del>{{ row.before }}</del>
          <ins>{{ row.replacement }}</ins>
          <small>{{ row.reason }}</small>
        </span>
      </label>
      <UiButton v-if="suggestions.length" size="small" :disabled="disabled || !picked.length" @click="apply">
        {{ t('threads.apply',{n:picked.length}) }}
      </UiButton>
    </details>
    </template>
    <div v-if="undo" role="status">
      <small>{{ t('threads.applied') }}</small>
      <UiButton size="small" :disabled="disabled" @click="restore">{{ t('threads.restore') }}</UiButton>
    </div>
  </section>
</template>

<script setup lang="ts">
import {computed,defineAsyncComponent,onBeforeUnmount,ref,shallowRef,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {UiButton} from '@/components/controls';
import LocalLineLink from './LocalLineLink.vue';
import ReadingBrief from './ReadingBrief.vue';
import {downloadBlob} from '@/utils/downloadBlob';
import {proofKeys,threadProof} from '@/services/threadProof';
import {reviewThread} from '@/services/threadReview';
import {newRequestId} from '@/utils/requestId';
import {threadQuotes,threadSuggestions,type ReadingMark,type RevisionPlan} from '@/services/revealStudy';

const ThreadReader=defineAsyncComponent(()=>import('./ThreadReader.vue'));
const readerOpen=ref(false);
const readerMounted=ref(false);
function toggleReader(event:Event){
  readerOpen.value=(event.target as HTMLDetailsElement).open;
  if(readerOpen.value) readerMounted.value=true;
}
const props=defineProps<{marks:ReadingMark[];choices:RevisionPlan;selected:string[];anchor:string;disabled:boolean;local?:boolean}>();
const emit=defineEmits<{draft:[plan:RevisionPlan];locate:[key:string]}>();
const {t,locale}=useI18n();
const reply=ref('');
const panel=ref<HTMLDetailsElement>();
const automatic=ref(false);
function receive(text:string) {
  if(props.disabled || reply.value.trim()) return;
  reply.value=text;
  automatic.value=true;
  if(panel.value) panel.value.open=true;
}
function clearReply(){
  automatic.value=false;
  reply.value='';
}
const picked=ref<number[]>([]);
const quotes=computed(()=>threadQuotes(props.marks,props.choices,props.selected,props.anchor));
function saveProof(clean:boolean) {
  if(props.disabled || !quotes.value.length) return;
  const words=Object.fromEntries(proofKeys.map(key=>[key,t('threads.'+key)])) as Record<typeof proofKeys[number],string>;
  const color=getComputedStyle(document.body).getPropertyValue('--seed-primary').trim();
  const html=threadProof(quotes.value,clean,words,locale.value,color);
  downloadBlob(new Blob([html],{type:'text/html;charset=utf-8'}),clean?'SparkArc.read.html':'SparkArc.proof.html');
}
// 版本和原文位置仅用于本地识别同文异处，不带入外部委托。
const request=ref('');
watch(()=>JSON.stringify(quotes.value.map(row=>[props.marks[row.position-1].key,row])),()=>{
  request.value=quotes.value.length ? newRequestId() : '';
},{immediate:true});
const payload=computed(()=>JSON.stringify({request:request.value,passages:quotes.value}));
const external=ref(false);
const waiting=shallowRef<AbortController>();
const notice=ref('');
function stop(){
  if(!waiting.value) return;
  waiting.value.abort();
  waiting.value=undefined;
  notice.value='nativeStopped';
}
watch(payload,()=>{notice.value='';stop();},{flush:'sync'});
watch(()=>props.local,active=>{if(!active){stop();external.value=false;}});
onBeforeUnmount(stop);
async function review(){
  if(props.disabled || external.value || waiting.value || reply.value.trim() || !withinLimit.value) return;
  const controller=new AbortController();
  waiting.value=controller;
  notice.value='';
  try {
    const result=await reviewThread(payload.value,controller.signal);
    if(controller.signal.aborted) return;
    if(props.disabled) {notice.value='nativeStopped';return;}
    receive(result);
  } catch(error) {
    if(!controller.signal.aborted) notice.value=error instanceof Error && error.message==='503'
      ? 'nativeSetup':'nativeFailed';
  } finally {
    if(waiting.value===controller) waiting.value=undefined;
  }
}
const withinLimit=computed(()=>quotes.value.length<=32 && new TextEncoder().encode(payload.value).length<=65536);
const letter=computed(()=>[
  t('threads.request'),t('threads.replySpec'),
  JSON.stringify({request:request.value,passages:quotes.value},null,2),
  JSON.stringify({request:request.value,changes:[{position:quotes.value.find(row=>!row.reference)?.position,replacement:'',reason:''}]}),
].join('\n\n'));
const parsed=computed(()=>{
  try {return threadSuggestions(reply.value,request.value,quotes.value);}
  catch {return undefined;}
});
const suggestions=computed(()=>parsed.value??[]);
watch(suggestions,()=>{picked.value=[];});
const undo=shallowRef<{previous:RevisionPlan;after:string}>();
watch(()=>JSON.stringify(props.choices),now=>{
  if(undo.value && now!==undo.value.after) undo.value=undefined;
});
function apply(){
  if(props.disabled) return;
  const selected=suggestions.value.filter(row=>picked.value.includes(row.position));
  if(!selected.length) return;
  const plan={...props.choices};
  for(const row of selected) {
    const key=props.marks[row.position-1].key;
    if(plan[key]?.locked) return;
    plan[key]={...plan[key],replacement:row.replacement};
  }
  undo.value={previous:props.choices,after:JSON.stringify(plan)};
  clearReply();
  emit('draft',plan);
}
function restore(){
  if(props.disabled || !undo.value || undo.value.after!==JSON.stringify(props.choices)) return;
  emit('draft',undo.value.previous);
  undo.value=undefined;
}
</script>

<style scoped>
.paper-actions,.native { margin-block:.7em; display:flex; gap:.4em; flex-wrap:wrap; align-items:center; }
.preview { max-height:24dvh; overflow:auto; line-height:1.65; }
.preview > div { padding:.45em .2em; border-bottom:1px dashed var(--spark-revision-rule); }
section { min-width:0; overflow-wrap:anywhere; }
summary,label { cursor:pointer; }
details { margin:.6em 0; }
textarea { width:100%; box-sizing:border-box; font:inherit; color:inherit; background:var(--spark-revision-paper);
  border:1px solid var(--spark-revision-rule); border-radius:.45em; padding:.55em; resize:vertical; }
label { display:flex; gap:.6em; align-items:baseline; padding-block:.6em; border-block-end:1px dashed var(--spark-revision-rule); }
input { accent-color:var(--spark-revision-mark); }
ins,del,small { display:block; }
del,small { color:var(--spark-text-muted); }
ins { text-decoration:none; color:var(--spark-revision-mark); background:linear-gradient(transparent 68%,var(--spark-revision-wash) 68%); }
</style>
