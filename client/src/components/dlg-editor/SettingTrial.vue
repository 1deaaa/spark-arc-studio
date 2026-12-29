<template>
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
      <details v-if="count && count<=32 && lines.length===original.length" class="edits"
        @toggle="comparing=($event.currentTarget as HTMLDetailsElement).open">
        <summary>{{ t('worldTrial.compare',{n:count}) }}</summary>
        <article v-for="{index,diff} in differences" :key="index">
          <p>{{ diff.prefix }}<del>{{ diff.removed }}</del>{{ diff.suffix }}</p>
          <p>{{ diff.prefix }}<ins>{{ diff.inserted }}</ins>{{ diff.suffix }}</p>
          <button type="button" :disabled="busy" @click="restore(index)">{{ t('worldTrial.restore',{n:index+1}) }}</button>
        </article>
      </details>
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
import {Download,X} from '@lucide/vue';
import {compareDialogue} from '@/services/storyComparison';
import {newRequestId} from '@/utils/requestId';
import {downloadBlob} from '@/utils/downloadBlob';
import {proposeSettingDraft,type SettingTarget} from '@/services/changes';

const ChangeReview=defineAsyncComponent(()=>import('./ChangeReview.vue'));
const props=defineProps<{project:string;base:string}>();
const {t}=useI18n();
const dialog=ref<HTMLDialogElement>();
const desk=ref<InstanceType<typeof ChangeReview>>();
const request=ref('');
const busy=ref(false);
const error=ref('');
const draft=ref<{project:string;title:string;base:string;target:SettingTarget;original:string;content:string;id:string}>();
const lines=computed(()=>draft.value?.content.split('\n') ?? []);
const original=computed(()=>draft.value?.original.split('\n') ?? []);
const count=computed(()=>lines.value.filter((line,i)=>line!==original.value[i]).length);
const comparing=ref(false);
const differences=computed(()=>comparing.value ? lines.value.flatMap((line,index)=>{
  const old=original.value[index];
  return old===undefined || old===line ? [] : [{index,diff:compareDialogue(old,line)}];
}) : []);
function restore(index:number){
  const updated=lines.value.slice();
  updated[index]=original.value[index];
  edit(updated.join('\n'));
}
const issue=computed(()=>{
  if (!draft.value) return '';
  if (draft.value.base!==props.base || draft.value.project!==props.project) return 'stale';
  if (lines.value.length!==original.value.length || count.value>32) return 'limit';
  return error.value;
});
const canSend=computed(()=>count.value>0 && (!issue.value || issue.value==='retry'));

function open(title:string,original:string,target:SettingTarget){
  const {project,base}=props;
  if (!base || busy.value || !original.trim()) return;
  draft.value={project,title,base,target,original,content:original,id:newRequestId()};
  error.value='';
  dialog.value?.showModal();
}
defineExpose({open});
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
  if (draft.value) downloadBlob(new Blob([draft.value.content],{type:'text/plain;charset=utf-8'}),'offset' in draft.value.target ? 'worldview-trial.md' : 'outline-trial.md');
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
    const receipt=await proposeSettingDraft(data.project,{
      base:data.base,...data.target,original:data.original,content:data.content,request_id:data.id,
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
button:disabled {opacity:.55;cursor:default}
button:enabled:hover,footer button:last-child {background:linear-gradient(110deg,var(--spark-revision-wash),transparent)}
dialog {width:min(670px,94vw);max-height:90dvh;color:var(--spark-text);background:var(--spark-revision-paper);border:1px solid var(--spark-revision-rule);border-radius:14px;padding:0}
dialog::backdrop {background:color-mix(in srgb,var(--spark-text) 32%,transparent)}
.paper {padding:clamp(12px,3vw,24px);line-height:1.6;overflow-wrap:anywhere}
header,footer {display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between}
p {color:var(--spark-text-muted)}
.edits article {padding:6px 0;border-bottom:1px dashed var(--spark-revision-rule)}
.edits p {white-space:pre-wrap;margin:4px 0}
.edits ins {color:var(--spark-revision-mark);background:var(--spark-revision-wash);text-underline-offset:4px}
.edits p+ p {color:inherit}
pre,textarea {font:inherit;white-space:pre-wrap;overflow-wrap:anywhere}
pre {max-height:19dvh;overflow:auto}
textarea {width:100%;height:34dvh;box-sizing:border-box;margin:12px 0;padding:12px;color:inherit;border:1px solid var(--spark-revision-rule);background:linear-gradient(140deg,var(--spark-revision-wash),transparent);border-radius:8px;line-height:1.85}
</style>
