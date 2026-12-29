<template>
  <ui-space align="center" class="controls">
    <ui-button v-if="!draft && !listing" size="small" :disabled="disabled" @click="list">
      {{ t('notes.title') }}
    </ui-button>
    <ui-button v-if="listing || draft" size="small" :disabled="saving" @click="back">
      {{ t(draft ? 'notes.cancel' : 'notes.search') }}
    </ui-button>
    <template v-if="listing && !draft">
      <ui-select v-model:value="kind" class="kind" clearable :options="options" :placeholder="t('notes.all')" />
      <ui-checkbox v-model:checked="chapterOnly">{{ t('notes.chapter') }}</ui-checkbox>
      <ui-checkbox v-model:checked="pending">{{ t('notes.pending') }}</ui-checkbox>
    </template>
  </ui-space>
  <p v-if="error" role="alert">{{ t(error) }}</p>
  <p v-if="picking">{{ t('notes.pick') }}</p>
  <section v-else-if="draft" class="edit">
    <small>{{ draft.hit.display_path }} · {{ t('reviewDesk.location', draft.hit) }}</small>
    <div>{{ draft.hit.before }}<mark>{{ draft.hit.matched }}</mark>{{ draft.hit.after }}</div>
    <ui-space align="center">
      <ui-select v-model:value="draft.kind" class="kind" :options="options" :disabled="saving" />
      <ui-checkbox v-model:checked="draft.resolved" :disabled="saving">{{ t('notes.resolved') }}</ui-checkbox>
    </ui-space>
    <ui-input v-model:value="draft.text" type="textarea" :placeholder="t('notes.hint')" :maxlength="1000"
      :disabled="saving" show-count />
    <ui-checkbox :checked="!!draft.moment" :disabled="saving" @update:checked="setMoment">
      {{ t('storyTime.include') }}
    </ui-checkbox>
    <template v-if="draft.moment">
      <ui-select v-model:value="draft.moment.aspect" :disabled="saving"
        :options="storyAspects.map(value => ({ value, label: t(`storyTime.${value}`) }))" />
      <template v-if="draft.moment.aspect === 'payoff'">
        <small>{{ t('threads.link') }}</small>
        <ui-select filterable clearable :disabled="saving || loading" :options="seeds"
          :placeholder="t('threads.link')" :value="linked?.value ?? null" @update:value="linkPayoff" />
        <ui-button v-if="updatedSeed && !loading" :disabled="saving" size="small"
          @click="linkPayoff(updatedSeed.value)">{{ t('threads.relink') }}</ui-button>
        <small v-if="updatedSeed && !loading">{{ updatedSeed.label }}</small>
        <ui-button v-if="draft.moment.payoff_for && !linked && !loading" :disabled="saving" size="small"
          @click="linkPayoff(null)">{{ t('threads.unlink') }}</ui-button>
      </template>
      <ui-input v-model:value="draft.moment.subject" :maxlength="80" :disabled="saving" :placeholder="t('storyTime.subject')" />
      <details v-if="identities.length">
        <summary>{{ t('identityStudy.reuse') }}</summary>
        <ui-select filterable :value="draft.moment.subject || null" :options="identities" :disabled="saving"
          @update:value="draft.moment.subject=$event" />
      </details>
      <ui-input v-model:value="draft.moment.strand" :maxlength="80" :disabled="saving" :placeholder="t('storyTime.strand')" />
      <ui-input-number v-model:value="draft.moment.order" :disabled="saving" clearable :precision="0"
        :min="-1000000" :max="1000000" :placeholder="t('storyTime.order')" />
      <small>{{ t('storyTime.help') }}</small>
      <StoryJourneyForm v-model="draft.moment.journey" :notes="notes" :note="draft" :disabled="saving" />
    </template>
    <ui-space justify="end">
      <ui-button :disabled="saving" @click="picking = true">{{ t('notes.rebind') }}</ui-button>
      <ui-button type="primary" :loading="saving" :disabled="!draft.text.trim() || invalidJourney(draft.moment?.journey)" @click="save">{{ t('notes.save') }}</ui-button>
    </ui-space>
  </section>
  <section v-else-if="listing" :aria-busy="loading">
    <p v-if="!filtered.length && !loading && !error">{{ t('notes.empty') }}</p>
    <article v-for="note in filtered" :key="note.id">
      <button type="button" :disabled="disabled" @click="emit('open', note.hit)">
        <small>{{ labels[note.kind] }} · {{ currentChapter(note.hit, files.pathsByUnit) ?? t('notes.missingSource') }} ·
          {{ t('reviewDesk.location', note.hit) }} {{ note.resolved ? t('notes.resolved') : '' }}</small>
        <span>{{ note.hit.before }}<mark>{{ note.hit.matched }}</mark>{{ note.hit.after }}</span>
        <strong>{{ note.text }}</strong>
      </button>
      <ui-button size="tiny" :disabled="disabled" @click="edit(note)">{{ t('notes.edit') }}</ui-button>
    </article>
  </section>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiButton, UiCheckbox, UiInput, UiInputNumber, UiSelect, UiSpace } from '@/components/controls';
import { newRequestId } from '@/utils/requestId';
import { readNotes, storyAspects, writeNote, type NovelHit, type NovelNote, type NoteKind } from '@/services/novelSearch';
import StoryJourneyForm from './StoryJourneyForm.vue';
import { copyNote, invalidJourney } from '@/utils/storyJourney';
import { getUserId } from '@/services/apiClient';
import { useStoryFileOptions } from '@/composables/useStoryFileOptions';
import { currentChapter, earlier, isThread, orderedNotes } from '@/utils/novelContinuity';
import { useFileStore } from '../stores/fileStore';

