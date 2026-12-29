<template>
  <details class="letter" @toggle="toggle">
    <summary>{{ t('proposalTrial.letter') }}</summary>
    <template v-if="open">
      <p>{{ t('proposalTrial.scope') }}</p>
      <select v-model="index" :aria-label="t('excerpt.choice')">
        <option :value="-1" disabled>{{ t('proposalTrial.pick') }}</option>
        <option v-for="(branch,i) in branches" :key="i" :value="i">{{ branch.label }}</option>
      </select>
      <small v-if="failed" role="alert">{{ t('gameExport.secure') }}</small>
      <template v-if="brief">
        <button type="button" @click="copy">{{ t(copied?'components.mcpConnectCard.copied':'handoffDesk.copy') }}</button>
        <button type="button" :aria-expanded="expanded" @click="expanded=!expanded">{{ t('handoffDesk.preview') }}</button>
        <small v-if="manual" role="alert">{{ t('handoffDesk.manual') }}</small>
        <textarea v-if="expanded" :aria-label="t('handoffDesk.preview')" readonly rows="6" :value="brief" @focus="selectText" />
        <label>{{ t('proposalTrial.paste') }}
          <textarea v-model="raw" rows="3" maxlength="32769" />
        </label>
        <button type="button" :disabled="!raw.trim()" @click="emit('review',raw,index)">{{ t('proposalTrial.review') }}</button>
      </template>
    </template>
  </details>
</template>

<script setup lang="ts">
import {computed,ref,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {useBriefCopy} from '@/composables/useBriefCopy';
import {branchLetter} from '@/services/gameProposal';
import {gameBaseline} from '@/services/gameReport';
import type {StageBranch} from '@/services/excerptScene';

const props=defineProps<{arc:string;routes:readonly unknown[];branches:StageBranch[];intent:string}>();
const emit=defineEmits<{review:[raw:string,index:number]}>();
const {t}=useI18n();
const open=ref(false);
const index=ref(-1);
const raw=ref('');
const baseline=ref('');
const failed=ref(false);
const brief=computed(()=>baseline.value && props.branches[index.value]
  ? branchLetter(props.branches[index.value],baseline.value,props.intent,t('proposalTrial.request')+'\n'+t('proposalTrial.timingRequest'),props.routes):'');
const {copy,copied,manual,selectText,expanded}=useBriefCopy(brief);
function toggle(event:Event){
  open.value=(event.target as HTMLDetailsElement).open;
}
watch([()=>props.arc,()=>props.routes,()=>props.intent,()=>props.branches],()=>{
  index.value=-1;
  raw.value='';
},{deep:true,flush:'sync'});
watch(index,()=>{raw.value='';expanded.value=false;});
watch([open,index],async ([visible,at],_,cleanup)=>{
  baseline.value='';
  failed.value=false;
  if(!visible || at<0) return;
  let active=true;
  cleanup(()=>{active=false;});
  try {
    const hash=await gameBaseline(props.arc,props.routes,props.intent);
    if(active) baseline.value=hash;
  } catch {
    if(active) failed.value=true;
  }
},{flush:'sync'});
</script>

<style scoped>
.letter {min-width:0;border-block:1px solid var(--spark-revision-rule);padding-block:8px}
summary {color:var(--spark-revision-mark);cursor:pointer}
button,select,textarea {font:inherit;color:inherit;border:1px solid var(--spark-revision-rule);border-radius:8px;padding:7px;background:var(--spark-revision-paper);max-width:100%;box-sizing:border-box}
button,select {cursor:pointer;margin:6px 8px 6px 0}
button:disabled {cursor:default;opacity:.55}
label,textarea,small {display:block;margin-block:6px}
textarea {width:100%;resize:vertical}
</style>
