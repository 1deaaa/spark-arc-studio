<template>
  <details class="audit">
    <summary>{{ t('termAudit.title') }}</summary>
    <p>{{ t('termAudit.hint') }}</p>
    <button type="button" :disabled="disabled" @click="emit('scan',false)">{{ t('termAudit.scan') }}</button>
    <template v-if="pages.length">
      <button v-if="more" type="button" :disabled="disabled" @click="emit('scan',true)">{{ t('novelSearch.more') }}</button>
      <p role="status" v-if="more || found.skipped.length">{{ t('termAudit.partial',{n:found.skipped.length}) }}</p>
      <details v-if="report.unverified.length">
        <summary>{{ t('termAudit.unverified',{n:report.unverified.length}) }}</summary>
        <p v-for="path in unresolved" :key="path">{{ path }}</p>
      </details>
      <details v-if="report.rows.length">
        <summary>{{ t('termAudit.range') }}{{ bounds.from || bounds.to ? ' ✓' : '' }}</summary>
        <label v-for="edge in edges" :key="edge">{{ t('termRange.'+edge) }}
          <select v-model="bounds[edge]">
            <option value="">{{ t('termAudit.any') }}</option>
            <option v-for="{key,hit,status} in report.rows" :key="key" :value="key">
              {{ t('termAudit.'+status) }} · {{ hit.display_path }} · {{ hit.line }}:{{ hit.column }}　{{ hit.before.slice(-12) }}{{ hit.matched }}{{ hit.after.slice(0,12) }}
            </option>
          </select>
        </label>
        <button v-if="bounds.from || bounds.to" type="button" @click="bounds={from:'',to:''}">{{ t('termAudit.any') }}</button>
      </details>
      <p v-if="!pending" role="alert">{{ t('termRange.order') }}</p>
      <template v-else>
        <p role="status">{{ t('termAudit.count',{n:pending.length,total:report.rows.length}) }}</p>
        <template v-if="pending.length">
          <div v-if="!focus && groups.length>1" class="filters">
            <button type="button" :aria-pressed="!filter" @click="filter=''">{{ t('termAudit.all') }}</button>
            <button v-for="[kind,n] in groups" :key="kind" type="button" :aria-pressed="filter===kind" @click="filter=kind">
              {{ t('termAudit.'+kind) }} · {{ n }}
            </button>
          </div>
          <template v-if="focus">
            <button type="button" class="follow" @click="focus=''">{{ t('termAudit.exitGroup') }}</button>
            <details v-if="references.length">
              <summary>{{ t('termAudit.readOnlyGroup',{n:references.length}) }}</summary>
              <button v-for="{hit,key,status} in references" :key="key" type="button" class="quote"
                :disabled="disabled" @click="emit('open',hit)">
                <small>{{ t('termAudit.'+status) }} · {{ hit.display_path }} · {{ hit.line }}:{{ hit.column }}</small>
                {{ hit.before }}<mark>{{ hit.matched }}</mark>{{ hit.after }}
              </button>
            </details>
          </template>
          <details>
            <summary>{{ t('termAudit.basis') }}</summary>
            <p>{{ t('termAudit.evidence') }} {{ t('termAudit.movement') }}</p>
          </details>
        </template>
        <button v-if="shown.length" type="button" class="follow" :disabled="disabled" @click="emit('follow',shown.map(row=>row.hit))">
          {{ t('termAudit.follow',{n:shown.length}) }}
        </button>
        <article v-for="{hit,key} in shown" :key="key">
          <button type="button" class="quote" :disabled="disabled" @click="emit('open',hit)">
            <small><b>{{ t('termAudit.'+(hit.comparison ?? 'unchecked')) }}</b>　{{ hit.display_path }} · {{ hit.line }}:{{ hit.column }}</small>
            <small v-if="hit.previous_chapter">{{ t('termAudit.source',{path:hit.previous_chapter}) }}</small>
            {{ hit.before }}<mark>{{ hit.matched }}</mark>{{ hit.after }}
          </button>
          <div v-if="hit.sentence_key && (report.counts.get(hit.sentence_key)??0)>1" class="filters">
            <button v-if="!focus" type="button" @click="focus=hit.sentence_key;filter=''">
              {{ t('termAudit.compareGroup',{n:report.counts.get(hit.sentence_key)}) }}
            </button>
            <button type="button" :disabled="disabled" @click="emit('follow',[hit])">{{ t('termAudit.onlyHere') }}</button>
          </div>
        </article>
        <button v-if="visible.length>limit" type="button" @click="limit+=30">{{ t('terms.show') }}</button>
      </template>
    </template>
  </details>
