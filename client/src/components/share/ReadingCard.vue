<template>
  <details class="reading-card">
    <summary><BookMarked :size="15"/> {{ t('readingCard.title') }}</summary>
    <p>{{ t('readingCard.hint') }}</p>
    <label v-for="id in questions" :key="id">
      <input type="checkbox" v-model="selected" :value="id" :disabled="busy"/>
      <span>{{ t('readingCard.'+id) }}</span>
    </label>
    <p v-if="selected.length">{{ t('readingCard.evidence') }}</p>
    <div class="tools">
      <button class="apply" type="button" :disabled="busy || !changed || full" @click="apply">
        <PenLine :size="15"/>{{ t('readingCard.use') }}
      </button>
      <button type="button" :disabled="busy || !selected.length" @click="save">
        <Download :size="15"/>{{ t('readingCard.save') }}
      </button>
      <button type="button" :disabled="busy" @click="picker?.click()">
        <FolderOpen :size="15"/>{{ t('readingCard.load') }}
      </button>
      <input hidden ref="picker" type="file" accept=".json,application/json" @change="load"/>
    </div>
    <small v-if="status || full" role="status">{{ t('readingCard.'+(full?'full':status)) }}</small>
  </details>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { BookMarked, Download, FolderOpen, PenLine } from '@lucide/vue';
import { readCard, writeCard, questions, withQuestions, type ReadingQuestion } from '@/services/readingCard';
import { downloadBlob } from '@/utils/downloadBlob';

const props=defineProps<{limit?:number}>();
const text=defineModel<string>({required:true});
const {t}=useI18n();
const selected=ref<ReadingQuestion[]>([]);
const picker=ref<HTMLInputElement>();
const busy=ref(false);
const status=ref('');
const combined=computed(()=>withQuestions(text.value,selected.value,t));
const changed=computed(()=>combined.value!==text.value);
const full=computed(()=>changed.value && props.limit!==undefined && combined.value.length>props.limit);
watch([text,selected],()=>{status.value='';},{flush:'sync'});

async function apply() {
  if (!changed.value || full.value) return;
  const next=combined.value;
  text.value=next;
  await nextTick();
  if (text.value===next) status.value='added';
}
function save() {
  const blob=new Blob([writeCard(selected.value)],{type:'application/json'});
  downloadBlob(blob,'SparkArc.reading-card.json');
}
async function load() {
  const file=picker.value?.files?.[0];
  if (!file || !picker.value || busy.value) return;
  picker.value.value='';
  busy.value=true;
  try {
    if (file.size>2048) throw new Error('size');
    selected.value=readCard(JSON.parse(await file.text()));
    status.value='ready';
  } catch {
    status.value='bad';
  } finally {
    busy.value=false;
  }
}
</script>

<style scoped>
.reading-card {font:inherit;font-size:.93em;color:var(--spark-revision-ink);margin-block:8px;line-height:1.65}
summary,button {display:inline-flex;align-items:center;gap:6px;cursor:pointer;color:var(--spark-revision-mark)}
summary {list-style:none;padding:4px 0}
summary::-webkit-details-marker {display:none}
summary::after {content:'';height:6px;width:6px;border-right:1px solid;border-bottom:1px solid;transform:rotate(45deg);transition:transform .2s}
[open]>summary::after {transform:rotate(225deg)}
label {display:flex;gap:9px;padding:5px 8px;align-items:baseline;cursor:pointer}
label:has(:checked) {background:linear-gradient(105deg,var(--spark-revision-wash),transparent)}
input {accent-color:var(--spark-primary)}
button {font:inherit;border:0;border-radius:6px;padding:6px;background:none}
button:disabled {opacity:.55;cursor:default}
button.apply,button:enabled:hover {background:var(--action-paper,var(--spark-revision-wash));outline:1px solid var(--spark-revision-rule)}
.tools {display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}
p,small {margin:6px 0;color:var(--spark-text-muted);display:block}
@media(prefers-reduced-motion:reduce){summary::after{transition:none}}
</style>
