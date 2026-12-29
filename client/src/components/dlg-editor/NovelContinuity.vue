<template>
  <nav :aria-label="t('bookRhythm.view')">
    <button v-for="key in views" :key="key" :aria-pressed="mode === key" @click="mode = key; if(key!=='book') activeThread=''">
      {{ t('bookRhythm.'+key) }}
    </button>
  </nav>
  <p v-if="failed" role="alert">{{ t('notes.failed') }}</p>
  <ui-spin v-else-if="loading" />
  <p v-else-if="!summary.available" role="alert">{{ t('novelSearch.stale') }}</p>
  <NovelThreads v-else-if="mode === 'reader'" :project="project" :chapter="chapter" :notes="notes"
    :paths="paths" :cut="cut" :disabled="disabled" @open="emit('open',$event)" />
  <template v-else-if="mode === 'book'">
    <ThreadTrail v-if="groups.length" v-model:active="activeThread" :project="project" :paths="paths"
      :groups="groups" @study="emit('study',$event)" :disabled="disabled" :can-edit="!studying" @open="emit('open',$event)" @edit="emit('annotate',$event)" />
    <details v-if="reviews.length">
      <summary>{{ t('threads.review') }} · {{ reviews.length }}</summary>
      <article v-for="{ target, seed, issue } in reviews" :key="target.id">
        <small>{{ t('threads.' + issue) }}</small>
        <button v-if="seed" :disabled="disabled" @click="emit('open',seed.hit)">
          <small>{{ seed.hit.display_path }} · {{ t('reviewDesk.location',seed.hit) }}</small>
          <span>{{ seed.hit.before }}<mark>{{ seed.hit.matched }}</mark>{{ seed.hit.after }}</span>
        </button>
        <button :disabled="disabled" @click="emit('open',target.hit)">
          <small>{{ t('storyTime.payoff') }} · {{ target.hit.display_path }}</small>
          <span>{{ target.hit.before }}<mark>{{ target.hit.matched }}</mark>{{ target.hit.after }}</span>
        </button>
        <button v-if="!studying" class="repair" :disabled="disabled" @click="emit('annotate',target)">
          <PenLine :size="14" /> {{ t('threads.repair') }}
        </button>
      </article>
    </details>
    <NovelIdentity :project="project" :notes="inOrder" :paths="paths" :disabled="disabled" :can-edit="!studying"
      @edit="emit('annotate',$event)" @open="emit('open',$event)" @study="emit('study',$event)" />
    <NovelRhythm :book="book" :here="summary.here"
      :can-edit="!studying" @edit="emit('annotate',$event)" :disabled="disabled" @open="emit('open',$event)" />
  </template>
  <template v-else>
    <p v-if="!summary.cast.length && !summary.clues.length && !summary.timeline.length">{{ t('notes.empty') }}</p>
    <small v-else>{{ t('notes.guide') }}</small>
    <p v-if="summary.skipped">{{ t('notes.skipped', { count: summary.skipped }) }}</p>
    <section v-if="summary.cast.length">
      <h3>{{ t('notes.cast') }} · {{ summary.cast.length }}</h3>
      <article v-for="{ current, previous } in summary.cast" :key="current.id">
        <button :disabled="disabled" @click="emit('open', current.hit)">
          <strong>{{ current.text }}</strong>
          <span>{{ current.hit.before }}<mark>{{ current.hit.matched }}</mark>{{ current.hit.after }}</span>
        </button>
        <button v-if="previous" :disabled="disabled" @click="emit('open', previous.hit)">
          <small>{{ t('notes.previous') }} · {{ age(previous) }} · {{ previous.hit.display_path }} · {{ t('reviewDesk.location', previous.hit) }}</small>
          <span>{{ previous.hit.before }}<mark>{{ previous.hit.matched }}</mark>{{ previous.hit.after }}</span>
        </button>
      </article>
    </section>
    <section v-if="summary.clues.length">
      <h3>{{ t('notes.clues') }} · {{ summary.clues.length }}</h3>
      <article v-for="note in summary.clues" :key="note.id">
        <button :disabled="disabled" @click="emit('open', note.hit)">
          <small>{{ age(note) }} · {{ note.hit.display_path }} · {{ t('reviewDesk.location', note.hit) }}</small>
          <strong>{{ note.text }}</strong>
          <span>{{ note.hit.before }}<mark>{{ note.hit.matched }}</mark>{{ note.hit.after }}</span>
        </button>
      </article>
    </section>
    <details>
      <summary>{{ t('storyTime.title') }} · {{ timeline.length }}</summary>
      <p v-if="!summary.timeline.length">{{ t('storyTime.empty') }}</p>
      <ui-space v-else vertical>
        <ui-checkbox v-model:checked="chronological">{{ t('storyTime.chronological') }}</ui-checkbox>
        <ui-select v-if="strands.length" v-model:value="strand" clearable :placeholder="t('storyTime.strand')" :options="strands" />
        <ui-select v-if="subjects.length" v-model:value="subject" filterable clearable :placeholder="t('storyTime.subject')" :options="subjects" />
      </ui-space>
      <article v-for="note in timeline" :key="note.id">
        <button :disabled="disabled" @click="emit('open', note.hit)">
          <small>{{ note.moment.order ?? '—' }} · {{ t(`storyTime.${note.moment.aspect}`) }}
            {{ note.moment.strand }} · {{ note.hit.display_path }}</small>
          <strong>{{ note.moment.subject }} {{ note.text }}</strong>
          <span>{{ note.hit.before }}<mark>{{ note.hit.matched }}</mark>{{ note.hit.after }}</span>
        </button>
      </article>
    </details>
    <button v-if="!disabled && !studying" class="annotate" @click="emit('annotate')"><PenLine :size="15" /> {{ t('bookRhythm.add') }}</button>
  </template>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiCheckbox, UiSelect, UiSpace, UiSpin } from '@/components/controls';
