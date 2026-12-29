<template>
  <small v-if="quotes.some(row=>row.reference)">{{ t('threads.fixedSeed') }}</small>
  <section v-if="quotes.some(row=>!row.reference)">
    <ReadingBrief :text="letter" :disabled="disabled"/>
    <details>
      <summary>{{ t('threads.receive') }}</summary>
      <textarea v-model="reply" rows="3" maxlength="65536" :disabled="disabled"
        :aria-label="t('threads.receive')" :placeholder="t('threads.paste')"/>
      <small v-if="reply.trim() && !suggestions.length" role="alert">{{ t('threads.invalid') }}</small>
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
    <div v-if="undo" role="status">
      <small>{{ t('threads.applied') }}</small>
      <UiButton size="small" :disabled="disabled" @click="restore">{{ t('threads.restore') }}</UiButton>
    </div>
  </section>
</template>

<script setup lang="ts">
import {computed,ref,shallowRef,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {UiButton} from '@/components/controls';
import ReadingBrief from './ReadingBrief.vue';
import {newRequestId} from '@/utils/requestId';
import {threadQuotes,threadSuggestions,type ReadingMark,type RevisionPlan} from '@/services/revealStudy';

const props=defineProps<{marks:ReadingMark[];choices:RevisionPlan;selected:string[];anchor:string;disabled:boolean}>();
const emit=defineEmits<{draft:[plan:RevisionPlan]}>();
const {t}=useI18n();
const reply=ref('');
const picked=ref<number[]>([]);
const quotes=computed(()=>threadQuotes(props.marks,props.choices,props.selected,props.anchor));
// 版本和原文位置仅用于本地识别同文异处，不带入外部委托。
const request=ref('');
watch(()=>JSON.stringify(quotes.value.map(row=>[props.marks[row.position-1].key,row])),()=>{
  request.value=quotes.value.length ? newRequestId() : '';
},{immediate:true});
const letter=computed(()=>[
  t('threads.request'),t('threads.replySpec'),
  JSON.stringify({request:request.value,passages:quotes.value},null,2),
  JSON.stringify({request:request.value,changes:[{position:quotes.value.find(row=>!row.reference)?.position,replacement:'',reason:''}]}),
].join('\n\n'));
const suggestions=computed(()=>{
  try {return threadSuggestions(reply.value,request.value,quotes.value);}
  catch {return [];}
});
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
  reply.value='';
  emit('draft',plan);
}
function restore(){
  if(props.disabled || !undo.value || undo.value.after!==JSON.stringify(props.choices)) return;
  emit('draft',undo.value.previous);
  undo.value=undefined;
}
</script>

<style scoped>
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
