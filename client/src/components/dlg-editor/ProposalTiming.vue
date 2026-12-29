<template>
  <details v-if="c && stops.length" class="timing" :open="!!model || undefined">
    <summary>{{ t('proposalTrial.before') }} · {{ stops[0] }}{{ stops.length>1?' …':'' }}</summary>
    <small>{{ t('proposalTrial.timingHint') }}</small>
    <div class="pair">
      <label>
        <strong>{{ t('consequence.immediate') }}</strong>
        <span>{{ stops.join(' · ') }}</span>
        <textarea rows="4" maxlength="2048" :value="outcome" @input="edit('outcome',$event)" />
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
  </details>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
import type { StageBranch } from '@/services/excerptScene';
import { questRule, questBlock } from '@/services/questRules';

export type TimingEdit = {outcome:string;text:string};
const props=defineProps<{branch:StageBranch}>();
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
  if(value.cost.trim()) reasons.push(t('inventoryTrial.before',{item:value.cost}));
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
