<template>
  <section class="rehearsal">
    <header><Drama :size="18"/>{{ t('rolePlay.open') }}</header>
    <p v-if="names.length<2">{{ t('rolePlay.need') }}</p>
    <template v-else>
      <p>{{ t('rolePlay.tip') }}</p>
      <div class="pair">
        <fieldset v-for="(seat,i) in seats" :key="i">
          <legend>{{ t(i?'rolePlay.answer':'rolePlay.first') }}</legend>
          <select :aria-label="t('rolePlay.role')" :value="seat.card.name" @change="choose(i,$event)">
            <option v-for="name in names" :key="name" :disabled="name===seats[1-i].card.name">{{ name }}</option>
          </select>
          <select :aria-label="t('rolePlay.belief')" v-model="seat.card">
            <option v-for="card in cards.filter(item=>item.name===seat.card.name)" :key="card.fact" :value="card">{{ card.fact }}</option>
          </select>
          <p>{{ seat.card.fact }}</p>
          <button type="button" @click="emit('seek',seat.card.step)">{{ t('rolePlay.source',{n:seat.card.step+1}) }}</button>
          <select :aria-label="t('rolePlay.goal')" v-model="seat.tactic">
            <option v-for="key in tactics" :key="key" :value="key">{{ t('rolePlay.'+key) }}</option>
          </select>
        </fieldset>
      </div>
      <button type="button" @click="seats.reverse()"><ArrowLeftRight :size="14"/>{{ t('rolePlay.swap') }}</button>
      <div aria-live="polite">
        <label v-for="(turn,i) in turns" :key="i">
          <input type="checkbox" v-model="picked" :value="i" />
          <span><b>{{ turn.speaker }}</b>　{{ turn.text }}</span>
        </label>
      </div>
      <details class="rewrite">
        <summary>{{ t('rolePlay.rewrite') }}</summary>
        <p>{{ t('rolePlay.scratch') }}</p>
        <select v-model="active" :aria-label="t('rolePlay.line')">
          <option v-for="(turn,i) in turns" :key="i" :value="i">{{ i+1 }} · {{ turn.speaker }}</option>
        </select>
        <label class="draft">
          {{ t('rolePlay.alternative') }}
          <textarea rows="3" maxlength="512" v-model="edits[active]" :placeholder="script[active]?.text"/>
        </label>
        <small v-if="invalid" role="alert">{{ t('rolePlay.oneLine') }}</small>
        <button v-if="edits[active]" type="button" @click="edits[active]=''">{{ t('rolePlay.restore') }}</button>
        <details>
          <summary>{{ t('rolePlay.agent') }}</summary>
          <p>{{ t('rolePlay.privacy') }}</p>
          <select v-model="tone" :aria-label="t('rolePlay.tone')">
            <option v-for="key in deliveries" :key="key" :value="key">{{ t('rolePlay.'+key) }}</option>
          </select>
          <textarea readonly rows="6" :value="request" :aria-label="t('rolePlay.agent')" @focus="selectRequest"/>
          <button type="button" :disabled="!request" @click="copyRequest">{{ t(sent?'components.mcpConnectCard.copied':'rolePlay.copyRequest') }}</button>
          <small v-if="requestManual">{{ t('handoffDesk.manual') }}</small>
          <details v-if="payload">
            <summary>{{ t('rolePlay.exchange') }}</summary>
            <p>{{ t('rolePlay.exchangeHint') }}</p>
            <button type="button" @click="saveBrief">{{ t('rolePlay.download') }}</button>
            <textarea v-model="response" rows="2" maxlength="131072" :placeholder="t('rolePlay.paste')"
              :aria-label="t('rolePlay.paste')" />
            <small v-if="response && !candidate" role="alert">{{ t('rolePlay.mismatch') }}</small>
            <template v-if="candidate">
              <p>{{ turns[active]?.text }}</p>
              <blockquote>{{ candidate }}</blockquote>
              <button type="button" @click="adopt">{{ t('rolePlay.adopt') }}</button>
            </template>
          </details>
        </details>
      </details>
      <button type="button" :disabled="!brief" @click="copy"><Copy :size="14"/>{{ t(copied?'components.mcpConnectCard.copied':'rolePlay.copy') }}</button>
      <textarea v-if="manual" readonly :value="brief" @focus="selectText" :aria-label="t('rolePlay.copy')" rows="4"/>
    </template>
  </section>
