<template>
  <p>{{ t('notes.guide') }}</p>
  <p v-if="failed" role="alert">{{ t('notes.failed') }}</p>
  <n-spin v-else-if="loading" />
  <p v-else-if="!summary.available" role="alert">{{ t('novelSearch.stale') }}</p>
  <template v-else>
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
import { NSpin } from 'naive-ui';
import { useStoryFileOptions } from '@/composables/useStoryFileOptions';
import { readNotes, type NovelNote, type NovelHit } from '@/services/novelSearch';
import { novelContinuity } from '@/utils/novelContinuity';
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
