<template>
  <button class="trial" type="button" :disabled="!base || !section.body.trim()" @click="open">
    <PenLine :size="15"/>{{ t('worldTrial.open') }}
  </button>
  <dialog ref="dialog" :aria-label="t('worldTrial.open')" @cancel="!mayClose() && $event.preventDefault()">
    <div v-if="draft" class="paper">
      <header>
        <strong>{{ draft.title || t('reviewDesk.worldLabel') }}</strong>
        <button type="button" :aria-label="t('seriesWorld.close')" :disabled="busy" @click="close"><X :size="18"/></button>
      </header>
      <p>{{ t('worldTrial.guide') }}</p>
      <details>
        <summary>{{ t('reviewDesk.baseline') }}</summary>
        <pre>{{ draft.original }}</pre>
      </details>
      <textarea :value="draft.content" :disabled="busy" :aria-label="t('worldTrial.open')"
        @input="edit(($event.target as HTMLTextAreaElement).value)" />
      <p v-if="issue" role="alert">{{ t('worldTrial.'+issue) }}</p>
      <footer>
        <button type="button" @click="download"><Download :size="15"/>{{ t('reviewDesk.copyCandidate') }}</button>
        <button type="button" :disabled="busy || !canSend" @click="submit">{{ t('worldTrial.send',{n:count}) }}</button>
      </footer>
    </div>
  </dialog>
  <ChangeReview v-if="request" ref="desk" dialog-only :project="project"/>
</template>

<script setup lang="ts">
import {computed,defineAsyncComponent,ref,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {Download,PenLine,X} from '@lucide/vue';
import type {WorldviewSection} from '@/utils/worldviewMarkdown';
import {newRequestId} from '@/utils/requestId';
import {downloadBlob} from '@/utils/downloadBlob';
import {proposeWorldDraft} from '@/services/changes';

const ChangeReview=defineAsyncComponent(()=>import('../dlg-editor/ChangeReview.vue'));
const props=defineProps<{project:string;section:WorldviewSection;source:string;base:string}>();
const {t}=useI18n();
const dialog=ref<HTMLDialogElement>();
const desk=ref<InstanceType<typeof ChangeReview>>();
const request=ref('');
const busy=ref(false);
const error=ref('');
const draft=ref<{project:string;title:string;base:string;offset:number;original:string;content:string;id:string}>();
const lines=computed(()=>draft.value?.content.split('\n') ?? []);
const original=computed(()=>draft.value?.original.split('\n') ?? []);
const count=computed(()=>lines.value.filter((line,i)=>line!==original.value[i]).length);
const issue=computed(()=>{
  if (!draft.value) return '';
  if (draft.value.base!==props.base || draft.value.project!==props.project) return 'stale';
  if (lines.value.length!==original.value.length || count.value>32) return 'limit';
  return error.value;
});
const canSend=computed(()=>count.value>0 && (!issue.value || issue.value==='retry'));

function open(){
  const {section,source,project,base}=props;
  if (!base || busy.value) return;
  const start=source.indexOf(section.body,section.bodyStartOffset);
  if (start<0 || start+section.body.length>section.endOffset) return;
  const offset=Array.from(source.slice(0,start)).length;
  draft.value={project,title:section.title,base,offset,original:section.body,content:section.body,id:newRequestId()};
  error.value='';
  dialog.value?.showModal();
}
function edit(value:string){
  if (!draft.value) return;
  draft.value.content=value;
  draft.value.id='';
  if (error.value!=='stale') error.value='';
}
function mayClose(){
  return !busy.value && (draft.value?.original===draft.value?.content || window.confirm(t('worldTrial.discard')));
}
function close(){
  if (mayClose()) dialog.value?.close();
}
function download(){
  if (draft.value) downloadBlob(new Blob([draft.value.content],{type:'text/plain;charset=utf-8'}),'worldview-trial.md');
}
watch([desk,request],([review,id])=>{if (review && id) review.openProposal(id,'author');},{flush:'post'});
async function submit(){
  const data=draft.value;
  if (!data || !canSend.value || busy.value) return;
  busy.value=true;
  error.value='';
  request.value='';
  try {
    data.id ||= newRequestId();
    const receipt=await proposeWorldDraft(data.project,{
      base:data.base,offset:data.offset,original:data.original,content:data.content,request_id:data.id,
    });
    if (data.project!==props.project) return;
    dialog.value?.close();
    request.value=receipt.request_id;
  } catch (err) {
    const status=err instanceof Error ? err.message : '';
    error.value=status==='409' ? 'stale' : ['400','422'].includes(status) ? 'limit' : 'retry';
  } finally { busy.value=false; }
}
</script>

<style scoped>
button,summary {cursor:pointer;color:var(--spark-revision-mark)}
button {display:inline-flex;align-items:center;gap:5px;background:transparent;border:0;border-radius:6px;font:inherit;padding:8px}
.trial {flex:none;font-size:14px}
button:disabled {opacity:.55;cursor:default}
button:enabled:hover,footer button:last-child {background:linear-gradient(110deg,var(--spark-revision-wash),transparent)}
dialog {width:min(670px,94vw);max-height:90dvh;color:var(--spark-text);background:var(--spark-revision-paper);border:1px solid var(--spark-revision-rule);border-radius:14px;padding:0}
dialog::backdrop {background:color-mix(in srgb,var(--spark-text) 32%,transparent)}
.paper {padding:clamp(12px,3vw,24px);line-height:1.6;overflow-wrap:anywhere}
header,footer {display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between}
p {color:var(--spark-text-muted)}
pre,textarea {font:inherit;white-space:pre-wrap;overflow-wrap:anywhere}
pre {max-height:19dvh;overflow:auto}
textarea {width:100%;height:34dvh;box-sizing:border-box;margin:12px 0;padding:12px;color:inherit;border:1px solid var(--spark-revision-rule);background:linear-gradient(140deg,var(--spark-revision-wash),transparent);border-radius:8px;line-height:1.85}
</style>
