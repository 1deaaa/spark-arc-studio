<template>
  <section>
    <p v-if="firstSplit && !dirty" class="split">
      {{ t('paperPlay.split',{n:firstSplit.step+1}) }} · {{ points[firstSplit.point]?.prompt }}
    </p>
    <small v-else-if="!dirty">{{ t('paperPlay.same') }}</small>
    <details :open="!survey.config.signals?.length">
      <summary>{{ t('paperPlay.signals',{n:signals.length}) }}</summary>
      <p>{{ t('paperPlay.visible') }}</p>
      <article v-for="(point,i) in points" :key="point.address.join('.')">
        <strong>{{ i+1 }} · {{ point.prompt }}</strong>
        <div v-for="(option,k) in point.options" :key="k" class="option">
          <span>{{ k+1 }}　{{ option }}</span>
          <div class="tags">
            <button v-for="trait in optionTraits" :key="trait"
              :disabled="busy || (!lookup(point.address,k) && signals.length>=256)"
              :aria-pressed="lookup(point.address,k)?.traits.includes(trait) ?? false"
              @click="toggle(point.address,k,trait)">{{ t('paperPlay.'+trait) }}</button>
          </div>
        </div>
      </article>
      <button v-if="signals.length" :disabled="busy" @click="signals=[]">{{ t('paperPlay.clear') }}</button>
    </details>
    <button v-if="dirty" class="rerun" :disabled="busy" @click="emit('run')">{{ t('paperPlay.rerun') }}</button>
  </section>
</template>
<script setup lang="ts">
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
import { optionTraits,type ChoiceSignal,type Survey } from '@/services/routeKnowledge';
const props=defineProps<{survey:Survey;busy:boolean;dirty:boolean}>();
const emit=defineEmits<{run:[]}>();
const signals=defineModel<ChoiceSignal[]>({required:true});
const {t}=useI18n();
const points=computed(()=>props.survey.junctions ?? []);
const byOption=computed(()=>new Map(signals.value.map(row=>[[...row.address,row.option].join('.'),row])));
function lookup(address:number[],option:number) {
  return byOption.value.get([...address,option].join('.'));
}
function toggle(address:number[],option:number,trait:ChoiceSignal['traits'][number]) {
  const old=lookup(address,option);
  const traits=new Set(old?.traits);
  if (traits.has(trait)) traits.delete(trait);
  else traits.add(trait);
  const next=signals.value.filter(row=>row!==old);
  if (traits.size) next.push({address,option,traits:[...traits]});
  signals.value=next;
}
const firstSplit=computed(()=>{
  const decisions=props.survey.trials.flatMap(trial=>trial.decisions ?? []).sort((a,b)=>a.step-b.step);
  const visited=new Map<number,number>();
  for (const decision of decisions) {
    const previous=visited.get(decision.point);
    if (previous!==undefined && previous!==decision.option) return decision;
    visited.set(decision.point,decision.option);
  }
});
</script>
<style scoped>
section { min-width:0; overflow-wrap:anywhere; line-height:1.65; }
small,p { color:var(--spark-text-muted); font-size:14px; }
summary { cursor:pointer; padding:7px 0; color:var(--spark-revision-mark); }
article,details { border-top:1px dashed var(--spark-revision-rule); padding:5px 0; }
.split,.rerun { color:var(--spark-revision-mark); padding:10px; background:linear-gradient(110deg,var(--spark-revision-wash),transparent); }
.option { margin:9px 0; }
.tags { display:flex; gap:8px; flex-wrap:wrap; }
button { font:inherit; padding:5px 8px; text-align:start; color:inherit; cursor:pointer; border-radius:6px; border:1px solid var(--spark-revision-rule); background:none; }
button[aria-pressed=true] { background:linear-gradient(115deg,var(--spark-revision-wash),transparent); border-color:var(--spark-revision-mark); color:var(--spark-revision-mark); }
button:disabled { opacity:.5; }
</style>
