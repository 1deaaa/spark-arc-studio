<template>
  <details v-show="copy || played" class="reading" @toggle="toggle">
    <summary>{{ t('decision.title') }}</summary>
    <section v-if="played">
      <small>{{ t('decision.'+played.prediction.kind) }} · {{ played.label }}</small>
      <p>{{ played.prediction.reason }}</p>
      <div class="pair">
        <div><small>{{ t('decision.expected') }}</small><p>{{ played.prediction.expect || '—' }}</p></div>
        <div><small>{{ t('decision.actual') }}</small><p>{{ played.result }}</p></div>
      </div>
      <button type="button" @click="saveRecord">{{ t('decision.record') }}</button>
    </section>
    <template v-if="copy && expanded">
      <p>{{ t('decision.scope') }}</p>
      <label>{{ t('decision.context') }}
        <select v-model.number="count">
          <option v-for="n in [1,4,8,12]" :key="n" :value="n">{{ n }}</option>
        </select>
      </label>
      <details class="visible">
        <summary>{{ t('decision.preview',{n:copy.lines.length}) }}</summary>
        <p v-for="(row,i) in copy.lines" :key="i">{{ row }}</p>
        <ol><li v-for="(option,i) in copy.branches" :key="i">{{ option.label }}</li></ol>
      </details>
      <template v-if="version">
        <div class="actions">
          <button :aria-pressed="!agent" type="button" @click="agent=false">{{ t('decision.friend') }}</button>
          <button :aria-pressed="agent" type="button" @click="agent=true">{{ t('decision.agent') }}</button>
        </div>
        <template v-if="agent">
          <p>{{ t('decision.session') }}</p>
          <textarea readonly :value="brief" :aria-label="t('decision.preview',{n:copy.lines.length})" rows="4" />
          <button type="button" @click="share">{{ t('seriesSuggest.'+state) }}</button>
        </template>
        <div v-else class="actions">
          <button type="button" @click="letter">{{ t('decision.letter') }}</button>
          <button type="button" @click="picker?.click()">{{ t('decision.open') }}</button>
          <input ref="picker" type="file" hidden accept=".json" @change="load"/>
        </div>
        <textarea v-model="answer" :placeholder="t('decision.paste')" :aria-label="t('decision.paste')" rows="2" maxlength="16384"/>
        <small v-if="fileError || (answer.trim() && !prediction)" role="alert">{{ t('decision.invalid') }}</small>
        <section v-if="prediction">
          <small>{{ t('decision.'+prediction.kind) }} · {{ copy.branches[prediction.branch].label }}</small>
          <p>{{ prediction.reason }}</p>
          <p>{{ t('decision.expected') }} · {{ prediction.expect || '—' }}</p>
          <button type="button" :disabled="disabled" @click="follow">{{ t('decision.follow') }}</button>
        </section>
      </template>
      <small v-else-if="error" role="alert">{{ t('decision.error') }}</small>
    </template>
  </details>
</template>

