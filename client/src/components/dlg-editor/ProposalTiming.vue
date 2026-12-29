<template>
  <details v-if="c && (stops.length || model)" class="timing" :open="!!model || undefined">
    <summary>{{ t('proposalTrial.before') }} · {{ stops[0] ?? t('inventoryTrial.after') }}{{ stops.length>1?' …':'' }}</summary>
    <small>{{ t('proposalTrial.timingHint') }}</small>
    <div class="pair">
      <label>
        <strong>{{ t('consequence.immediate') }}</strong>
        <span>{{ stops.join(' · ') }}</span>
        <textarea ref="immediate" rows="4" maxlength="2048" :value="outcome" @input="edit('outcome',$event)" />
      </label>
      <label>
        <strong>{{ t('inventoryTrial.after') }}</strong>
        <span>{{ changes.join(' · ') }}</span>
        <textarea rows="4" maxlength="2048" :value="after" @input="edit('text',$event)" />
      </label>
    </div>
    <button type="button" :disabled="!outcome.trim() || moved.length>2048"
      @click="model={outcome:'',text:moved}">{{ t('proposalTrial.move') }}</button>
    <button v-if="model" type="button" @click="model=undefined">{{ t('proposalTrial.reset') }}</button>
    <small v-if="!outcome.trim() || !after.trim()" role="alert">{{ t('proposalTrial.fill') }}</small>
    <ConsequenceTrial v-if="draft && gates.length" :draft="draft" :index="index" :change="c"
      :event-only="gates.every(row=>row.stop==='event')" @revise="immediate?.focus()" />
  </details>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import ConsequenceTrial from './ConsequenceTrial.vue';
import type { CompiledExcerpt, StageBranch } from '@/services/excerptScene';
import { questRule, questBlock } from '@/services/questRules';

export type TimingEdit = {outcome:string;text:string};
const props=defineProps<{branch:StageBranch;draft?:CompiledExcerpt|null;index:number}>();
const immediate=ref<HTMLTextAreaElement>();
const gates=computed(()=>props.draft?.handoffRoutes.flatMap(row=>
  'stop' in row && row.choices[0]===props.branch.label.trim() ? [row] : []) ?? []);
const model=defineModel<TimingEdit>();
const {t}=useI18n();
const c=computed(()=>props.branch.consequence);
const outcome=computed(()=>model.value?.outcome ?? props.branch.outcome);
const after=computed(()=>model.value?.text ?? c.value?.text ?? '');
const moved=computed(()=>[outcome.value,after.value].filter(Boolean).join('\n'));
const stops=computed(()=>{
  const value=c.value;
  if(!value) return [];
  const reasons:string[]=[];
  const cost=value.cost.trim();
  if (cost && (value.owned || gates.value.some(route=>route.initial.some(item=>item.key===cost && item.value===0)))) {
    reasons.push(t('inventoryTrial.before',{item:cost}));
  }
  if(value.quest) {
    for(const issue of questRule(value.quest).blocked) {
      const problem=questBlock(value.quest,{[issue.key]:issue.value});
      if(problem) reasons.push(t('quest.blocked',{name:problem.name,state:t('quest.'+problem.state)}));
    }
  }
  if(value.event.trim()) reasons.push(t('quest.waiting',{event:value.event}));
  return reasons;
});
const changes=computed(()=>{
  const value=c.value;
  if(!value) return [];
  return [value.event,value.cost && '−1 '+value.cost,value.reward && '+1 '+value.reward,
    value.quest && t('quest.'+value.quest.step)+' '+value.quest.name].filter(Boolean);
});
function edit(key:keyof TimingEdit,event:Event) {
  const value=(event.target as HTMLTextAreaElement).value;
  model.value={outcome:outcome.value,text:after.value,[key]:value};
}
</script>

<style scoped>
.timing {margin-block:10px;line-height:1.6}
summary, strong {color:var(--spark-revision-mark)}
summary,button {cursor:pointer}
.pair {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:12px;margin-block:10px}
label {display:flex;flex-direction:column;min-width:0;gap:6px}
span,small {font-size:var(--spark-fs-sm)}
textarea,button {font:inherit;color:inherit;background:var(--spark-revision-paper);border:1px solid var(--spark-revision-rule);border-radius:8px;padding:7px}
textarea {margin-top:auto;resize:vertical}
button {margin:0 8px 6px 0}
button:disabled {opacity:.5;cursor:default}
[role=alert] {display:block;color:var(--spark-revision-cut)}
</style>