</template>

<script setup lang="ts">
import {computed,ref,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {readingMarks} from '@/services/revealStudy';
import {recheckTerms,type TermReview} from '@/services/termSheet';
import type {NovelHit,NovelPage} from '@/services/novelSearch';

const props=defineProps<{sheet:TermReview['sheet'];pages:NovelPage[];paths:string[];disabled:boolean}>();
const emit=defineEmits<{scan:[more:boolean];open:[hit:NovelHit];follow:[hits:NovelHit[]]}>();
const {t}=useI18n();
const edges=['from','to'] as const;
const bounds=ref({from:'',to:''});
const limit=ref(30);
const more=computed(()=>props.pages.at(-1)?.next_cursor);
const found=computed(()=>readingMarks(props.pages,props.paths));
const report=computed(()=>recheckTerms(props.sheet,found.value.marks));
const unresolved=computed(()=>new Set(report.value.unverified.map(mark=>mark.path)));
const pending=computed(()=>{
  const {rows}=report.value;
  if (!rows.length && !bounds.value.from && !bounds.value.to) return [];
  const start=bounds.value.from ? rows.findIndex(row=>row.key===bounds.value.from) : 0;
  const end=bounds.value.to ? rows.findIndex(row=>row.key===bounds.value.to) : rows.length-1;
  if (start<0 || end<start) return null;
  return rows.slice(start,end+1).filter(row=>row.status==='unchecked');
});
const filter=ref('');
const groups=computed(()=>{
  const totals=new Map<string,number>();
  for (const {hit} of pending.value??[]) {
    const kind=hit.comparison??'unchecked';
    totals.set(kind,(totals.get(kind)??0)+1);
  }
  return [...totals.entries()];
});
const focus=ref('');
const visible=computed(()=>(pending.value??[]).filter(({hit})=>focus.value
  ? hit.sentence_key===focus.value
  : !filter.value || (hit.comparison??'unchecked')===filter.value));
const references=computed(()=>{
  const eligible=new Set(visible.value.map(row=>row.key));
  return report.value.rows.filter(row=>row.hit.sentence_key===focus.value && !eligible.has(row.key));
});
watch([()=>bounds.value.from,()=>bounds.value.to,()=>props.sheet.id,()=>props.pages[0]],()=>{focus.value='';});
const shown=computed(()=>visible.value.slice(0,limit.value));
watch(()=>props.sheet.id,()=>{bounds.value={from:'',to:''};filter.value='';});
watch(groups,items=>{if (items.length<2 || !items.some(([key])=>key===filter.value)) filter.value='';});
watch(visible,()=>{limit.value=30;});
</script>

<style scoped>
.audit {margin-block:14px;padding-block:10px;border-block:1px dashed var(--spark-revision-rule);line-height:1.65}
.audit details {margin-block:7px;font-size:14px}
.filters {display:flex;gap:4px;flex-wrap:wrap;margin-block:8px;font-size:14px}
.filters [aria-pressed=true] {background:var(--action-paper);box-shadow:inset 0 -1px var(--spark-revision-mark)}
.quote {border-bottom:1px solid var(--spark-revision-rule)}
.quote b {color:var(--spark-revision-mark);font-weight:500}
.follow {background:var(--action-paper);color:var(--action-ink);border:1px solid var(--action-edge);margin-block:6px}
button,summary {cursor:pointer;color:var(--spark-revision-mark)}
button,select {background:transparent;border:0;border-radius:6px;font:inherit;padding:7px;max-width:100%}
button:disabled {opacity:.5;cursor:default}
button:enabled:hover,mark {background:var(--spark-revision-wash);color:var(--spark-revision-mark)}
label {display:grid;grid-template-columns:auto minmax(0,1fr);align-items:center;gap:8px;margin-block:6px}
select {color:inherit;background:var(--spark-revision-paper);border:1px solid var(--spark-revision-rule)}
.quote {display:block;width:100%;text-align:start;white-space:pre-wrap;overflow-wrap:anywhere;color:inherit}
p,small {display:block;font-size:14px;color:var(--spark-text-muted);margin-block:5px}
</style>