<script setup lang="ts">
import {computed,ref,shallowRef,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {agentPrediction,decisionBrief,decisionCopy,type Prediction} from '@/services/decisionReading';
import {letterKeys,letterVersion,parseReply,printLetter,type ReaderCopy} from '@/services/readingLetter';
import type {GameTrial} from '@/services/gameTrial';
import {downloadBlob} from '@/utils/downloadBlob';

const props=defineProps<{trial:GameTrial; index:number; disabled:boolean; play:(choice:number)=>Promise<GameTrial|undefined>|undefined}>();
const {t,locale}=useI18n();
const count=ref(4);
const expanded=ref(false);
const answer=ref('');
const agent=ref(false);
const state=ref('copy');
const version=ref('');
const error=ref(false);
const fileError=ref(false);
const picker=ref<HTMLInputElement>();
const played=shallowRef<{copy:ReaderCopy; prediction:Prediction; label:string; version:string; result:string}|null>(null);
const copy=computed(()=>decisionCopy(props.trial,props.index,count.value));
const brief=computed(()=>copy.value && version.value ? decisionBrief(copy.value,version.value,t('decision.prompt')) : '');
const prediction=computed<Prediction|null>(()=>{
  if (!answer.value.trim() || !copy.value || !version.value) return null;
  try {
    if (agent.value) return agentPrediction(answer.value,version.value,copy.value);
    const reply=parseReply(answer.value,version.value,copy.value);
    if (reply.branch===null) return null;
    return {kind:'friend',branch:reply.branch,reason:reply.before,expect:reply.after};
  } catch {return null;}
});
function toggle(event:Event) {
  expanded.value=(event.currentTarget as HTMLDetailsElement).open;
}
watch(copy,()=>{
  version.value='';
  state.value='copy';
  answer.value='';
  error.value=false;
  fileError.value=false;
});
watch(agent,()=>{answer.value='';fileError.value=false;});
watch(answer,()=>{fileError.value=false;});
watch([copy,expanded],async ([data,open],_,cleanup)=>{
  if (!open || !data || version.value) return;
  let valid=true;
  cleanup(()=>{valid=false;});
  error.value=false;
  try {
    const digest=await letterVersion(data);
    if (valid) version.value=digest;
  } catch {if (valid) error.value=true;}
});
async function share() {
  try {await navigator.clipboard.writeText(brief.value); state.value='copied';}
  catch {state.value='manual';}
}
function letter() {
  if (!copy.value || !version.value) return;
  const words=Object.fromEntries(letterKeys.map(k=>[k,t('letter.'+k)])) as Record<typeof letterKeys[number],string>;
  words.predict=t('decision.why');
  words.reflection=t('decision.next');
  const color=getComputedStyle(document.body).getPropertyValue('--seed-primary').trim();
  const html=printLetter(copy.value,version.value,{title:t('decision.title'),question:t('decision.why'),
    locale:locale.value,words,color:/^#[0-9a-f]{6}$/i.test(color)?color:'#335d98'});
  downloadBlob(new Blob([html],{type:'text/html;charset=utf-8'}),'decision.html');
}
async function load() {
  const file=picker.value?.files?.[0];
  if (!file || !picker.value) return;
  picker.value.value='';
  const current=copy.value;
  answer.value='';
  fileError.value=false;
  try {
    if (file.size>65536) throw new Error('size');
    const raw=await file.text();
    if (current===copy.value && !agent.value) {
      if (!raw.trim() || raw.length>16384) throw new Error('size');
      answer.value=raw;
    }
  } catch {if(current===copy.value) fileError.value=true;}
}
async function follow() {
  const data=copy.value, guess=prediction.value, id=version.value;
  if (!data || !guess || props.disabled) return;
  const at=props.index+1;
  const result=await props.play(guess.branch);
  if (!result) return;
  const next=result.visits[at];
  const line=next && result.package.lines[next.at];
  played.value={copy:data,prediction:guess,label:data.branches[guess.branch].label,version:id,
    result:line ? [line.speaker,line.text].filter(Boolean).join(' · ') : t('gameTrial.'+result.status)};
}
function saveRecord() {
  if (!played.value) return;
  const data=JSON.stringify({format:'sparkarc.decision.v1',...played.value},null,2);
  downloadBlob(new Blob([data],{type:'application/json'}),'decision.json');
}
</script>

<style scoped>
.reading {border-block:1px dashed var(--spark-revision-rule);padding:10px 0;margin-block:10px;overflow-wrap:anywhere}
summary,button {cursor:pointer;color:var(--spark-revision-mark)}
section {padding:12px;margin-block:10px;background:linear-gradient(112deg,var(--spark-revision-wash),transparent)}
small,p {font-size:14px;line-height:1.65}
small {color:var(--spark-text-muted)}
.actions,.pair {display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}
.pair>div {flex:1 1 130px;min-width:0;border-top:1px solid var(--spark-revision-rule);padding-top:6px}
button,select,textarea {font:inherit;background:transparent;border:1px solid var(--spark-revision-rule);padding:6px 9px;border-radius:7px}
button:hover,button[aria-pressed=true] {background:linear-gradient(105deg,var(--spark-revision-wash),transparent);border-color:var(--spark-revision-mark)}
select,textarea {color:inherit;background:var(--spark-revision-paper)}
button:disabled {opacity:.5;cursor:default}
textarea {display:block;width:100%;box-sizing:border-box;resize:vertical;margin-block:10px}
.visible {margin-block:10px}
</style>
