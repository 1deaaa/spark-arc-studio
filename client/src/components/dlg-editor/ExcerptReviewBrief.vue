<template>
  <details v-if="rows.length" class="brief" @toggle="toggle">
    <summary>{{ t('lineBrief.title') }} · {{ rows.length }}</summary>
    <template v-if="open">
      <p>{{ t('lineBrief.scope') }}</p>
      <div class="choices">
        <label v-for="row in rows" :key="row.line">
          <input type="checkbox" v-model="picked" :value="row.line"
            :disabled="busy || (picked.length>=12 && !picked.includes(row.line))" />
          <span>
            <small>{{ t('lineBrief.line',{n:row.line+1}) }} · {{ row.current }}</small>
            <del>{{ row.base }}</del>
            <ins v-if="row.source">{{ row.source }}</ins>
            <small v-else>{{ t('sourceAudit.removed') }}</small>
            <small v-if="row.locked">{{ t('excerpt.lockHint') }}</small>
          </span>
        </label>
      </div>
      <p v-if="failed" role="alert">{{ t('lineBrief.failed') }}</p>
      <template v-if="brief">
        <div class="actions">
          <button type="button" :disabled="busy" @click="copy">{{ t(copied?'components.mcpConnectCard.copied':'handoffDesk.copy') }} · {{ picked.length }}</button>
          <button type="button" :disabled="busy" @click="download">{{ t('lineBrief.download') }}</button>
          <button type="button" :aria-expanded="expanded" @click="expanded=!expanded">{{ t('handoffDesk.preview') }}</button>
        </div>
        <small v-if="manual" role="alert">{{ t('handoffDesk.manual') }}</small>
        <textarea v-if="expanded" readonly rows="6" :aria-label="t('handoffDesk.preview')" :value="brief" @focus="selectText" />
        <details>
          <summary>{{ t('lineBrief.receive') }}</summary>
          <p>{{ t('lineBrief.returnHint') }}</p>
          <textarea rows="3" :aria-label="t('lineBrief.receive')" maxlength="65537" v-model="raw" />
          <p v-if="raw.trim() && !answers" role="alert">{{ t('lineBrief.invalid') }}</p>
          <div v-for="answer in answers" :key="answer.row.line" class="reply">
            <small>{{ t('lineBrief.line',{n:answer.row.line+1}) }} · {{ answer.row.current }}</small>
            <p>{{ answer.reason }}</p>
            <template v-if="answer.suggestion">
              <ins>{{ answer.suggestion }}</ins>
              <template v-if="answer.suggestion===answer.row.source">
                <small>{{ t('lineBrief.preserve') }}</small>
                <button type="button" :disabled="busy" @click="compare(answer.row)">{{ t('lineBrief.sync') }}</button>
              </template>
              <label v-if="multiple">
                <input type="checkbox" v-model="included" :value="answer.row.line" :disabled="busy" />
                {{ t('lineBrief.include') }}
              </label>
              <button v-else type="button" :disabled="busy" @click="emit('draft',suggestions)">
                {{ t('frameLock.tryDraft') }}
              </button>
            </template>
          </div>
          <button v-if="multiple" type="button" :disabled="busy || !suggestions.length"
            @click="emit('draft',suggestions)">{{ t('lineBrief.stage',{n:suggestions.length}) }}</button>
        </details>
      </template>
    </template>
  </details>
</template>

