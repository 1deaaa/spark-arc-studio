<template>
  <details class="sources">
    <summary>
      {{ t('sourceReview.title') }}
      <strong v-if="limited"> · {{ t('sourceReview.limited') }}</strong>
    </summary>
    <small>{{ t('sourceReview.scope') }}</small>
    <div v-for="group in groups" :key="group.name">
      <b>{{ t('sourceReview.'+group.name) }}</b>
      <span v-if="group.name==='graph'" role="status"> · {{ t(graphState) }}</span>
      <div v-for="row in group.rows" :key="row.kind" class="change">
        <strong>{{ t('sourceReview.'+row.kind,{n:row.count}) }}</strong>
        <span v-if="row.titles.length">{{ row.titles.join(' · ') }}</span>
        <small v-if="row.count>row.titles.length">{{ t('sourceReview.others',{n:row.count-row.titles.length}) }}</small>
      </div>
    </div>
    <button type="button" :disabled="busy" @click="check">{{ t(busy?'excerpt.loading':'sourceReview.checkGraph') }}</button>
    <small>{{ t('reviewDesk.literalOnly') }}</small>
  </details>
</template>

<script setup lang="ts">
import {computed, ref, shallowRef, watch} from 'vue';
import {useI18n} from 'vue-i18n';
import type { SourceChanges } from '@/services/semanticSearchService';
import {fetchGraphRAGSingleStatus, type GraphRAGSingleStatusResponse} from '@/services/graphragService';

const props=defineProps<{project:string;semantic?:SourceChanges}>();
const {t}=useI18n();
const graph=shallowRef<GraphRAGSingleStatusResponse>();
const busy=ref(false);
const failed=ref(false);
let version=0;
watch(()=>props.project,()=>{
  version++;
  graph.value=undefined;
  busy.value=failed.value=false;
});
async function check(){
  if(busy.value) return;
  const token=++version;
  busy.value=true;
  failed.value=false;
  graph.value=undefined;
  try {
    const result=await fetchGraphRAGSingleStatus(props.project);
    if (token!==version) return;
    if(result.projectName!==props.project) throw new Error('project');
    graph.value=result;
  } catch {
    if (token===version) failed.value=true;
  } finally {
    if (token===version) busy.value=false;
  }
}
const groups=computed(()=>[
  {name:'semantic',changes:props.semantic},
  {name:'graph',changes:graph.value?.source_changes},
].map(({name,changes})=>({name,rows:Object.entries(changes ?? {}).map(([kind,data])=>({kind,...data}))}))
  .filter(group=>group.rows.length || (group.name==='graph' && (failed.value || graph.value))));
const limited=computed(()=>groups.value.some(group=>group.rows.some(
  row=>row.kind==='partial_files' || row.kind==='skipped_files' || row.kind==='unprocessed_sources'
)));
const graphState=computed(()=>{
  const result=graph.value;
  const status=result?.buildState.status;
  if (!result || status==='error') return 'sourceReview.unknown';
  if (!result.enabled) return 'components.semanticSearchCard.statusDisabled';
  if (status==='queued' || status==='building') return 'components.semanticSearchCard.statusBuilding';
  if (!result.graphReady || !result.metadataReady) return 'components.semanticSearchCard.statusPending';
  if (result.needsRebuild || status==='stale') return 'components.semanticSearchCard.statusPendingUpdate';
  return status==='ready' ? 'components.semanticSearchCard.statusReady' : 'sourceReview.unknown';
});
</script>

<style scoped>
.sources { margin-block:.5em; line-height:1.7; overflow-wrap:anywhere; }
.sources[open] { padding:.55em .8em; background:linear-gradient(110deg,var(--spark-revision-wash),transparent); }
button,summary { cursor:pointer; color:var(--spark-revision-mark); padding:.35em 0; }
small { display:block; color:var(--spark-text-muted); }
.sources>div { margin-top:.6em; }
.change { padding-block:.3em; border-top:1px dashed var(--spark-revision-rule); }
strong { margin-right:.6em; font-weight:500; }
</style>
