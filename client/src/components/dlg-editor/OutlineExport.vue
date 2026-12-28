<template>
  <dialog ref="panel" :aria-label="t('components.outlineEditor.plan')" @cancel.prevent="close">
    <header>
      <strong>{{ t('components.outlineEditor.plan') }}</strong>
      <button :disabled="writing" @click="close">{{ t('common.cancel') }}</button>
    </header>
    <div v-if="!receipt" class="modes">
      <button v-for="kind in formats" :key="kind" :aria-pressed="format===kind" :disabled="busy"
        @click="preview(kind)">{{ t(kind==='arc'?'components.outlineEditor.arc':'components.outlineEditor.md') }}</button>
    </div>
    <p v-if="busy" role="status">{{ t('components.agentFlowBlueprint.loading') }}</p>
    <p v-if="error" role="alert">{{ t(error) }}</p>
    <template v-if="receipt">
      <p v-if="!error" role="status">{{ t('components.outlineEditor.done',{n:receipt.length}) }}</p>
      <p v-for="file in receipt" :key="file.filename">{{ file.filename }}</p>
    </template>
    <template v-else-if="files.length && !error">
      <small>{{ t('components.outlineEditor.planHint') }}</small>
      <section v-for="file in files" :key="file.filename">
        <input type="checkbox" v-model="selected" :disabled="busy || file.unchanged" :value="file.filename" :aria-label="file.filename"/>
        <details>
          <summary>{{ file.filename }} <small>{{ t(file.unchanged?'components.outlineEditor.sameDraft':file.revision?'components.outlineEditor.exists':'components.outlineEditor.fresh') }}</small></summary>
          <div class="compare">
            <div v-if="file.revision && !file.unchanged">
              <small>{{ t('components.outlineEditor.beforeDraft',{n:file.previousLength}) }}</small>
              <p>{{ file.start?'…':'' }}{{ file.previous }}{{ (file.previousLength??0)>(file.start??0)+360?'…':'' }}</p>
            </div>
            <div>
              <small>{{ t('components.outlineEditor.afterDraft',{n:file.length}) }}</small>
              <p>{{ file.start?'…':'' }}{{ file.sample }}{{ (file.length??0)>(file.start??0)+360?'…':'' }}</p>
            </div>
          </div>
          <button type="button" :disabled="busy" @click="download(file)">{{ t('components.outlineEditor.draftCopy') }}</button>
        </details>
      </section>
      <footer>
        <label v-if="existing"><input type="checkbox" :disabled="busy" v-model="overwrite"/>
          {{ t('components.outlineEditor.approve',{n:existing}) }}</label>
        <button :disabled="busy || !chosen.length || (!!existing && !overwrite)" @click="write">
          {{ t('components.outlineEditor.publish',{n:chosen.length}) }}
        </button>
      </footer>
    </template>
  </dialog>
