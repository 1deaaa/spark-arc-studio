<template>
  <ui-checkbox v-model:checked="reader">{{ t('storyTime.reader') }}</ui-checkbox>
  <p>{{ t(reader ? 'storyTime.scope' : 'notes.guide') }}</p>
  <p v-if="failed" role="alert">{{ t('notes.failed') }}</p>
  <ui-spin v-else-if="loading" />
  <p v-else-if="!summary.available" role="alert">{{ t('novelSearch.stale') }}</p>
  <section v-else-if="reader">
    <h3>{{ t('storyTime.evidence') }} · {{ summary.evidence.length }}</h3>
    <article v-for="(hit, i) in summary.evidence" :key="i">
      <button :disabled="disabled" @click="emit('open', hit)">
        <small>{{ hit.display_path }} · {{ t('reviewDesk.location', hit) }}</small>
        <span>{{ hit.before }}<mark>{{ hit.matched }}</mark>{{ hit.after }}</span>
      </button>
    </article>
  </section>
  <template v-else>
    <section>
      <h3>{{ t('storyTime.title') }} · {{ timeline.length }}</h3>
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
    </section>
    <p v-if="summary.skipped">{{ t('notes.skipped', { count: summary.skipped }) }}</p>
    <section>
      <h3>{{ t('notes.cast') }} · {{ summary.cast.length }}</h3>
      <article v-for="{ current, previous } in summary.cast" :key="current.id">
        <button :disabled="disabled" @click="emit('open', current.hit)">
          <strong>{{ current.text }}</strong>
          <span>{{ current.hit.before }}<mark>{{ current.hit.matched }}</mark>{{ current.hit.after }}</span>
        </button>
        <button v-if="previous" :disabled="disabled" @click="emit('open', previous.hit)">
          <small>{{ t('notes.previous') }} · {{ previous.hit.display_path }} · {{ t('reviewDesk.location', previous.hit) }}</small>
          <span>{{ previous.hit.before }}<mark>{{ previous.hit.matched }}</mark>{{ previous.hit.after }}</span>
        </button>
      </article>
    </section>
    <section>
      <h3>{{ t('notes.clues') }} · {{ summary.clues.length }}</h3>
      <article v-for="note in summary.clues" :key="note.id">
        <button :disabled="disabled" @click="emit('open', note.hit)">
          <small>{{ note.hit.display_path }} · {{ t('reviewDesk.location', note.hit) }}</small>
          <strong>{{ note.text }}</strong>
          <span>{{ note.hit.before }}<mark>{{ note.hit.matched }}</mark>{{ note.hit.after }}</span>
        </button>
      </article>
    </section>
  </template>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiCheckbox, UiSelect, UiSpace, UiSpin } from '@/components/controls';
import { useStoryFileOptions } from '@/composables/useStoryFileOptions';
import { readNotes, type NovelNote, type NovelHit } from '@/services/novelSearch';
import { novelContinuity, storyOrder } from '@/utils/novelContinuity';
import { useFileStore } from '../stores/fileStore';

const props = defineProps<{ project: string; chapter: string | null; disabled: boolean }>();
const emit = defineEmits<{ open: [hit: NovelHit] }>();
const { t } = useI18n();
const { flatOptions } = useStoryFileOptions(() => '');
const notes = ref<NovelNote[]>([]);
const loading = ref(true);
const failed = ref(false);
const files = useFileStore();
const summary = computed(() => novelContinuity(notes.value, flatOptions.value.map(option => option.value),
  props.chapter, files.pathsByUnit));
const reader = ref(false);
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
mark { background: #f6d979; color: #352605; }
</style>
