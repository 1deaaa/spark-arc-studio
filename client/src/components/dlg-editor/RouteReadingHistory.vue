<template>
  <details ref="panel" @toggle="opened=!!panel?.open">
    <summary>{{ t('routeReplay.record') }} · {{ Math.min(index+1,history.length) }}</summary>
    <div v-if="opened" class="history">
      <input type="search" v-model="query" :aria-label="t('routeReplay.search')" :placeholder="t('routeReplay.search')"/>
      <label><input type="checkbox" v-model="forks"/> {{ t('routeReplay.forks') }}</label>
      <label v-if="index<history.length-1 || history[index]?.choice!==undefined">
        <input type="checkbox" v-model="later"/> {{ t('routeReplay.showLater') }}
      </label>
      <div class="entries">
        <button v-for="row in results.slice(0,limit)" :key="row.step" type="button"
          :aria-current="row.step===index?'step':undefined" @click="jump(row.step)">
          <small>{{ row.step+1 }} · {{ row.scene }} · {{ row.speaker }}
            <template v-if="row.visit>1"> · {{ t('fogHarbor.visit',{n:row.visit}) }}</template>
          </small>
          <span>{{ row.text }}</span>
          <em v-if="row.choice">↳ {{ row.choice }}</em>
        </button>
        <button v-if="results.length>limit" type="button" @click="limit+=32">{{ t('terms.show') }}</button>
        <small v-if="!results.length">{{ t('routeReplay.noResult') }}</small>
      </div>
    </div>
  </details>
</template>
<script setup lang="ts">
import {ref,computed,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {formatSpeakerMarker,type ArcScene} from '@/services/arcParser';
import type {inspectReplay} from '@/services/arcReplay';

const props=defineProps<{
  history:NonNullable<ReturnType<typeof inspectReplay>>['history'];
  scenes:ArcScene[];
  index:number;
}>();
const emit=defineEmits<{seek:[step:number]}>();
const {t}=useI18n();
const panel=ref<HTMLDetailsElement>();
const opened=ref(false);
const query=ref('');
const later=ref(false);
const forks=ref(false);
const limit=ref(32);
watch([query,later,forks],()=>{limit.value=32;});
watch([opened,()=>props.index,()=>props.history],()=>{
  later.value=false;
  limit.value=32;
  query.value='';
  forks.value=false;
});
const results=computed(()=>{
  const needle=query.value.trim().toLowerCase();
  const rows:{step:number;scene:string;speaker:string;text:string;choice?:string;visit:number}[]=[];
  // 回到分岔后不提前揭示旧选项。搜索范围和可见范围保持一致。
  const end=later.value?props.history.length-1:Math.min(props.index,props.history.length-1);
  for (let step=end;step>=0;step--) {
    const item=props.history[step];
    const {node,cursor}=item.position;
    if (forks.value && !node.opt?.length) continue;
    const speaker=formatSpeakerMarker(node.chr,node.speaker).slice(1,-1);
    const scene=props.scenes[cursor.scene].scene;
    const choice=later.value || step<props.index?item.choice:undefined;
    if (needle && ![speaker,scene,node.txt,choice].some(value=>value?.toLowerCase().includes(needle))) continue;
    rows.push({step,scene,speaker,text:node.txt,choice,visit:item.visit});
  }
  return rows;
});
function jump(step:number) {
  if (panel.value) panel.value.open=false;
  emit('seek',step);
}
</script>
<style scoped>
.history,.entries {display:grid;grid-template-columns:minmax(0,1fr);gap:6px}
.history {padding-block:8px}
.entries {max-height:34dvh;overflow:auto;overscroll-behavior:contain}
summary,label,button {cursor:pointer}
input,button {font:inherit;color:inherit;min-width:0}
input[type=search] {padding:7px 10px;border:1px solid var(--action-edge);background:var(--action-paper);border-radius:8px}
button {text-align:start;display:grid;padding:9px;border:0;background:transparent;border-bottom:1px dashed var(--action-edge)}
button:hover,button[aria-current] {background:linear-gradient(105deg,var(--spark-revision-wash),transparent)}
small {color:var(--spark-text-muted)}
em {color:var(--action-ink);font-style:normal}
</style>
