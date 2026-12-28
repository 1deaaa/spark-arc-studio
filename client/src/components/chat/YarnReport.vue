<template>
  <section v-if="bridge" class="yarn">
    <strong>Yarn Spinner · {{ bridge.source.split('\n')[0].slice(2) }}</strong>
    <small>{{ t('yarn.start',{n:bridge.routes.length}) }}</small>
    <button v-if="bridge.notes.length" type="button" @click="show(bridge)">
      {{ t('yarn.notes',{n:bridge.notes.length}) }}
    </button>
    <button type="button" @click="save"><Download :size="15"/> {{ t('yarn.save') }}</button>
    <small v-if="failed" role="alert">{{ t('yarn.failed') }}</small>
  </section>
  <dialog ref="panel" :aria-label="t('yarn.heading')" @close="current=undefined">
    <section v-if="current">
      <header>
        <strong>{{ t('yarn.heading') }}</strong>
        <button type="button" :aria-label="t('seriesWorld.close')" @click="panel?.close()"><X :size="18"/></button>
      </header>
      <p>{{ t(current.blocked?'yarn.blocked':'yarn.adapted') }}</p>
      <article v-for="(issue,i) in current.notes.slice(0,40)" :key="i">
        <small>{{ t('yarn.row',{n:issue.line}) }} · {{ t('yarn.'+issue.reason) }}</small>
        <pre>{{ issue.text.slice(0,320) }}</pre>
      </article>
      <button type="button" @click="report"><Download :size="15"/> {{ t('yarn.report') }}</button>
    </section>
  </dialog>
</template>

<script setup lang="ts">
import {ref,shallowRef,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {Download,X} from '@lucide/vue';
import {restoreYarn,type YarnBridge} from '@/services/yarnBridge';
import {downloadBlob} from '@/utils/downloadBlob';

const props=defineProps<{bridge?:YarnBridge; source?:string}>();
const {t}=useI18n();
const failed=ref(false);
const current=shallowRef<YarnBridge>();
const panel=ref<HTMLDialogElement>();
watch(()=>props.source,()=>{failed.value=false;});
function show(bridge:YarnBridge) {
  current.value=bridge;
  panel.value?.showModal();
}
function save() {
  if (!props.bridge || !props.source) return;
  const result=restoreYarn(props.bridge,props.source);
  failed.value=result===null;
  if (result!==null) downloadBlob(new Blob([result],{type:'text/plain;charset=utf-8'}),'revised.yarn');
}
function report() {
  if (!current.value) return;
  const {original,notes,blocked}=current.value;
  const data={format:'sparkarc.yarn-report.v1',blocked,notes:notes.map(n=>({...n,message:t('yarn.'+n.reason)})),original};
  downloadBlob(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}),'yarn-report.json');
}
defineExpose({show});
</script>

<style scoped>
.yarn {display:grid;gap:8px;border-block:1px dashed var(--spark-revision-rule);padding-block:12px}
button,header {display:flex;gap:8px;align-items:center}
button {width:fit-content;background:linear-gradient(110deg,var(--spark-revision-wash),transparent);border:0;cursor:pointer;border-radius:7px;padding:6px 9px;font:inherit;color:var(--spark-revision-mark)}
header {justify-content:space-between;font-size:19px}
dialog {width:min(92vw,580px);padding:20px;max-height:80dvh;background:var(--spark-revision-paper);color:var(--spark-text);border:1px solid var(--spark-revision-rule);border-radius:13px}
dialog::backdrop {background:color-mix(in srgb,var(--spark-text) 20%,transparent)}
article {padding-block:8px;border-top:1px dashed var(--spark-revision-rule)}
pre {white-space:pre-wrap;overflow-wrap:anywhere;margin-block:4px}
small {color:var(--spark-text-muted);line-height:1.65}
</style>
