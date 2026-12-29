<template>
  <details class="host">
    <summary>{{ t('gameHost.title') }} · {{ status }}</summary>
    <small>{{ t('gameHost.scope') }}</small>
    <p v-if="report.lost_ack?.length">{{ t('gameHost.lostAck', { engines: report.lost_ack.join(' / ') }) }}</p>
    <p v-if="review.missing.length">{{ t('gameHost.notReported',{engines:review.missing.join(' / ')}) }}</p>
    <template v-if="review.first">
      <p>{{ t('gameHost.orderHint') }}</p>
      <p v-if="alignment?.ambiguous">{{ t('gameHost.ambiguous') }}</p>
      <template v-else-if="alignment">
        <p>{{ t('gameHost.offset',{engine:alignment.engine,n:alignment.unmatched.length}) }}</p>
        <section v-for="{record,position} in alignment.unmatched" :key="position">
          <strong>{{ alignment.engine }} #{{ position }} · {{ t('gameHost.'+record.kind,{n:record.count}) }}</strong>
          <small>{{ t('gameExport.arcLine',{n:record.line}) }}</small>
          <slot :line="record.line" />
        </section>
      </template>
      <button v-if="alignment && !alignment.ambiguous" type="button" :aria-expanded="all" @click="all=!all">
        {{ t(all?'gameHost.foldRaw':'gameHost.raw') }}
      </button>
      <button v-else type="button" :aria-pressed="all" @click="all=!all">
        {{ t(all?'gameHost.onlyDiff':'gameHost.allRecords') }}
      </button>
    </template>
    <section v-for="row in shown" :key="row.at">
      <strong>#{{ row.at+1 }} <span v-if="row.difference">· {{ t('gameHost.'+row.difference) }}</span></strong>
      <div class="pair">
        <div v-for="engine in columns" :key="engine">
          <b>{{ review.paired && !review.first ? 'Unity · Godot' : engine }}</b>
          <template v-if="row[engine]">
            {{ t('gameHost.'+row[engine].kind,{n:row[engine].count}) }}
            <small>{{ t('gameExport.arcLine',{n:row[engine].line}) }}</small>
          </template>
          <small v-else>{{ t('gameHost.absent') }}</small>
        </div>
      </div>
      <slot v-for="line in lines(row)" :key="line" :line="line"/>
    </section>
    <details v-if="brief" @toggle="expanded=($event.target as HTMLDetailsElement).open">
      <summary>{{ t('outcome.delegate') }}</summary>
      <template v-if="expanded">
        <textarea readonly rows="5" :value="brief" :aria-label="t('handoffDesk.preview')" @focus="selectText"/>
        <button type="button" @click="copy">{{ t(copied?'components.mcpConnectCard.copied':'handoffDesk.copy') }}</button>
        <small v-if="manual" role="alert">{{ t('handoffDesk.manual') }}</small>
      </template>
    </details>
  </details>
</template>

<script setup lang="ts">
import {computed,ref,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {useBriefCopy} from '@/composables/useBriefCopy';
import {compareHostRecords,type GameReport,type HostObservation} from '@/services/gameReport';

const props=defineProps<{report:Pick<GameReport,'baseline'|'engines'|'host'|'lost_ack'>}>();
const {t}=useI18n();
const all=ref(false);
watch(()=>props.report,()=>{all.value=false;});
const review=computed(()=>compareHostRecords(props.report));
const alignment=computed(()=>review.value.alignment);
const status=computed(()=>{
  const {missing,first,paired}=review.value;
  if(first) return t('gameHost.first',{n:first.at+1});
  if(paired) return t('gameHost.agree');
  return missing.length ? t('gameHost.incomplete') : props.report.engines.join(' / ');
});
const columns=computed(()=>{
  const {paired,first}=review.value;
  const available=props.report.engines.filter(engine=>props.report.host?.[engine]);
  return paired && !first ? available.slice(0,1) : available;
});
const shown=computed(()=>{
  if (all.value || !review.value.first) return review.value.rows;
  if (alignment.value && !alignment.value.ambiguous) return [];
  return review.value.rows.filter(row=>row.difference);
});
function lines(row:ReturnType<typeof compareHostRecords>['rows'][number]){
  return [...new Set(columns.value.flatMap(engine=>row[engine]?[row[engine].line]:[]))];
}
// 只交出定位所需的三个字段。即使外部回执有其他字段，也不包含日志、备注和原稿。
function point(entry?:HostObservation){
  return entry ? {kind:entry.kind,line:entry.line,count:entry.count} : null;
}
const brief=computed(()=>{
  const {missing,first,alignment}=review.value;
  if(!missing.length && !first) return '';
  const target={baseline:props.report.baseline,engines:props.report.engines,missing,
    alignment:alignment && {engine:alignment.engine,ambiguous:alignment.ambiguous,
      unmatched:alignment.unmatched?.map(({position,record})=>({position,...point(record)}))},
    position:first ? first.at+1 : undefined,
    Unity:first ? point(first.Unity) : undefined,Godot:first ? point(first.Godot) : undefined};
  return t('gameHost.task')+'\n\n'+JSON.stringify(target,null,2);
});
const {copy,copied,manual,expanded,selectText}=useBriefCopy(brief);
</script>

<style scoped>
.host {min-width:0;overflow-wrap:anywhere;line-height:1.65}
summary,button {cursor:pointer;color:var(--spark-revision-mark);padding-block:.4rem;font:inherit;text-align:start}
small {display:block;color:var(--spark-text-muted)}
section {margin:.55rem 0;padding:.65rem;border-inline-start:2px solid var(--spark-revision-rule);
  background:linear-gradient(105deg,var(--spark-revision-wash),transparent)}
strong {color:var(--spark-revision-mark)}
.pair {display:grid;gap:.6em;grid-template-columns:repeat(auto-fit,minmax(min(100%,154px),1fr));margin-block:.4em}
b {display:block}
textarea {width:100%;display:block;resize:vertical;border:1px solid var(--spark-revision-rule);padding:.45em;color:inherit;background:var(--spark-revision-paper)}
</style>
