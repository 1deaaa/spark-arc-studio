<template>
  <details v-if="impacts.length" class="impacts">
    <summary>{{ t(trial?'lineImpact.planned':'lineImpact.title',{n:impacts.length}) }}</summary>
    <small>{{ t('lineImpact.hint') }}</small>
    <article v-for="row in impacts" :key="row.id">
      <del v-if="trial">{{ original[row.id] }}</del>
      <b>{{ saved || trial ? row.index+1 : row.id+1 }} · {{ row.quote }}</b>
      <small v-if="row.locked">{{ t('frameLock.fixed') }}</small>
      <small v-if="row.assigned.length">{{ t('lineImpact.direct',{names:row.assigned.map(k=>t('shots.'+k)).join(' · ')}) }}</small>
      <small v-if="row.covered">{{ t('lineImpact.covered') }}</small>
      <small v-if="row.inherited.length">{{ t('lineImpact.inherit',{names:row.inherited.map(k=>t('shots.'+k)).join(' · ')}) }}</small>
      <small v-if="row.review">{{ t('shots.review') }}</small>
      <small v-if="row.languages.length">{{ t('lineImpact.record',{names:row.languages.join(' · ')}) }}</small>
      <button v-if="trial" type="button" :disabled="disabled" @click="emit('seek',row.index)">{{ t('lineImpact.seek') }}</button>
      <div v-if="saved">
        <button type="button" v-if="row.review || row.locked || row.inherited.length" :disabled="disabled"
          @click="emit('visit',row.index)">{{ t('shots.title') }}</button>
        <button type="button" v-for="lang in row.languages" :key="lang" :disabled="disabled"
          @click="emit('visit',row.index,lang)">{{ t('recording.title') }} · {{ lang }}</button>
      </div>
    </article>
  </details>
</template>

<script setup lang="ts">
import {computed} from 'vue';
import {useI18n} from 'vue-i18n';
import type {SavedExcerpt} from '@/services/excerptDrafts';
import {lineImpacts} from '@/services/recordingSheet';

const props=defineProps<{item:SavedExcerpt;text:string;targets:number[];trial?:boolean;saved?:boolean;disabled?:boolean}>();
const emit=defineEmits<{seek:[index:number];visit:[index:number,language?:string]}>();
const {t}=useI18n();
const original=computed(()=>props.item.text.split(/\r?\n/));
const impacts=computed(()=>lineImpacts(props.item,props.text,new Set(props.targets)));
</script>

<style scoped>
.impacts {padding:10px 14px;margin:8px 0;background:linear-gradient(110deg,var(--spark-revision-wash),transparent);line-height:1.7;overflow-wrap:anywhere}
summary,button {color:var(--spark-revision-mark);cursor:pointer}
article {padding-block:8px;border-top:1px solid var(--spark-revision-rule)}
del {color:var(--spark-revision-cut);font-size:14px}
small,b {display:block;font-size:14px}
button {background:none;border:none;font:inherit;padding:7px 12px 7px 0}
button:hover {text-decoration:underline;text-underline-offset:4px}
button:disabled {opacity:.5}
</style>