import { useStoryFileOptions } from '@/composables/useStoryFileOptions';
import { readNotes, type NovelNote, type NovelHit } from '@/services/novelSearch';
import { PenLine } from '@lucide/vue';
import ThreadTrail from './ThreadTrail.vue';
import NovelThreads from './NovelThreads.vue';
import NovelIdentity from './NovelIdentity.vue';
import type { newStudy } from '@/services/revealStudy';
import NovelRhythm from './NovelRhythm.vue';
import { novelContinuity, orderedNotes, threadGroups, threadReviews, storyOrder, type ReaderCut } from '@/utils/novelContinuity';
import { useFileStore } from '../stores/fileStore';

const props = defineProps<{ project: string; chapter: string | null; disabled: boolean; studying?:boolean; startReader?:boolean; cut?: ReaderCut }>();
const emit = defineEmits<{ study:[session:ReturnType<typeof newStudy>]; open: [hit: NovelHit]; annotate:[note?:NovelNote] }>();
const { t } = useI18n();
const { flatOptions } = useStoryFileOptions(() => '');
const notes = ref<NovelNote[]>([]);
const loading = ref(true);
const failed = ref(false);
const files = useFileStore();
const views = ['here','book','reader'] as const;
const activeThread=defineModel<string>('activeThread',{default:''});
const mode = ref<typeof views[number]>(props.startReader ? 'reader' : activeThread.value ? 'book' : 'here');
const paths = computed(() => flatOptions.value.map(option => option.value));
const book = computed(() => orderedNotes(notes.value, paths.value, files.pathsByUnit));
const groups=computed(()=>threadGroups(notes.value,book.value));
const reviews = computed(() => threadReviews(notes.value, book.value));
const inOrder = computed(()=>book.value.ordered.map(row=>row.note));
const summary = computed(() => novelContinuity(notes.value, paths.value, props.chapter, files.pathsByUnit,
  mode.value === 'reader' ? props.cut : undefined));
function age(note:NovelNote) {
  const gap = summary.value.here - summary.value.rank.get(note.hit.display_path)!;
  return gap ? t('bookRhythm.since',{n:gap}) : t('notes.chapter');
}
const chronological = ref(false);
const strand = ref<string | null>(null);
const subject = ref<string | null>(null);
function options(key: 'strand' | 'subject') {
  const labels = new Set(summary.value.timeline.map(note => note.moment[key]).filter(Boolean));
  return Array.from(labels, value => ({ label: value, value }));
}
const strands = computed(() => options('strand'));
const subjects = computed(() => options('subject'));
const timeline = computed(() => {
  const selected = summary.value.timeline.filter(note =>
    (!strand.value || note.moment.strand === strand.value) && (!subject.value || note.moment.subject === subject.value));
  return chronological.value ? storyOrder(selected) : selected;
});
const controller = new AbortController();
onMounted(async () => {
  try {
    notes.value = await readNotes(props.project, controller.signal);
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
});
onBeforeUnmount(() => controller.abort());
</script>

<style scoped>
article { padding: 6px 0; border-top: 1px solid var(--spark-border); }
button { display: grid; text-align: left; width: 100%; border: 0; background: transparent; color: inherit;
  cursor: pointer; padding: 8px 4px; gap: 6px; overflow-wrap: anywhere; line-height: 1.6; }
button:hover, button:focus-visible { background: color-mix(in srgb, currentColor 6%, transparent); }
small { opacity: .78; }
nav { display:flex; border-block-end:1px solid var(--spark-revision-rule); margin-bottom:14px; }
nav button { font:inherit; padding:11px 4px; place-items:center; text-align:center; }
nav button[aria-pressed=true] { color:var(--spark-revision-mark); box-shadow:inset 0 -2px; font-weight:600; }
h3,summary { font-size:1em; margin:16px 0 5px; }
summary { cursor:pointer; color:var(--spark-revision-mark); }
.repair { display:flex; align-items:center; color:var(--spark-revision-mark); }
.annotate { margin-block:18px; display:flex; align-items:center; justify-content:center; border:1px solid var(--action-edge);
  color:var(--action-ink); background:var(--action-paper); font:inherit; border-radius:6px; }
mark { background:var(--spark-revision-wash); color:var(--spark-revision-mark); }
</style>
