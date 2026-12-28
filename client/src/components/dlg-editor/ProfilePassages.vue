<template>
  <section class="passages">
    <button type="button" class="toggle" :aria-expanded="expanded" @click="toggle">
      <BookOpenText :size="16" /> {{ t('reviewDesk.checkPassages') }} <ChevronDown :size="15" />
    </button>
    <div v-if="expanded" class="reading">
      <small>{{ t('reviewDesk.passageHint') }}</small>
      <div class="tools">
        <select v-if="edits.length > 1" v-model.number="index" :disabled="opening"
          :aria-label="t('reviewDesk.checkPassages')" @change="pick(edits[index].search)">
          <option v-for="(edit, i) in edits" :key="i" :value="i">{{ i + 1 }} · {{ short(edit.search) }}</option>
        </select>
        <button v-for="term in terms" :key="term.label" type="button" :disabled="opening"
          :title="term.value" :aria-pressed="query === term.value" @click="pick(term.value)">
          {{ t(term.label) }} · {{ short(term.value) }}
        </button>
      </div>
      <form @submit.prevent="find('first')">
        <input v-model="query" :aria-label="t('reviewDesk.checkPassages')" :disabled="opening" @input="reset" />
        <UiButton size="small" attr-type="submit" :disabled="!valid || opening" :loading="loading">{{ t('novelSearch.find') }}</UiButton>
      </form>
      <small v-if="!valid">{{ t('reviewDesk.shortPhrase') }}</small>
      <p v-if="error" role="alert">{{ t(error) }}</p>
      <template v-if="page">
        <small role="status">{{ t('novelSearch.count', { scanned: page.scanned, found: page.items.length }) }}</small>
        <details v-if="page.skipped.length">
          <summary>{{ t('novelSearch.skipped') }} · {{ page.skipped.length }}</summary>
          <div v-for="name in page.skipped" :key="name">{{ name }}</div>
        </details>
        <div v-for="[path, hits] in groups" :key="path" class="chapter">
          <header>
            <strong>{{ t(hits[0].format === 'arc' ? 'ideaStage.script' : 'ideaStage.novel') }} · {{ hits[0].display_path }}</strong>
            <button v-if="writer && hits[0].unit_id && format === hits[0].format" type="button"
              :disabled="disabled || opening || loading" @click="open(hits[0])">{{ t('chatActivity.openCurrent') }}</button>
          </header>
          <p v-for="hit in hits" :key="hit.offset">{{ hit.before }}<mark>{{ hit.matched }}</mark>{{ hit.after }}</p>
        </div>
        <div class="tools">
          <button v-if="history.length" type="button" :disabled="opening || loading" @click="find('previous')">{{ t('novelSearch.previous') }}</button>
          <button v-if="page.next_cursor" type="button" :disabled="opening || loading" @click="find('next')">{{ t('novelSearch.more') }}</button>
        </div>
      </template>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef } from 'vue';
import { useI18n } from 'vue-i18n';
import { BookOpenText, ChevronDown } from '@lucide/vue';
import { UiButton } from '@/components/controls';
import type { ChangeItem } from '@/services/changes';
import { searchManuscripts, type ManuscriptHit, type ManuscriptPage } from '@/services/novelSearch';

const props = defineProps<{ item: ChangeItem; project: string; writer?: boolean; disabled?: boolean }>();
const emit = defineEmits<{ opened: [] }>();
const { t } = useI18n();
const edits = computed(() => props.item.proposal.edits);
const index = ref(0);
const terms = computed(() => [
  { label: 'reviewDesk.beforeEdit', value: edits.value[index.value].search },
  { label: 'reviewDesk.afterEdit', value: edits.value[index.value].replacement },
  { label: 'reviewDesk.byName', value: props.item.impact?.character_name || '' },
].filter(term => term.value.trim()));
const short = (word: string) => Array.from(word).length > 14 ? Array.from(word).slice(0, 14).join('') + '…' : word;
const expanded = ref(false);
const loading = ref(false);
const opening = ref(false);
const query = ref('');
const valid = computed(() => !!query.value.trim() && Array.from(query.value).length <= 128);
const page = shallowRef<ManuscriptPage>();
const history = ref<string[]>([]);
const error = ref('');
const files = shallowRef<ReturnType<typeof import('@/components/stores/fileStore').useFileStore>>();
const format = computed(() => files.value?.activeFormatFilter);
const groups = computed(() => {
  const result = new Map<string, ManuscriptHit[]>();
  for (const hit of page.value?.items || []) {
    if (!result.has(hit.path)) result.set(hit.path, []);
    result.get(hit.path)!.push(hit);
  }
  return result;
});
let controller: AbortController | undefined;
let cursor = '0:0';
onBeforeUnmount(() => controller?.abort());

