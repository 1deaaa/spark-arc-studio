<script setup lang="ts">
import { computed, shallowRef, watch, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { checkedCopy } from '@/services/readingBatch';
import { ownedLetter, type LinkSnapshot } from '@/services/readingLinks';
import ReadingProof from './ReadingProof.vue';

const props = defineProps<{ id: string; current?: LinkSnapshot }>();
const { t } = useI18n();
const sent = shallowRef<LinkSnapshot>();
const failed = ref(false);
watch(() => props.id, async (id, _, cleanup) => {
  const controller = new AbortController();
  cleanup(() => controller.abort());
  sent.value = undefined;
  failed.value = false;
  try {
    const value = await ownedLetter(id, controller.signal);
    if (!controller.signal.aborted) sent.value = { ...value, passage: checkedCopy(value.passage) };
  } catch {
    if (!controller.signal.aborted) failed.value = true;
  }
}, { immediate: true });

// 稿号只覆盖正文，题目与问题也要一起比较。换色不影响文字核对。
const same = computed(() => {
  const current = props.current;
  const published = sent.value;
  if (!current || !published) return false;
  return current.title === published.title && current.question === published.question
    && JSON.stringify(current.passage) === JSON.stringify(published.passage);
});
</script>

<template>
  <section v-if="sent" class="sent">
    <strong v-if="current" role="status">{{ t(same ? 'mailLink.same' : 'mailLink.changed') }}</strong>
    <p>{{ sent.question }}</p>
    <small>{{ t(sent.passage.branches[0]?.turns ? 'sequenceMail.scope' : 'letter.scope',
      { lines:sent.passage.lines.length, forks:sent.passage.branches.length }) }}</small>
    <small v-if="sent.passage.lead">{{ t('clueMail.attached',{n:sent.passage.lead.length}) }}</small>
    <small v-if="sent.passage.imprint">{{ t('studioTask.extras') }} · {{ sent.passage.imprint }}</small>
    <small v-if="sent.passage.speaker">{{ sent.passage.speaker }}</small>
    <small v-if="sent.passage.pause < sent.passage.lines.length">{{ t('mailLink.pause',{n:sent.passage.pause}) }}</small>
    <ReadingProof :copy="sent.passage" />
  </section>
  <small v-else role="status">{{ t(failed ? 'mailLink.inspectFailed' : 'excerpt.loading') }}</small>
</template>

<style scoped>
.sent { display:grid; grid-template-columns:minmax(0,1fr); gap:6px; padding:12px;
  background:linear-gradient(115deg,var(--spark-revision-wash),transparent); }
p { margin:0; white-space:pre-wrap; }
strong,small { color:var(--spark-revision-mark); }
</style>
