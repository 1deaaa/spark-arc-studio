<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import type { ReaderCopy } from '@/services/readingLetter';
import { readingSteps } from '@/services/readingRoutes';

const props = defineProps<{copy: ReaderCopy}>();
const { t } = useI18n();
const proofBox = ref<HTMLDivElement>();
const proofIndex = ref(0);
watch(() => props.copy, () => {
  proofIndex.value = 0;
  if (proofBox.value) proofBox.value.scrollTop = 0;
}, { flush: 'sync' });
const proofSteps = computed(() => readingSteps(props.copy,proofIndex.value));
</script>

<template>
  <label v-if="proofSteps.length">
    {{ t('sequenceMail.follow') }}
    <select v-model="proofIndex" @change="proofBox?.scrollTo(0,0)">
      <option v-for="(route,i) in copy.branches" :key="route.label" :value="i">{{ i+1 }} · {{ route.label }}</option>
    </select>
  </label>
  <div class="proof" ref="proofBox">
    <p v-for="(text,i) in copy.lead" :key="'lead'+i">{{ text }}</p>
    <p v-for="(text,i) in copy.lines" :key="i">{{ text }}</p>
    <section v-for="(step,i) in proofSteps" :key="i">
      <small>{{ t(step.options.length===1?'sequenceMail.fixed':'sequenceMail.fork',{n:i+1}) }}</small>
      <div class="row">
        <button v-for="option in step.options" :key="option.label" type="button"
          :aria-pressed="option.label===step.label" :disabled="option.label===step.label"
          @click="proofIndex=option.index">{{ option.label }}</button>
      </div>
      <p v-for="(text,j) in step.lines" :key="j">{{ text }}</p>
    </section>
    <section v-for="fork in proofSteps.length ? [] : copy.branches" :key="fork.label">
      <strong>{{ fork.label }}</strong>
      <p v-for="(text,i) in fork.lines" :key="i">{{ text }}</p>
      <small v-for="(change,i) in fork.changes" :key="i">{{ change.item }} {{ change.delta>0 ? '+' : '' }}{{ change.delta }}　</small>
    </section>
  </div>
</template>

<style scoped>
label { display:grid; gap:5px; min-width:0; }
select,button { font:inherit; color:inherit; min-width:0; max-width:100%; padding:6px 9px; border:1px solid var(--spark-revision-rule); border-radius:6px; background:var(--spark-revision-paper); }
.row { display:flex; align-items:center; gap:8px; flex-wrap:wrap; }
button:enabled { cursor:pointer; }
.proof {max-height:35dvh;overflow:auto;overflow-wrap:anywhere;line-height:1.75;padding:0 12px}
.proof p {margin:6px 0;white-space:pre-wrap}
.proof section {border-inline-start:2px solid var(--spark-revision-rule);padding-inline-start:12px;margin-block:12px}
.proof button[aria-pressed="true"] {opacity:1;color:var(--spark-revision-mark);text-decoration:underline;text-underline-offset:5px}
.proof button {white-space:normal;text-align:start;max-width:100%}
.proof strong {color:var(--spark-revision-mark)}
</style>
