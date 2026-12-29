<template>
  <section>
    <small>{{ t(cut ? 'storyTime.cursorScope' : 'storyTime.scope') }}</small>
    <p v-if="!scope" role="alert">{{ t('novelSearch.stale') }}</p>
    <p v-else-if="failed" role="alert">{{ t('notes.failed') }}</p>
    <ui-spin v-else-if="!checked" />
    <template v-else>
      <p v-if="checked.skipped">{{ t('threads.skipped', { count: checked.skipped }) }}</p>
      <p v-if="!evidence.length">{{ t('bookRhythm.empty') }}</p>
      <template v-else>
        <h3>{{ t('threads.pending') }} · {{ pending.length }}</h3>
        <small>{{ t('threads.scope') }}</small>
        <details v-if="pending.length" @toggle="toggleSelection">
          <summary>{{ t('threads.invite') }}</summary>
          <small>{{ t('threads.guide') }}</small>
          <ReadingBrief v-if="brief" :text="brief" :disabled="disabled" />
        </details>
        <article v-for="(hit,i) in pending.slice(0,limit)" :key="i" class="candidate">
          <input v-if="selecting" v-model="selected" type="checkbox" :value="i"
            :aria-label="t('threads.choose',{ n:i+1 })" />
          <button :disabled="disabled" @click="emit('open',hit)">
            <small>{{ hit.display_path }} · {{ t('reviewDesk.location',hit) }}</small>
            {{ hit.before }}<mark>{{ hit.matched }}</mark>{{ hit.after }}
          </button>
        </article>
        <button v-if="pending.length > limit" @click="limit += 8">{{ t('novelSearch.more') }}</button>
        <details v-if="pairs.length">
          <summary>{{ t('threads.pairs') }} · {{ pairs.length }}</summary>
          <article v-for="(pair,i) in pairs" :key="i">
            <button v-for="(hit,j) in pair" :key="j" :disabled="disabled" @click="emit('open',hit)">
              <small>{{ t(j ? 'storyTime.payoff' : 'notes.clue') }} · {{ hit.display_path }} · {{ t('reviewDesk.location',hit) }}</small>
              {{ hit.before }}<mark>{{ hit.matched }}</mark>{{ hit.after }}
            </button>
          </article>
        </details>
        <details>
          <summary>{{ t('storyTime.evidence') }} · {{ evidence.length }}</summary>
          <article v-for="(hit,i) in evidence" :key="i">
            <button :disabled="disabled" @click="emit('open',hit)">
              <small>{{ hit.display_path }} · {{ t('reviewDesk.location',hit) }}</small>
              {{ hit.before }}<mark>{{ hit.matched }}</mark>{{ hit.after }}
            </button>
          </article>
        </details>
      </template>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import ReadingBrief from './ReadingBrief.vue';
import { UiSpin } from '@/components/controls';
import { useFileStore } from '../stores/fileStore';
import { getUserId } from '@/services/apiClient';
import { verifyNotes, type CheckedNotes } from '@/services/excerptEvidence';
import type { NovelHit, NovelNote } from '@/services/novelSearch';
import { orderedNotes, readerQuotes, readerThreads, readThrough, type ReaderCut } from '@/utils/novelContinuity';

const props = defineProps<{ project:string; chapter:string|null; notes:NovelNote[]; paths:string[]; cut?:ReaderCut; disabled:boolean }>();
const emit = defineEmits<{ open:[hit:NovelHit] }>();
const { t } = useI18n();
const files = useFileStore();
const limit = ref(8);
const failed = ref(false);
const checked = shallowRef<CheckedNotes>();
const order = (notes:NovelNote[]) => orderedNotes(notes,props.paths,files.pathsByUnit,props.chapter);
const scope = computed(() => {
  const tree = files.confirmedTree;
  if (files.recovery || tree?.format !== 'novel' || tree.owner !== getUserId() || tree.project !== props.project) return null;
  return readThrough(order(props.notes),props.cut);
});
const selecting = ref(false);
const selected = ref<number[]>([]);
function toggleSelection(event: Event) {
  selecting.value = (event.target as HTMLDetailsElement).open;
  if (!selecting.value) selected.value = [];
}
watch(scope, async (rows,_,onCleanup) => {
  selected.value = [];
  selecting.value = false;
  checked.value = undefined;
  failed.value = false;
  limit.value = 8;
  if (!rows) return;
  const controller = new AbortController();
  onCleanup(() => controller.abort());
  try {
    const result = await verifyNotes(props.project,rows,controller.signal);
    if (!controller.signal.aborted) checked.value = result;
  } catch {
    if (!controller.signal.aborted) failed.value = true;
  }
}, { immediate:true, flush:'sync' });
// 核对返回完整上下文，显示前必须再次截在停笔处。
const book = computed(() => order(checked.value?.notes ?? []));
const evidence = computed(() => readThrough(book.value,props.cut).map(note => note.hit));
const threads = computed(() => readerThreads(book.value,props.cut));
const pending = computed(() => threads.value.filter(row => !row.payoff).map(row => row.hit));
const brief = computed(() => {
  const quotes = readerQuotes(pending.value, selected.value);
  return quotes.length ? t('threads.prompt') + '\n' + JSON.stringify(quotes, null, 2) : '';
});
const pairs = computed(() => threads.value.flatMap(row => row.payoff ? [[row.hit,row.payoff]] : []));
</script>

<style scoped>
.candidate { display:flex; align-items:center; }
.candidate button { min-width:0; overflow-wrap:anywhere; }
input { width:18px; height:18px; flex:none; margin-inline-end:.45em; accent-color:var(--spark-revision-mark); cursor:pointer; }
section { overflow-wrap:anywhere; }
small { display:block; color:var(--spark-text-muted); }
h3, summary { color:var(--spark-revision-mark); margin:.95em 0 .4em; }
article { border-bottom:1px solid var(--spark-revision-rule); }
button { width:100%; display:block; text-align:start; padding:.6em .4em; font:inherit; line-height:1.7; }
button, summary { cursor:pointer; }
button:hover,button:focus-visible { background:linear-gradient(105deg,var(--spark-revision-wash),transparent); }
mark { background:linear-gradient(transparent 60%,var(--spark-revision-wash) 60%); color:var(--spark-revision-mark); }
</style>
