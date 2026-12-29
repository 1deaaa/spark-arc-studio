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
      <div v-for="(turn,i) in turns" :key="i" class="line" :class="{selected:mode && active===i}">
        <label>
          <input type="checkbox" v-model="picked" :value="i" />
          <span><b>{{ turn.speaker }}</b>　{{ turn.text }}</span>
        </label>
        <div class="options">
          <button type="button" :aria-expanded="mode==='edit' && active===i" @click="show(i,'edit')">
            <PencilLine :size="14"/>{{ t('rolePlay.rewrite') }}
          </button>
          <button type="button" :aria-expanded="mode==='agent' && active===i" @click="show(i,'agent')">
            <Drama :size="14"/>{{ t('rolePlay.agent') }}
          </button>
        </div>
      </div>
      <section v-if="mode" class="rewrite">
        <header>
          <strong>{{ active+1 }} · {{ turns[active]?.speaker }}</strong>
          <button type="button" @click="mode=''">{{ t('playtest.close') }}</button>
        </header>
        <template v-if="mode==='edit'">
          <label class="draft">
            {{ t('rolePlay.alternative') }}
            <textarea rows="3" maxlength="512" v-model="edits[active]" :placeholder="script[active]?.text"/>
          </label>
          <small>{{ t('rolePlay.scratch') }}</small>
          <button v-if="edits[active]" type="button" @click="edits[active]=''">{{ t('rolePlay.restore') }}</button>
        </template>
        <button v-if="undo?.index===active && edits[active]===undo.after" type="button" @click="undoChoice">{{ t('rolePlay.undo') }}</button>
        <small v-if="invalid" role="alert">{{ t('rolePlay.oneLine') }}</small>
        <template v-else-if="mode==='agent'">
          <p>{{ t('rolePlay.privacy') }}</p>
          <details class="scope">
            <summary>{{ t('rolePlay.scope',{n:outgoing.length-1}) }}{{ aliases?' · A/B':'' }}</summary>
            <label v-for="(earlier,i) in turns.slice(0,active)" :key="i">
              <input type="checkbox" :checked="!omitted.includes(i)" @change="toggleEarlier(i)" />
              <span><b>{{ earlier.speaker }}</b>　{{ earlier.text }}</span>
            </label>
            <label><input type="checkbox" v-model="aliases" />{{ t('rolePlay.aliases') }}</label>
          </details>
          <div class="excerpt">
            <p v-for="(earlier,i) in outgoing.slice(0,-1)" :key="i"><b>{{ earlier.speaker }}</b>　{{ earlier.text }}</p>
            <strong>{{ outgoing.at(-1)?.speaker }}　{{ outgoing.at(-1)?.text }}</strong>
          </div>
          <div class="options">
            <button v-for="key in deliveries" :key="key" type="button" :aria-pressed="tone===key" @click="tone=key">
              {{ t('rolePlay.'+key) }}
            </button>
          </div>
          <button type="button" :disabled="!request" @click="copyRequest">{{ t(sent?'components.mcpConnectCard.copied':'rolePlay.copyRequest') }}</button>
          <LineAudition v-if="payload" :request="payload" :lines="turns" :index="active" @adopt="adopt">
            <summary>{{ t('rolePlay.exchange') }}</summary>
            <p>{{ t('rolePlay.exchangeHint') }}</p>
            <button type="button" @click="saveBrief">{{ t('rolePlay.download') }}</button>
          </LineAudition>
          <details :open="requestManual">
            <summary>{{ t('handoffDesk.preview') }}</summary>
            <small v-if="requestManual">{{ t('handoffDesk.manual') }}</small>
            <textarea readonly rows="6" :value="request" :aria-label="t('rolePlay.agent')" @focus="selectRequest"/>
          </details>
        </template>
      </section>
      <button type="button" :disabled="!brief" @click="copy"><Copy :size="14"/>{{ t(copied?'components.mcpConnectCard.copied':'rolePlay.copy') }}</button>
      <textarea v-if="manual" readonly :value="brief" @focus="selectText" :aria-label="t('rolePlay.copy')" rows="4"/>
    </template>
  </section>
</template>

<script setup lang="ts">
import {computed,ref,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {Drama,Copy,ArrowLeftRight,PencilLine} from '@lucide/vue';
import {downloadBlob} from '@/utils/downloadBlob';
import LineAudition from './LineAudition.vue';
import {deliveries,lineBrief,negotiate,tactics,type Role,type RoleCard} from '@/services/roleRehearsal';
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
const mode=ref<''|'edit'|'agent'>('');
function show(index:number, next:'edit'|'agent'){
  mode.value=active.value===index && mode.value===next?'':next;
  active.value=index;
}
const edits=ref<string[]>([]);
const tone=ref<typeof deliveries[number]>('restrained');
watch(script,()=>{ mode.value=''; active.value=0; edits.value=[]; picked.value=[]; });
const invalid=computed(()=>edits.value.some(value=>value && /[\r\n]/.test(value.trim())));
const turns=computed(()=>script.value.map((turn,i)=>({
  speaker:turn.speaker,text:edits.value[i]?.trim()||turn.text,
})));
const omitted=ref<number[]>([]);
const aliases=ref(false);
watch(script,()=>{ omitted.value=[]; });
function toggleEarlier(index:number) {
  omitted.value=omitted.value.includes(index)
    ? omitted.value.filter(i=>i!==index) : [...omitted.value,index];
}
// 预览和所有交接入口都使用同一组对白。代号不改动作者写入的台词。
const outgoing=computed(()=>turns.value.slice(0,active.value+1)
  .filter((_,i)=>i===active.value || !omitted.value.includes(i))
  .map(({speaker,text})=>({
    speaker:aliases.value ? (speaker===seats.value[0].card.name?'A':'B') : speaker,
    text,
  })));
const payload=computed(()=>invalid.value?'':lineBrief(outgoing.value,outgoing.value.length-1,tone.value));
const request=computed(()=>payload.value ? t('rolePlay.task')+'\n'+payload.value : '');
const undo=ref<{index:number;before:string;after:string}>();
watch(script,()=>{undo.value=undefined;});
function saveBrief(){
  if (payload.value) downloadBlob(new Blob([payload.value],{type:'application/json'}),'line.json');
}
function adopt(text:string){
  undo.value={index:active.value,before:edits.value[active.value]??'',after:text};
  edits.value[active.value]=text;
}
function undoChoice(){
  if (undo.value) edits.value[undo.value.index]=undo.value.before;
  undo.value=undefined;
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
.line { padding:.45em .65em; border-bottom:1px dashed var(--spark-revision-rule); }
.line.selected,.options button[aria-pressed=true],.options button[aria-expanded=true] { background:var(--action-paper); }
.line label { border:0; }
.options { display:flex; flex-wrap:wrap; gap:.4em; font-size:.9em; }
.options button { padding:.4em .6em; border-radius:.4em; }
.options button:hover,.options button[aria-pressed=true],.options button[aria-expanded=true] { box-shadow:inset 0 -1px var(--spark-revision-mark); }
.rewrite header { justify-content:space-between; }
.scope { margin-block:.5em; color:var(--spark-revision-mark); }
.scope label { color:var(--spark-text); }
.excerpt { padding:.6em; margin-block:.5em; background:var(--spark-revision-paper); }
.excerpt p { font-size:.9em; color:var(--spark-text-muted); }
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
