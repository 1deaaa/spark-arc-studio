<template>
  <section>
    <LocalLineLink :request="request" :disabled="pool.length>=limit" @candidate="receive" />
    <details>
      <slot><summary>{{ t('rolePlay.exchange') }}</summary></slot>
    <label><input type="checkbox" v-model="manual" />{{ t('rolePlay.plain') }}</label>
    <textarea v-model="raw" rows="2" :maxlength="manual?512:131072"
      :placeholder="hint" :aria-label="hint" />
    <small v-if="raw && !candidate" role="alert">{{ t(manual?'rolePlay.oneLine':'rolePlay.mismatch') }}</small>
    <small v-else-if="duplicate" role="status">{{ t('rolePlay.duplicate') }}</small>
    <div class="actions">
      <button v-if="candidate && !duplicate" type="button" @click="emit('adopt',candidate)">{{ t('rolePlay.adopt') }}</button>
      <button type="button" :disabled="!candidate || duplicate || pool.length>=limit" @click="add">
        {{ t('rolePlay.collect',{n:pool.length,max:limit}) }}
      </button>
    </div>
    </details>
    <div class="actions">
      <button v-if="pool.length" type="button" @click="open">{{ t('blindRead.open') }}</button>
      <button v-if="pool.length" type="button" @click="clear">{{ t('rolePlay.clear') }}</button>
    </div>
    <dialog ref="modal" :aria-label="t('blindRead.open')">
      <header>
        <strong>{{ t('blindRead.voice') }}</strong>
        <button type="button" @click="modal?.close()">{{ t('blindRead.close') }}</button>
      </header>
      <p v-for="(line,i) in lines.slice(0,index)" :key="i"><b>{{ line.speaker }}</b>　{{ line.text }}</p>
      <strong>{{ lines[index]?.speaker }}</strong>
      <button type="button" class="option" v-for="(item,i) in options" :key="i"
        :aria-pressed="pick===i" @click="pick=i">
        <b>{{ String.fromCharCode(65+i) }}</b>
        <span>{{ item.text }}<small v-if="revealed">{{ item.source }}</small></span>
      </button>
      <p v-for="(line,i) in lines.slice(index+1)" :key="i"><b>{{ line.speaker }}</b>　{{ line.text }}</p>
      <button v-if="!revealed" type="button" :disabled="pick<0" @click="revealed=true">{{ t('blindRead.reveal') }}</button>
      <button v-else type="button" @click="choose">{{ t(options[pick]?.original?'rolePlay.retain':'rolePlay.adopt') }}</button>
    </dialog>
  </section>
</template>

<script setup lang="ts">
import {computed,ref,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {type SpokenLine,lineCandidate} from '@/services/roleRehearsal';
import LocalLineLink from './LocalLineLink.vue';
import {shuffled} from '@/utils/shuffled';

const props=defineProps<{request:string;lines:SpokenLine[];index:number}>();
const emit=defineEmits<{adopt:[text:string]}>();
const {t}=useI18n();
const limit=5;
const modal=ref<HTMLDialogElement>();
const manual=ref(false);
const raw=ref('');
const hint=computed(()=>t(manual.value?'rolePlay.alternative':'rolePlay.paste'));
const candidate=computed(()=>{
  if (!manual.value) return lineCandidate(raw.value,props.request);
  const text=raw.value.trim();
  return text.length<=512 && !/[\u0000-\u001f\u0085\u2028\u2029]/.test(text) ? text : '';
});
type Sample={text:string;source:string;original:boolean};
const pool=ref<Sample[]>([]);
const options=ref<Sample[]>([]);
const pick=ref(-1);
const revealed=ref(false);
const duplicate=computed(()=>!!candidate.value && (candidate.value===props.lines[props.index]?.text ||
  pool.value.some(item=>item.text===candidate.value)));
function receive(text:string){
  if (pool.value.length>=limit || text===props.lines[props.index]?.text || pool.value.some(row=>row.text===text)) return;
  pool.value.push({text,original:false,source:t('rolePlay.fromFile',{n:pool.value.length+1})});
}
function add(){
  if (!candidate.value || duplicate.value || pool.value.length>=limit) return;
  pool.value.push({text:candidate.value,original:false,
    source:t(manual.value?'rolePlay.fromText':'rolePlay.fromFile',{n:pool.value.length+1})});
  raw.value='';
}
function open(){
  options.value=shuffled([{text:props.lines[props.index].text,source:t('rolePlay.retain'),original:true},...pool.value]);
  pick.value=-1;
  revealed.value=false;
  modal.value?.showModal();
}
function choose(){
  const item=options.value[pick.value];
  modal.value?.close();
  if (item && !item.original) emit('adopt',item.text);
}
function clear(){
  if (modal.value?.open) modal.value.close();
  raw.value='';
  pool.value=[];
  options.value=[];
}
watch(manual,()=>{raw.value='';});
watch(()=>props.request,clear,{flush:'sync'});
</script>

<style scoped>
summary { cursor:pointer; color:var(--spark-revision-mark); padding:.5em 0; }
section { margin-top:.4em; overflow-wrap:anywhere; }
textarea { width:100%; box-sizing:border-box; font:inherit; color:inherit; background:var(--spark-revision-wash);
  padding:.45em; border:1px solid var(--spark-revision-rule); resize:vertical; }
label,.actions,header,.option { display:flex; gap:.6em; align-items:baseline; }
.actions { flex-wrap:wrap; }
header { justify-content:space-between; }
dialog { width:min(92vw,38em); box-sizing:border-box; max-height:88dvh; margin:auto; padding:clamp(14px,4vw,32px);
  color:var(--spark-text); font:inherit; background:var(--spark-revision-paper);
  border:1px solid var(--spark-revision-rule); border-radius:8px 20px 10px 16px; }
dialog::backdrop { background:color-mix(in srgb,var(--spark-stage-bg) 68%,transparent); }
button { cursor:pointer; font:inherit; color:var(--spark-revision-mark); border:0; background:transparent; padding:.5em 0; }
button:disabled { opacity:.5; cursor:default; }
.option { text-align:start; width:100%; padding:.7em; color:inherit; border-bottom:1px dashed var(--spark-revision-rule); }
.option:hover,.option[aria-pressed=true] { background:var(--action-paper); box-shadow:inset 2px 0 var(--action-edge); }
small,p { display:block; color:var(--spark-text-muted); }
b { color:var(--spark-revision-mark); }
</style>