const props = defineProps<{ project: string; chapter: string | null; disabled: boolean }>();
const emit = defineEmits<{ open: [hit: NovelHit]; mode: [mode: 'search' | 'pick' | 'list' | 'edit'] }>();
const { t } = useI18n();
const listing = ref(false);
const loading = ref(false);
const saving = ref(false);
const picking = ref(false);
const kind = ref<NoteKind | null>(null);
const chapterOnly = ref(false);
const pending = ref(false);
const notes = ref<NovelNote[]>([]);
const files = useFileStore();
const draft = ref<NovelNote>();
const { flatOptions } = useStoryFileOptions(() => '');
const seeds = computed(() => {
  const target = draft.value;
  const tree = files.confirmedTree;
  if (target?.moment?.aspect !== 'payoff' || files.recovery || tree?.format !== 'novel' ||
      tree.project !== props.project || tree.owner !== getUserId()) return [];
  const path = currentChapter(target.hit, files.pathsByUnit);
  if (!path) return [];
  const end = { ...target, hit: { ...target.hit, display_path: path } };
  const book = orderedNotes(notes.value, flatOptions.value.map(row => row.value), files.pathsByUnit, path);
  return book.ordered.flatMap(({ note }) => note.id !== target.id && isThread(note) && earlier(note,end,book)
    ? [{ value: note.id, version: note.version,
      label: [note.hit.display_path, t('reviewDesk.location', note.hit), note.hit.matched, note.text].join(' · ') }] : []);
});
const updatedSeed = computed(() => {
  const link = draft.value?.moment?.payoff_for;
  return seeds.value.find(row => row.value === link?.id && row.version !== link.version);
});
const linked = computed(() => {
  const link = draft.value?.moment?.payoff_for;
  return seeds.value.find(row => row.value === link?.id && row.version === link.version);
});
function linkPayoff(id: string | null) {
  const seed = seeds.value.find(row => row.value === id);
  if (draft.value?.moment) draft.value.moment.payoff_for = seed ? { id: seed.value, version: seed.version } : null;
}
watch(() => draft.value?.moment?.aspect, aspect => {
  if (aspect !== 'payoff' && draft.value?.moment?.payoff_for) linkPayoff(null);
});
const error = ref('');
const labels = computed<Record<NoteKind, string>>(() => ({
  character: t('notes.character'), clue: t('notes.clue'), comment: t('notes.comment'),
}));
const options = computed(() => Object.entries(labels.value).map(([value, label]) => ({ value, label })));
const filtered = computed(() => notes.value.filter(note => (!kind.value || note.kind === kind.value)
  && (!chapterOnly.value || (!!props.chapter && currentChapter(note.hit, files.pathsByUnit) === props.chapter))
  && (!pending.value || !note.resolved)));
let controller = new AbortController();
let bind = false;

watch([listing, draft, picking], () => {
  emit('mode', picking.value ? 'pick' : draft.value ? 'edit' : listing.value ? 'list' : 'search');
});
onBeforeUnmount(() => controller.abort());

function back() {
  error.value = '';
  if (picking.value) picking.value = false;
  else if (draft.value) draft.value = undefined;
  else {
    controller.abort();
    listing.value = false;
  }
}

function edit(note: NovelNote) {
  bind = false;
  draft.value = copyNote(note);
}

function setMoment(enabled: boolean) {
  if (draft.value) draft.value.moment = enabled ? { aspect: 'event', order: null, strand: '', subject: '' } : null;
}

function select(hit: NovelHit) {
  if (picking.value && draft.value) {
    draft.value.hit = hit;
    picking.value = false;
  } else {
    draft.value = { id: newRequestId(), version: 0, hit, kind: 'comment', text: '', resolved: false };
  }
  bind = true;
  error.value = '';
}
defineExpose({ select, edit });

const identities = computed(()=>[...new Set(notes.value.map(note=>note.moment?.subject).filter((s):s is string=>!!s))]
  .map(value=>({value,label:value})));
watch(() => !!draft.value?.moment, enabled => {
  if (enabled && !listing.value) void loadNotes();
});

function list() {
  listing.value = true;
  notes.value = [];
  return loadNotes();
}

async function loadNotes() {
  controller.abort();
  controller = new AbortController();
  const { signal } = controller;
  loading.value = true;
  error.value = '';
  try {
    const result = await readNotes(props.project, signal);
    if (!signal.aborted) notes.value = result;
  } catch {
    if (!signal.aborted) error.value = 'notes.failed';
  } finally {
    if (!signal.aborted) loading.value = false;
  }
}

async function save() {
  if (!draft.value || saving.value || invalidJourney(draft.value.moment?.journey)) return;
  controller.abort();
  controller = new AbortController();
  const { signal } = controller;
  saving.value = true;
  error.value = '';
  try {
    await writeNote(props.project, draft.value, bind, signal);
    if (signal.aborted) return;
    draft.value = undefined;
    kind.value = null;
    pending.value = chapterOnly.value = false;
    await list();
  } catch (e) {
    if (!signal.aborted) error.value = e instanceof Error && ['404', '409'].includes(e.message)
      ? 'notes.conflict' : 'notes.failed';
  } finally {
    saving.value = false;
  }
}
</script>

<style scoped>
.controls { margin-bottom: 12px; }
.kind { width: 9em; }
.edit, article button:first-child { display: grid; gap: 10px; text-align: start; white-space: pre-wrap; }
article { display: flex; align-items: center; gap: 10px; padding: 12px 0; border-top: 1px solid var(--spark-border); }
article button:first-child { border: none; background: transparent; color: inherit; cursor: pointer; flex: 1; min-width: 0; }
small { opacity: .75; }
mark { background:var(--spark-revision-wash); color:var(--spark-revision-mark); }
.edit { grid-template-columns:minmax(0,1fr); overflow-wrap:anywhere; }
</style>
