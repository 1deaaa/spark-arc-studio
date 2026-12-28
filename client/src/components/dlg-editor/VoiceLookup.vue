<template>
  <details class="voices">
    <summary>{{ t('voices.title') }}</summary>
    <small>{{ t('voices.scope',{speaker:speaker || t('excerpt.narrator'),lang:language}) }}</small>
    <div class="query">
      <input v-model="term" maxlength="128" :aria-label="t('voices.term')" :placeholder="t('voices.term')"
        @keydown.enter.prevent="!$event.isComposing && lookup(0)" />
      <button type="button" @click="lookup(0)" :disabled="loading"><Search :size="15"/>{{ t('voices.find') }}</button>
    </div>
    <small v-if="loading" role="status">{{ t('excerpt.loading') }}</small>
    <small v-else-if="error" role="alert">{{ t('voices.failed') }}</small>
    <template v-else-if="guide">
      <small role="status">{{ t('voices.found',{n:guide.total,skip:guide.skipped}) }}</small>
      <div v-if="!chosen" class="results">
        <button v-for="ref in guide.references" type="button" :key="ref.key+ref.field" @click="pick(ref)">
          <small>{{ t('recording.'+ref.field) }} · {{ t('voices.times',{n:ref.count}) }}</small>
          <strong>{{ ref.value }}</strong>
          <span>“{{ ref.example }}”</span>
        </button>
        <div class="turn">
          <button v-if="previous.length" type="button" @click="lookup(previous.at(-1)!,true)">{{ t('novelSearch.previous') }}</button>
          <button v-if="guide.next_offset!==null" type="button" @click="lookup(guide.next_offset)">{{ t('novelSearch.more') }}</button>
        </div>
      </div>
      <div v-else class="plan">
        <strong>{{ t('recording.'+chosen.field) }} · {{ chosen.value }}</strong>
        <small>{{ t('voices.protect') }}</small>
        <small v-if="!term.trim() && chosen.field==='pronunciation'">{{ t('voices.one') }}</small>
        <small v-if="!targets.length">{{ t('voices.none') }}</small>
        <div class="targets">
          <label v-for="row in targets" :key="row.key">
            <input type="checkbox" :value="row.key" v-model="selected" />
            <span>{{ row.index+1 }} · {{ row.source }}</span>
          </label>
        </div>
        <div class="turn">
          <button type="button" @click="chosen=undefined">{{ t('excerpt.cancel') }}</button>
          <button v-if="targets.length" type="button" :disabled="!checked.length" @click="apply">
            {{ t('voices.stage',{n:checked.length}) }}
          </button>
        </div>
      </div>
    </template>
    <small v-if="applied" role="status">{{ t('voices.applied',{n:applied}) }}</small>
  </details>
</template>

<script setup lang="ts">
import {computed,ref,shallowRef,onBeforeUnmount,watch} from 'vue';
import {Search} from '@lucide/vue';
import {useI18n} from 'vue-i18n';
import {findVoices} from '@/services/excerptDrafts';
import {voiceTargets,type TakeFields,type VoiceReference,type VoiceGuide,type recordingRows} from '@/services/recordingSheet';

const props=defineProps<{
  project:string; language:string; current:number; rows:ReturnType<typeof recordingRows>;changes:Record<string,TakeFields>;
}>();
const emit=defineEmits<{apply:[ref:VoiceReference,indices:number[]]}>();
const {t}=useI18n();
const speaker=computed(()=>props.rows[props.current]?.speaker ?? '');
const term=ref('');
const guide=shallowRef<VoiceGuide>();
const chosen=shallowRef<VoiceReference>();
const previous=ref<number[]>([]);
const selected=ref<string[]>([]);
const targets=computed(()=>chosen.value ? voiceTargets(props.rows,props.changes,chosen.value,term.value,props.current) : []);
const checked=computed(()=>targets.value.filter(row=>selected.value.includes(row.key)));
const applied=ref(0);
const error=ref(false);
const loading=ref(false);
let controller:AbortController|undefined;
let offset=0;

watch([term,speaker],()=>{
  controller?.abort();
  guide.value=chosen.value=undefined;
  applied.value=0;
  error.value=loading.value=false;
});
watch(()=>props.current,()=>{chosen.value=undefined;});
onBeforeUnmount(()=>controller?.abort());

async function lookup(next:number,back=false) {
  controller?.abort();
  controller=new AbortController();
  const signal=controller.signal;
  error.value=false;
  loading.value=true;
  applied.value=0;
  chosen.value=undefined;
  try {
    const result=await findVoices(props.project,{language:props.language,speaker:speaker.value,term:term.value.trim(),offset:next},signal);
    if (signal.aborted) return;
    if (!next) previous.value=[];
    else if (back) previous.value.pop();
    else previous.value.push(offset);
    offset=next;
    guide.value=result;
  } catch {
    if (!signal.aborted) error.value=true;
  } finally {
    if (!signal.aborted) loading.value=false;
  }
}
function pick(ref:VoiceReference) {
  chosen.value=ref;
  applied.value=0;
  selected.value=targets.value.filter(row=>row.index===props.current).map(row=>row.key);
}
function apply() {
  if (!chosen.value || !checked.value.length) return;
  const indices=checked.value.map(row=>row.index);
  emit('apply',chosen.value,indices);
  applied.value=indices.length;
  chosen.value=undefined;
}
</script>

<style scoped>
.voices {padding-block:5px;line-height:1.6}
summary,button {color:var(--spark-revision-mark);cursor:pointer}
small {display:block;color:var(--spark-text-muted);font-size:.86em;margin:6px 0}
.query,.turn {display:flex;align-items:center;gap:7px;justify-content:space-between;flex-wrap:wrap}
.query input {flex:1 1 10em;min-width:0;border:1px solid var(--spark-revision-rule);border-radius:6px;
  padding:7px;background:var(--spark-revision-paper);color:inherit;font:inherit}
button {display:flex;align-items:center;gap:5px;border:0;background:linear-gradient(105deg,var(--spark-revision-wash),transparent);
  text-align:start;font:inherit;font-size:.94em;padding:7px 9px;border-radius:6px;overflow-wrap:anywhere}
button:disabled {opacity:.55;cursor:default}
.results,.targets {max-height:32dvh;overflow:auto}
.results>button {width:100%;display:grid;gap:2px;margin-block:6px}
.results small {margin:0}
.results span {color:var(--spark-revision-ink)}
.targets label {display:flex;align-items:baseline;gap:9px;padding-block:6px;cursor:pointer}
.targets input {accent-color:var(--spark-revision-mark)}
.plan {padding:8px 10px;border-inline-start:2px solid var(--spark-revision-rule)}
</style>
