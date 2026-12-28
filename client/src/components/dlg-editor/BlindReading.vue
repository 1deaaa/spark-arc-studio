<template>
  <UiButton v-if="samples.length" size="small" :disabled="disabled" @click="start">{{ t('blindRead.open') }}</UiButton>
  <UiModal v-model:show="visible" :mask-closable="false">
    <UiCard v-if="sample" class="reading" role="dialog" aria-modal="true" :title="t('blindRead.open')"
      closable @close="visible=false">
      <header>
        <strong>{{ name(sample.item) }}</strong>
        <span v-if="sample.location">{{ t('blindRead.line', { n: sample.location.line }) }}</span>
        <span>{{ index + 1 }} / {{ samples.length }}</span>
      </header>
      <p class="note">{{ t('blindRead.scope') }}</p>
      <div class="leaves" :key="index">
        <section v-for="(wording, i) in pair" :key="i">
          <b>{{ letters[i] }}</b>
          <small v-if="answer?.revealed">{{ source(i) }}</small>
          <p>{{ wording }}</p>
        </section>
      </div>
      <fieldset v-for="axis in axes" :key="axis" :disabled="answer?.revealed">
        <legend>{{ t('blindRead.' + axis) }}</legend>
        <button type="button" v-for="(label, i) in [...letters, t('blindRead.equal'), t('blindRead.unclear')]"
          :key="i" :aria-pressed="answer?.[axis] === i" @click="vote(axis, i)">{{ label }}</button>
      </fieldset>
      <div v-if="answer?.revealed" class="verdict" role="status">
        <strong>{{ t('blindRead.totals', totals) }}</strong>
        <p v-if="disagrees(answer)">{{ t('blindRead.disagree') }}</p>
        <button type="button" :disabled="disabled" @click="inspect">{{ t('blindRead.inspect') }}</button>
      </div>
      <footer>
        <button type="button" :disabled="!index" @click="index--">{{ t('blindRead.back') }}</button>
        <UiButton v-if="!answer?.revealed" secondary type="primary" :disabled="!ready" @click="reveal">
          {{ t('blindRead.reveal') }}
        </UiButton>
        <button v-if="index+1 < samples.length" type="button" @click="index++">{{ t('blindRead.next') }}</button>
        <button v-else type="button" @click="visible=false">{{ t('blindRead.close') }}</button>
      </footer>
    </UiCard>
  </UiModal>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiButton, UiCard, UiModal } from '@/components/controls';
import type { ChangeItem } from '@/services/changes';

const props = defineProps<{
  items: ChangeItem[];
  disabled: boolean;
  name: (item: ChangeItem) => string;
  label: (channel: ChangeItem['source']) => string;
}>();
const emit = defineEmits<{ inspect: [id: string] }>();
const { t } = useI18n();
const axes = ['voice', 'facts'] as const;
const letters = ['A', 'B'];
type Axis = typeof axes[number];
type Answer = Partial<Record<Axis, number>> & { revealed?: boolean };
const visible = ref(false);
const index = ref(0);
const answers = ref<Answer[]>([]);
const samples = computed(() => props.items.flatMap(item => item.proposal.edits.flatMap((edit, n) => {
  if (!edit.search.trim() || !edit.replacement.trim() || edit.search === edit.replacement) return [];
  return [{ item, edit, location: item.locations?.[n] }];
})));
const order = ref<boolean[]>([]);
const sample = computed(() => samples.value[index.value]);
const pair = computed(() => {
  const { search, replacement } = sample.value.edit;
  return order.value[index.value] ? [replacement, search] : [search, replacement];
});
const answer = computed(() => answers.value[index.value]);
const ready = computed(() => axes.every(key => answer.value?.[key] !== undefined));
function disagrees(row: Answer) {
  return row.voice !== undefined && row.facts !== undefined && row.voice < 2 && row.facts < 2 && row.voice !== row.facts;
}
const totals = computed(() => {
  const done = answers.value.filter(row => row?.revealed);
  return { n: done.length, split: done.filter(disagrees).length };
});
watch(samples, () => {
  // 翻页或刷新后，旧投票不能被归到另一份提案。
  visible.value = false;
  answers.value = [];
  order.value = [];
  index.value = 0;
});
function start() {
  if (!order.value.length) order.value = samples.value.map(() => Math.random() < 0.5);
  visible.value = true;
}
function vote(axis: Axis, value: number) {
  if (!answer.value?.revealed) answers.value[index.value] = { ...answer.value, [axis]: value };
}
function reveal() {
  if (ready.value) answers.value[index.value].revealed = true;
}
function source(i: number) {
  if (i === Number(order.value[index.value])) return t('reviewDesk.baseline');
  return t('reviewDesk.proposalCopy') + ' · ' + props.label(sample.value.item.source);
}
function inspect() {
  visible.value = false;
  emit('inspect', sample.value.item.request_id);
}
</script>

<style scoped>
.reading { width:min(54rem,calc(100vw - 24px)); max-height:90dvh; overflow:auto; overflow-wrap:anywhere; }
header,footer { display:flex; gap:.65rem; align-items:center; flex-wrap:wrap; }
header span:last-child { margin-inline-start:auto; font-variant-numeric:tabular-nums; }
.note,small,header span { color:var(--spark-text-muted); font-size:.9em; }
.leaves { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(17rem,100%),1fr)); gap:12px; }
section { padding:14px 18px; border-block:1px solid var(--spark-revision-rule);
  background:linear-gradient(128deg,var(--spark-revision-wash),transparent 70%); }
b { display:inline-block; min-width:2.25rem; font:italic 1.5em Georgia,serif; color:var(--spark-revision-mark); }
section p { line-height:1.95; white-space:pre-wrap; margin:.45rem 0; max-height:32dvh; overflow:auto; }
fieldset { border:none; padding:0; margin-block:.8rem; }
legend { margin-bottom:4px; }
button { color:inherit; cursor:pointer; font:inherit; background:transparent; border:1px solid var(--spark-revision-rule); padding:.45rem .8rem; border-radius:7px; }
fieldset button { margin:0 5px 5px 0; }
button[aria-pressed=true] { color:var(--spark-revision-mark); background:var(--spark-revision-wash); border-color:currentColor; }
button:disabled { cursor:default; }
button:disabled:not([aria-pressed=true]) { opacity:.55; }
.verdict { display:grid; justify-items:start; gap:7px; margin-block:10px; }
.verdict p { margin:0; }
footer { justify-content:space-between; padding-top:12px; border-top:1px dashed var(--spark-revision-rule); }
@media(prefers-reduced-motion:no-preference) {
  .leaves section, .verdict, small { animation:dry .26s ease-out; }
  @keyframes dry { from {opacity:.2; transform:translateY(3px)} }
}
</style>