<script setup lang="ts">
import { computed, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { useBriefCopy } from '@/composables/useBriefCopy';
import type { SavedExcerpt, SourceCheck } from '@/services/excerptDrafts';
import { readReviewReply, reviewRows, reviewUnit, type ReviewRow, type ReviewUnit } from '@/services/excerptReviewBrief';
import type { NovelHit } from '@/services/novelSearch';
import type { LineSuggestion } from '@/services/excerptScene';
import { downloadBlob } from '@/utils/downloadBlob';

const props=defineProps<{item:SavedExcerpt;checks:SourceCheck[];busy:boolean}>();
const emit=defineEmits<{draft:[suggestions:LineSuggestion[]];compare:[hit:NovelHit,line:number]}>();
function compare(row:ReviewRow) {
  const check=props.checks.find(check=>check.line===row.line);
  if (!props.busy && !row.locked && check?.status==='candidate' && check.current?.matched===row.source)
    emit('compare',check.current,row.line);
}
const {t}=useI18n();
const rows=computed(()=>reviewRows(props.item,props.checks));
const open=ref(false);
const picked=ref<number[]>([]);
const raw=ref('');
const failed=ref(false);
const units=shallowRef<ReviewUnit[]>([]);
const chosen=computed(()=>rows.value.filter(row=>picked.value.includes(row.line)));
function toggle(event:Event) {
  open.value=(event.target as HTMLDetailsElement).open;
}
watch([()=>props.item.id,()=>props.item.version],()=>{
  picked.value=[];
  raw.value='';
});
watch(chosen,async (selection,_,cleanup)=>{
  let active=true;
  cleanup(()=>{active=false;});
  units.value=[];
  failed.value=false;
  if(!selection.length) return;
  try {
    const result=await Promise.all(selection.map(row=>reviewUnit(props.item,row)));
    if(active) units.value=result;
  } catch {
    if(active) failed.value=true;
  }
},{flush:'sync'});
const json=computed(()=>units.value.length ? JSON.stringify({units:units.value},null,2) : '');
const brief=computed(()=>json.value ? [t('lineBrief.request'),
  '[{"target":"line-…","reason":"…","suggestion":""}]',json.value].join('\n\n') : '');
const {expanded,copied,manual,copy,selectText}=useBriefCopy(brief);
function download(){
  if(json.value) downloadBlob(new Blob([json.value],{type:'application/json'}),'SparkArc.adaptation.json');
}
const answers=computed(()=>{
  if(!raw.value.trim() || !units.value.length) return null;
  const selected=new Map(units.value.map((unit,i)=>[unit.targets[0].target,chosen.value[i]]));
  try {return readReviewReply(raw.value,props.item,selected);}
  catch {return null;}
});
const included=ref<number[]>([]);
watch(answers,()=>{included.value=[];},{flush:'sync'});
const multiple=computed(()=>(answers.value?.filter(row=>row.suggestion).length ?? 0)>1);
const suggestions=computed<LineSuggestion[]>(()=>(answers.value ?? []).flatMap(({row,suggestion})=>
  suggestion && (!multiple.value || included.value.includes(row.line))
    ? [{index:row.index,quote:row.current.trim(),suggestion}] : []));
</script>

<style scoped>
.brief { margin:8px 0; padding-block:9px; border-block:1px solid var(--spark-revision-rule); overflow-wrap:anywhere; }
summary { cursor:pointer; color:var(--spark-revision-mark); padding-block:5px; }
.choices { max-height:34dvh; overflow:auto; }
label { display:flex; align-items:baseline; gap:10px; padding:10px 8px; cursor:pointer; }
label:has(:checked), .reply { background:var(--spark-revision-wash); }
label + label, .reply { border-top:1px solid var(--spark-revision-rule); }
.reply { padding:10px; }
input { accent-color:var(--spark-revision-mark); }
small,del,ins { display:block; white-space:pre-wrap; line-height:1.6; }
del { color:var(--spark-revision-cut); }
ins { text-decoration:none; font-weight:600; }
.actions { display:flex; flex-wrap:wrap; gap:6px; margin:8px 0; }
button { cursor:pointer; padding:7px 10px; font:inherit; border-radius:8px; border:1px solid var(--action-edge); color:var(--action-ink); background:var(--action-paper); }
textarea { width:100%; box-sizing:border-box; font:inherit; color:inherit; background:var(--spark-revision-paper); border:1px solid var(--spark-revision-rule); padding:8px; resize:vertical; }
[role=alert] { color:var(--spark-revision-cut); }
</style>