function reset() {
  controller?.abort();
  page.value = undefined;
  history.value = [];
  error.value = '';
  loading.value = opening.value = false;
}

function toggle() {
  expanded.value = !expanded.value;
  if (!expanded.value) return reset();
  pick(query.value || edits.value[index.value].search);
}

function pick(word: string) {
  reset();
  query.value = word;
  if (valid.value) void find('first');
}

async function find(direction: 'first' | 'previous' | 'next') {
  if (!valid.value || opening.value || loading.value) return;
  const next = direction === 'first' ? '0:0' : direction === 'next' ? page.value?.next_cursor : history.value.at(-1);
  if (!next) return;
  controller?.abort();
  const { signal } = controller = new AbortController();
  loading.value = true;
  error.value = '';
  try {
    const result = await searchManuscripts(props.project, query.value, next, signal, { scope: 'all' });
    if (signal.aborted) return;
    if (direction === 'next') history.value.push(cursor);
    else if (direction === 'previous') history.value.pop();
    else history.value = [];
    cursor = next;
    page.value = result;
    if (props.writer && !files.value && result.items.length) {
      const { useFileStore } = await import('@/components/stores/fileStore');
      if (!signal.aborted) files.value = useFileStore();
    }
  } catch {
    if (!signal.aborted) error.value = 'novelSearch.error';
  } finally {
    if (!signal.aborted) loading.value = false;
  }
}

async function open(hit: ManuscriptHit) {
  if (props.disabled || !props.writer || opening.value || !files.value || !hit.unit_id || !controller) return;
  const { signal } = controller;
  opening.value = true;
  error.value = '';
  try {
    const target = { path: hit.display_path, revision: hit.revision, unitId: hit.unit_id };
    const ok = await files.value.openVerifiedManuscript(props.project, target, signal);
    if (signal.aborted) return;
    if (ok) emit('opened');
    else error.value = 'chatActivity.openFailed';
  } catch {
    if (!signal.aborted) error.value = 'chatActivity.openFailed';
  } finally {
    if (!signal.aborted) opening.value = false;
  }
}
</script>

<style scoped>
.passages { margin-block: 6px 12px; font-size: .94em; }
.toggle, header, form, .tools { display: flex; align-items: center; gap: 6px 12px; flex-wrap: wrap; }
header { justify-content: space-between; }
button { cursor: pointer; color: var(--spark-revision-mark); padding-block: 6px; }
button:hover, button[aria-pressed=true] { text-decoration: underline; text-underline-offset: 4px; }
button:disabled { opacity: .6; cursor: default; }
.toggle[aria-expanded=true] svg:last-child { transform: rotate(180deg); }
.reading { border-inline-start: 2px solid var(--spark-revision-mark); padding: 8px 14px;
  background: linear-gradient(110deg,var(--spark-revision-wash), transparent 72%); }
small { display: block; color: var(--spark-text-muted); margin-block: 6px; }
input, select { min-width: 0; max-width: 100%; background: var(--spark-bg); color: inherit; padding: 6px 8px;
  border: 1px solid var(--spark-border); border-radius: 6px; }
input { flex: 1; }
.chapter { border-top: 1px solid var(--spark-border); padding-block: 6px; }
p { white-space: pre-wrap; line-height: 1.8; margin: 6px 0; }
mark { color: inherit; background: var(--spark-revision-wash); border-bottom: 1px solid var(--spark-revision-mark); }
@media (prefers-reduced-motion:no-preference) {
  .toggle svg { transition: transform .18s ease; }
  .reading { animation: unfold .2s ease-out; }
  @keyframes unfold { from { opacity: 0; transform: translateY(-3px); } }
}
</style>