</template>

<script setup lang="ts">
import {computed,ref,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {Drama,Copy,ArrowLeftRight} from '@lucide/vue';
import {downloadBlob} from '@/utils/downloadBlob';
import {deliveries,lineCandidate,lineBrief,negotiate,tactics,type Role,type RoleCard} from '@/services/roleRehearsal';
import {useBriefCopy} from '@/composables/useBriefCopy';

const props=defineProps<{cards:RoleCard[]}>();
const emit=defineEmits<{seek:[step:number]}>();
const {t}=useI18n();
const names=computed(()=>[...new Set(props.cards.map(item=>item.name))]);
const seats=ref<Role[]>([]);
const picked=ref<number[]>([]);
watch(()=>props.cards,()=>{
  seats.value=names.value.slice(0,2).map((name,i)=>({
    card:props.cards.find(item=>item.name===name)!,tactic:i?'wait':'offer',
  }));
},{immediate:true});
function choose(i:number,event:Event) {
  const name=(event.target as HTMLSelectElement).value;
  const card=props.cards.find(item=>item.name===name);
  if (card && name!==seats.value[1-i].card.name) seats.value[i].card=card;
}
const script=computed(()=>seats.value.length<2?[]:negotiate(seats.value[0],seats.value[1]).map(turn=>({
  speaker:turn.speaker,text:t('rolePlay.'+turn.move,{fact:turn.fact??''}),
})));
const active=ref(0);
const edits=ref<string[]>([]);
const tone=ref<typeof deliveries[number]>('restrained');
watch(script,()=>{ active.value=0; edits.value=[]; picked.value=[]; });
const invalid=computed(()=>edits.value.some(value=>value && /[\r\n]/.test(value.trim())));
const turns=computed(()=>script.value.map((turn,i)=>({
  speaker:turn.speaker,text:edits.value[i]?.trim()||turn.text,
})));
const payload=computed(()=>invalid.value?'':lineBrief(turns.value,active.value,tone.value));
const request=computed(()=>payload.value ? t('rolePlay.task')+'\n'+payload.value : '');
const response=ref('');
const candidate=computed(()=>lineCandidate(response.value,payload.value));
watch(payload,()=>{response.value='';});
function saveBrief(){
  if (payload.value) downloadBlob(new Blob([payload.value],{type:'application/json'}),'line.json');
}
function adopt(){
  if (!candidate.value) return;
  edits.value[active.value]=candidate.value;
  response.value='';
}
const {copy:copyRequest,copied:sent,manual:requestManual,selectText:selectRequest}=useBriefCopy(request);
const brief=computed(()=>invalid.value?'':turns.value.filter((_,i)=>picked.value.includes(i))
  .map(turn=>'['+turn.speaker+']\n'+turn.text).join('\n'));
const {copy,copied,manual,selectText}=useBriefCopy(brief);
</script>

<style scoped>
.rehearsal { padding:.8em; background:linear-gradient(135deg,var(--spark-revision-wash),transparent); line-height:1.7; overflow-wrap:anywhere; }
.rewrite { margin:.7em 0; padding-inline-start:.6em; border-inline-start:1px dashed var(--spark-revision-rule); }
summary { cursor:pointer; }
blockquote { margin:.6em 0; padding:.65em 1em; color:var(--spark-text); background:var(--action-paper); border-inline-start:2px solid var(--spark-revision-mark); }
.draft { display:block; }
.rewrite textarea { display:block; box-sizing:border-box; margin:.4em 0; resize:vertical; }
header,button,b { color:var(--spark-revision-mark); }
header,button { display:flex; align-items:center; gap:.45em; }
button { padding:.35em 0; cursor:pointer; background:none; font:inherit; border:0; }
button:disabled { opacity:.5; cursor:default; }
.pair { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,13em),1fr)); gap:.7em; }
fieldset { min-width:0; border:1px dashed var(--spark-revision-rule); }
select,textarea { display:block; width:100%; font:inherit; color:inherit; background:var(--spark-revision-wash); padding:.3em; border:1px solid var(--spark-revision-rule); }
option { background:Canvas; color:CanvasText; }
label { display:flex; gap:.6em; align-items:baseline; padding:.55em 0; border-bottom:1px dashed var(--spark-revision-rule); cursor:pointer; }
p { margin:.4em 0; }
</style>
