<script setup lang="ts">
import { computed, onBeforeUnmount, shallowRef, watch, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { checkedCopy, type ReadingBatch } from '@/services/readingBatch';
import { prepareArchive, matchLetters } from '@/services/readingArchive';
import { ownedLetter, type LinkSnapshot } from '@/services/readingLinks';
import ReadingProof from './ReadingProof.vue';

const props = defineProps<{ id: string; current?: LinkSnapshot }>();
const { t } = useI18n();
const emit = defineEmits<{compare:[batch:ReadingBatch]}>();
const sent = shallowRef<Awaited<ReturnType<typeof ownedLetter>>>();
const failed = ref(false);
const file = ref<HTMLInputElement>();
const replies = shallowRef<ReadingBatch['replies']>([]);
const busy = ref(false);
const status = ref('');
let generation = 0;
onBeforeUnmount(() => { generation++; });
watch(() => props.id, async (id, _, cleanup) => {
  generation++;
  replies.value = [];
  busy.value = false;
  status.value = '';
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

async function archive(action: 'receive' | 'compare' | 'download') {
  const snapshot = sent.value;
  if (busy.value || !snapshot) return;
  const task = generation;
  const batch = {title:snapshot.title, question:snapshot.question, copy:snapshot.passage,
    version:snapshot.version, replies:replies.value};
  busy.value = true;
  status.value = '';
  try {
    if (action === 'receive') {
      const files = Array.from(file.value?.files ?? []);
      if (!files.length || !file.value) return;
      file.value.value = '';
      const result = await matchLetters(files, batch);
      if (generation !== task) return;
      replies.value = [...batch.replies, ...result.accepted];
      status.value = t('mailLink.matched', { count:result.accepted.length, different:result.different,
        duplicates:result.duplicates, invalid:result.invalid });
    } else {
      const checked = await prepareArchive(batch, action === 'download');
      if (action === 'compare' && task === generation) emit('compare', checked);
    }
  } catch (error) {
    if (task === generation) status.value = t(error instanceof Error && error.message === 'limit' ? 'letter.limit' : 'batch.invalid');
  } finally {
    if (task === generation) busy.value = false;
  }
}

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
    <details>
      <summary>{{ t('mailLink.keep') }} <b v-if="replies.length">· {{ t('letter.letters',{n:replies.length}) }}</b></summary>
      <small>{{ t('mailLink.private') }}</small>
      <div class="actions">
        <input ref="file" type="file" hidden multiple accept=".json,application/json" @change="archive('receive')" />
        <button type="button" :disabled="busy" @click="file?.click()">{{ t('letter.receive') }}</button>
        <button v-if="current" type="button" :disabled="busy" @click="archive('compare')">{{ t('mailLink.compare') }}</button>
        <button type="button" :disabled="busy" @click="archive('download')">{{ t('batch.save') }}</button>
      </div>
      <small role="status">{{ busy ? t('excerpt.loading') : status }}</small>
    </details>
  </section>
  <small v-else role="status">{{ t(failed ? 'mailLink.inspectFailed' : 'excerpt.loading') }}</small>
</template>

<style scoped>
.sent { display:grid; grid-template-columns:minmax(0,1fr); gap:6px; padding:12px;
  background:linear-gradient(115deg,var(--spark-revision-wash),transparent); }
p { margin:0; white-space:pre-wrap; }
strong,small { color:var(--spark-revision-mark); }
summary,button { cursor:pointer; }
.actions { display:flex; flex-wrap:wrap; gap:8px; margin-block:8px; }
button { color:inherit; font:inherit; border:1px solid var(--spark-revision-rule);
  border-radius:6px; padding:6px 9px; background:var(--spark-revision-paper); }
</style>
