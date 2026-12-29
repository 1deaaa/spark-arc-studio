<template>
  <details class="shift">
    <summary>{{ t('witness.afterReading') }}</summary>
    <button v-for="part in shifts" :key="part.first" type="button" class="part"
      :aria-pressed="part===selected" @click="point=part.first">
      <b>{{ part.first+1 }}<template v-if="part.first!==part.last">–{{ part.last+1 }}</template></b>
      <span>{{ t('witness.'+part.original) }} → <strong>{{ t('witness.'+part.revised) }}</strong></span>
    </button>
    <template v-if="selected && hit">
      <label v-if="selected.last>selected.first">
        {{ t('witness.scan',{n:point+1}) }}
        <input v-model.number="point" type="range" :min="selected.first" :max="selected.last" />
      </label>
      <button type="button" class="quote" :disabled="disabled" @click="emit('open',hit)">
        <small><BookOpen :size="14"/> {{ point+1 }} · {{ hit.display_path }} · {{ t('reviewDesk.location',hit) }}</small>
        <span>{{ hit.before }}<mark>{{ hit.matched }}</mark>{{ hit.after }}</span>
      </button>
    </template>
  </details>
</template>

<script setup lang="ts">
import {computed,ref,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {BookOpen} from '@lucide/vue';
import {knowledgeShifts,type ReadingMark} from '@/services/revealStudy';
import type {NovelHit} from '@/services/novelSearch';

const {t}=useI18n();
const props=defineProps<{marks:ReadingMark[];from:number;to:number;at:number;disabled:boolean}>();
const emit=defineEmits<{open:[hit:NovelHit]}>();
const shifts=computed(()=>knowledgeShifts(props.from,props.to,props.at));
const point=ref(0);
watch([shifts,()=>props.marks],()=>{point.value=shifts.value[0]?.first ?? 0;},{immediate:true});
const selected=computed(()=>shifts.value.find(part=>part.first<=point.value && point.value<=part.last));
const hit=computed(()=>props.marks[point.value]?.hit);
</script>

<style scoped>
.shift {font-size:.93em;overflow-wrap:anywhere;min-width:0}
summary {color:var(--spark-revision-mark);cursor:pointer;padding-block:5px}
button {font:inherit;cursor:pointer;text-align:start;color:inherit;width:100%;border:0;background:transparent;padding:8px}
.part {display:grid;grid-template-columns:auto 1fr;align-items:center;gap:10px;border-inline-start:2px solid var(--spark-revision-rule)}
.part[aria-pressed=true] {border-color:var(--spark-revision-mark);background:linear-gradient(105deg,var(--spark-revision-wash),transparent)}
strong,b,mark {color:var(--spark-revision-mark)}
label,small {display:flex;align-items:center;gap:6px;flex-wrap:wrap;color:var(--spark-text-muted)}
input {flex:1;min-width:5em;height:28px;accent-color:var(--spark-revision-mark)}
.quote {line-height:1.75;white-space:pre-wrap}
mark,button:enabled:hover {background:var(--spark-revision-wash)}
button:disabled {cursor:default}
</style>
