<template>
  <details class="pace-study" @toggle="toggle">
    <summary>{{ t('paceStudy.title') }} · {{ plan.points.length }}</summary>
    <p>{{ t('paceStudy.hint',{n:plan.fixed}) }}</p>
    <template v-if="plan.points.length">
      <div class="points">
        <section v-for="point in plan.points" :key="point.index">
          <label>
            <input type="checkbox" v-model="selected" :value="point.index"/>
            <span>{{ point.index+1 }} · {{ point.reasons.map(key=>t('paceStudy.'+key)).join(' · ') }}</span>
          </label>
          <button type="button" @click="emit('seek',point.index)">{{ point.text }}</button>
          <small>{{ seconds(point.base) }} → {{ seconds(point.ms) }} s</small>
        </section>
      </div>
      <p>{{ t('paceStudy.duration') }} · {{ seconds(plan.duration) }} → {{ seconds(total) }} s</p>
      <div class="controls">
        <button type="button" :disabled="!chosen.length" @click="play(false)"><Play :size="14"/>{{ t('paceStudy.before') }}</button>
        <button type="button" :disabled="!chosen.length" @click="play(true)"><Play :size="14"/>{{ t('paceStudy.after') }}</button>
        <button type="button" :disabled="!chosen.length" @click="emit('apply',chosen)">{{ t('paceStudy.apply',{n:chosen.length}) }}</button>
      </div>
    </template>
    <small v-else>{{ t('paceStudy.none') }}</small>
  </details>
</template>

<script setup lang="ts">
import {computed,ref,watch} from 'vue';
import {Play} from '@lucide/vue';
import {useI18n} from 'vue-i18n';
import type {PacePlan,PacePoint} from '@/services/rehearsalPace';

const props=defineProps<{plan:PacePlan}>();
const emit=defineEmits<{seek:[at:number]; preview:[at:number,points:PacePoint[]]; apply:[points:PacePoint[]]; stop:[]}>();
const {t,locale}=useI18n();
const selected=ref<number[]>([]);
const chosen=computed(()=>props.plan.points.filter(point=>selected.value.includes(point.index)));
const total=computed(()=>props.plan.duration+chosen.value.reduce((sum,item)=>sum+item.ms-item.base,0));
const seconds=(ms:number)=>(ms/1000).toLocaleString(locale.value,{maximumFractionDigits:2});
watch(()=>props.plan,plan=>{selected.value=plan.points.map(point=>point.index);},{immediate:true});
watch(selected,()=>emit('stop'));
function play(proposed:boolean) {
  const first=chosen.value[0];
  if (first) emit('preview',Math.max(0,first.index-1),proposed?chosen.value:[]);
}
function toggle(event:Event) {
  if (!(event.currentTarget as HTMLDetailsElement).open) emit('stop');
}
</script>

<style scoped>
.pace-study { padding:.6em; border-block:1px dashed var(--spark-revision-rule); line-height:1.6; }
summary,button { color:var(--spark-revision-mark); cursor:pointer; }
.points { max-height:14em; overflow:auto; }
section { padding:.4em .6em; margin-bottom:.3em; background:linear-gradient(110deg,var(--spark-revision-wash),transparent); }
label,.controls,button { display:flex; align-items:center; gap:.4em; }
.controls { flex-wrap:wrap; }
button { font:inherit; text-align:start; border:0; background:none; padding:.35em 0; overflow-wrap:anywhere; }
button:disabled { opacity:.5; cursor:default; }
section button { color:inherit; }
small { font-variant-numeric:tabular-nums; }
</style>