</template>
<script setup lang="ts">
import {ref,computed,onMounted,onBeforeUnmount,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {exportOutlineToFiles,type OutlineExportFile} from '@/services/storyService';
import bus from '@/eventBus';
import { downloadBlob } from '@/utils/downloadBlob';

const props=defineProps<{project:string;mode:'script'|'novel';prepare:()=>Promise<string>}>();
const emit=defineEmits<{close:[]}>();
const {t}=useI18n();
const formats=['novel','arc'] as const;
const format=ref<typeof formats[number]>(props.mode==='novel'?'novel':'arc');
const files=ref<OutlineExportFile[]>([]);
const receipt=ref<OutlineExportFile[]>();
const selected=ref<string[]>([]);
const overwrite=ref(false);
const busy=ref(false);
const writing=ref(false);
const error=ref('');
const panel=ref<HTMLDialogElement>();
const chosen=computed(()=>{
  const picked=new Set(selected.value);
  return files.value.filter(file=>picked.has(file.filename));
});
const existing=computed(()=>chosen.value.filter(file=>!!file.revision).length);
watch(selected,()=>{overwrite.value=false;},{flush:'sync'});
let disposed=false;
let base='';
onBeforeUnmount(()=>{disposed=true;panel.value?.close();});
onMounted(()=>{panel.value?.showModal();void preview(format.value);});
function close(){if (!writing.value) emit('close');}
async function preview(kind:typeof format.value) {
  if (busy.value) return;
  format.value=kind;
  busy.value=true;
  files.value=[];
  selected.value=[];
  error.value='';
  try {
    base=await props.prepare();
    if (disposed) return;
    if (!base) {error.value='components.outlineEditor.guard';return;}
    const result=await exportOutlineToFiles(props.project,{format:kind,check_only:true,base});
    if (!result.success || result.base!==base || !result.files?.length) {
      error.value='components.outlineEditor.reloadExport';
      return;
    }
    files.value=result.files;
    selected.value=files.value.filter(file=>!file.revision).map(file=>file.filename);
  } catch {error.value='components.outlineEditor.writeFailed';}
  finally {busy.value=false;}
}
async function download(file:OutlineExportFile) {
  if (busy.value) return;
  busy.value=true;
  try {
    const result=await exportOutlineToFiles(props.project,{format:format.value,base,check_only:true,download:file.filename});
    if (disposed) return;
    if (!result.success || result.base!==base || typeof result.draft!=='string') {
      error.value='components.outlineEditor.reloadExport';
      return;
    }
    downloadBlob(new Blob([result.draft],{type:'text/plain;charset=utf-8'}),'SparkArc-'+file.filename);
  } catch {error.value='components.outlineEditor.downloadFailed';}
  finally {busy.value=false;}
}
async function write() {
  if (busy.value || receipt.value || !chosen.value.length || (existing.value && !overwrite.value)) return;
  busy.value=writing.value=true;
  try {
    const current=await props.prepare();
    if (disposed) return;
    if (current!==base) {error.value='components.outlineEditor.reloadExport';return;}
    const targets=Object.fromEntries(chosen.value.map(file=>[file.filename,file.revision]));
    const result=await exportOutlineToFiles(props.project,{format:format.value,base,targets,overwrite:overwrite.value});
    if (disposed) return;
    if (result.files?.length) {
      receipt.value=result.files;
      bus.emit('refresh-file-tree');
    }
    if (!result.success || !receipt.value)
      error.value=result.error==='interrupted'?'components.outlineEditor.interrupted':'components.outlineEditor.reloadExport';
  } catch {error.value='components.outlineEditor.writeFailed';}
  finally {busy.value=writing.value=false;}
}
</script>
<style scoped>
dialog {width:min(560px,92vw);margin:auto;max-height:85dvh;overflow:auto;overscroll-behavior:contain;
  background:var(--spark-revision-paper);color:var(--spark-revision-ink);font:inherit;line-height:1.7;
  box-sizing:border-box;border:1px solid var(--action-edge);border-radius:14px;padding:0 16px;overflow-wrap:anywhere}
dialog::backdrop {background:rgb(9 14 26 / 48%)}
header,.modes,section {display:flex;align-items:baseline;gap:10px;padding-block:10px}
header,footer {position:sticky;z-index:1;background:var(--spark-revision-paper);padding-block:14px}
header {top:0;align-items:center;justify-content:space-between}
footer {bottom:0;display:grid;gap:8px}
.modes {flex-wrap:wrap}
section {border-top:1px dashed var(--spark-revision-rule)}
.compare {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,190px),1fr));gap:14px;margin-top:12px}
.compare>div {min-width:0}
details button {margin-bottom:8px}
details {flex:1;min-width:0}
button,summary,label {cursor:pointer;color:var(--action-ink)}
button {font:inherit;padding:6px 10px;background:var(--action-paper);border:1px solid var(--action-edge);border-radius:7px}
button[aria-pressed=false] {background:none;border-color:transparent}
button:disabled {opacity:.6;cursor:default}
small {color:var(--spark-text-muted)}
p {white-space:pre-wrap;margin:8px 0 16px}
label {color:var(--spark-danger)}
</style>
