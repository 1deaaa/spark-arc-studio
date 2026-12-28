<script setup lang="ts">
import { computed, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Hourglass, Undo2 } from '@lucide/vue';
import { deferOutcome, excerptRows, type StageBranch } from '@/services/excerptScene';

const props = defineProps<{ branch: StageBranch }>();
const emit = defineEmits<{ change: [value: StageBranch] }>();
const { t } = useI18n();
const rows = computed(() => excerptRows(props.branch.outcome));
const start = ref<number>();
const event = ref('');
const previous = shallowRef<{before: StageBranch; after: string}>();
const preview = computed(() => start.value === undefined ? null
  : deferOutcome(props.branch, start.value, event.value));
const gate = computed(() => {
  const c = preview.value?.consequence;
  return c && (c.event.trim() || c.quest || c.owned);
});

watch(() => JSON.stringify(props.branch), value => {
  start.value = undefined;
  if (value !== previous.value?.after) previous.value = undefined;
});
function begin() {
  event.value = '';
  start.value = rows.value.length - 1;
}
function apply() {
  if (!preview.value || !gate.value) return;
  previous.value = {before: { ...props.branch, consequence:props.branch.consequence }, after: JSON.stringify(preview.value)};
  emit('change', preview.value);
}
function restore() {
  if (!previous.value || JSON.stringify(props.branch) !== previous.value.after) return;
  emit('change', previous.value.before);
  previous.value = undefined;
}
</script>

<template>
  <section v-if="rows.length > 1 || previous" class="timing">
    <div v-if="start === undefined" class="actions">
      <button v-if="rows.length>1" type="button" @click="begin">
        <Hourglass :size="15" />{{ t('consequence.defer') }}
      </button>
      <button v-if="previous" type="button" @click="restore"><Undo2 :size="15" />{{ t('consequence.undoMove') }}</button>
    </div>
    <template v-else>
      <label>{{ t('consequence.deferFrom') }}
        <select v-model="start">
          <option v-for="(row,i) in rows.slice(1)" :key="row.id" :value="i+1">{{ i+2 }} · {{ row.text.slice(0,42) }}</option>
        </select>
      </label>
      <div class="passage">
        <small>{{ t('consequence.immediate') }}</small>
        <p>{{ preview?.outcome ?? rows.slice(0,start).map(row=>row.text).join('\n') }}</p>
      </div>
      <strong v-if="branch.consequence?.event.trim()">{{ t('consequence.when',{event:branch.consequence.event}) }}</strong>
      <label v-else>{{ t('consequence.trigger') }}
        <input v-model="event" maxlength="48" :placeholder="t('consequence.eventSample')" />
      </label>
      <small v-if="branch.consequence?.owned || branch.consequence?.quest">{{ t('consequence.keepGate') }}</small>
      <div class="passage later" v-if="preview">
        <small>{{ t('consequence.after') }}</small>
        <p :key="start">{{ preview.consequence?.text }}</p>
      </div>
      <small v-else role="alert">{{ t('consequence.moveInvalid') }}</small>
      <small v-if="branch.lightMain">{{ t('consequence.light') }}</small>
      <div class="actions">
        <button type="button" :disabled="!gate" @click="apply">{{ t('consequence.applyMove') }}</button>
        <button type="button" @click="start=undefined">{{ t('common.cancel') }}</button>
      </div>
    </template>
  </section>
</template>

<style scoped>
.timing,label { display:grid; grid-template-columns:minmax(0,1fr); gap:8px; min-width:0; }
.actions,button { display:flex; flex-wrap:wrap; align-items:center; gap:6px; }
button,input,select { color:inherit; font:inherit; border:1px solid var(--spark-revision-rule);
  background:var(--spark-revision-paper); border-radius:6px; padding:7px; min-width:0; max-width:100%; }
button { cursor:pointer; border:none; color:var(--spark-revision-mark);
  background:linear-gradient(115deg,var(--spark-revision-wash),transparent); }
button:disabled { cursor:default; opacity:.5; }
.passage { padding-inline-start:12px; border-inline-start:2px dotted var(--spark-revision-rule); }
.later { border-color:var(--spark-revision-mark); }
small,strong { color:var(--spark-revision-mark); }
p { white-space:pre-wrap; overflow-wrap:anywhere; margin:4px 0; max-height:20dvh; overflow:auto; line-height:1.65; }
@media (prefers-reduced-motion:no-preference) {
  .later p { animation:reveal .25s ease-out; }
  @keyframes reveal { from { opacity:.2; transform:translateY(-3px); } }
}
</style>
