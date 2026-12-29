<template>
  <div class="impact">
    <div ref="host"></div>
    <button ref="toggle" type="button" :aria-expanded="open" @click="open = !open">
      <GitBranch :size="15" /> {{ label('inspect') }}
      <ChevronDown :size="14" :class="{ turned: open }" />
    </button>
    <div v-if="open" class="sheet">
      <p v-if="editError" role="alert">{{ label(editError) }}</p>
      <p v-if="failed" role="alert">{{ label('failed') }}</p>
      <p v-else-if="!report" role="status">{{ label('loading') }}</p>
      <p v-else-if="report.status === 'changed'">{{ label('changed') }}</p>
      <template v-else>
        <small>{{ label('scope') }}</small>
        <p v-if="report.unchecked">{{ t('adaptationImpact.unchecked', { n: report.unchecked }) }}</p>
        <p v-if="!report.uses.length">{{ label('empty') }}</p>
        <section v-for="use in report.uses" :key="use.excerpt">
          <strong>{{ t('adaptationImpact.source', { n: use.source_line, v: use.version }) }}</strong>
          <span v-if="use.whole"> · {{ label('whole') }}</span>
          <p v-if="use.lines.length">{{ label('lines') }} {{ use.lines.join(', ') }}</p>
          <p v-if="use.locked.length">{{ label('locked') }} {{ use.locked.join(', ') }}</p>
          <p v-for="rule in use.rules" :key="rule.branch + rule.field">
            {{ t('adaptationImpact.branch', { n: rule.branch }) }} · {{ label(rule.field) }}
            <mark>{{ rule.name }}</mark>
          </p>
          <button type="button" :aria-expanded="selected === use.excerpt" @click="preview(use.excerpt)">
            {{ label(selected === use.excerpt ? 'hide' : 'show') }}
          </button>
          <template v-if="selected === use.excerpt">
            <p v-if="previewFailed" role="alert">{{ label('failed') }}</p>
            <p v-else-if="!scripts" role="status">{{ label('loading') }}</p>
            <p v-else-if="!script || script.version !== use.version">{{ label('stale') }}</p>
            <div v-else class="script">
              <button v-if="edit" type="button" :disabled="editing" @click="openEditor(use)">
                <PenLine :size="14" /> {{ label('edit') }}
              </button>
              <strong>{{ script.speaker }}</strong>
              <div v-for="(row, i) in script.text.split('\n')" :key="i" :class="{ linked: use.lines.includes(i + 1) }">
                <small>{{ i + 1 }}</small> {{ row }}
              </div>
              <template v-if="script.fork">
                <p v-for="(branch, i) in script.branches" :key="i">
                  {{ i + 1 }} · {{ branch.label }} → {{ branch.outcome }}
                </p>
              </template>
            </div>
          </template>
        </section>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { linkedExcerpt, type LinkedUse } from './linkedExcerpt';
import { computed, inject, onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { PenLine, GitBranch, ChevronDown } from '@lucide/vue';
import type { NovelHit } from '@/services/novelSearch';
import { inspectImpact, listExcerpts, type PassageImpact, type SavedExcerpt } from '@/services/excerptDrafts';

const props = defineProps<{ project: string; hit: NovelHit; checked?: PassageImpact }>();
const emit = defineEmits<{ refresh: [] }>();
const { t } = useI18n();
const label = (key: string) => t('adaptationImpact.' + key);
const open = ref(false);
const failed = ref(false);
const previewFailed = ref(false);
const report = shallowRef<PassageImpact>();
const scripts = shallowRef<SavedExcerpt[]>();
const selected = ref('');
const script = computed(() => scripts.value?.find(row => row.id === selected.value));

const toggle = ref<HTMLButtonElement>();
const host = ref<HTMLElement>();
const edit = inject(linkedExcerpt, null);
const lifetime = new AbortController();
onBeforeUnmount(() => lifetime.abort());
const editing = ref(false);
const editError = ref('');
const reload = ref(0);

async function openEditor(use: LinkedUse) {
  if (!host.value || !edit || editing.value) return;
  editing.value = true;
  editError.value = '';
  const previous = report.value;
  try {
    const result = await edit(props.project, use, host.value, lifetime.signal);
    if (previous !== report.value || result === 'cancelled') return;
    if (result === 'returned') {
      if (props.checked) emit('refresh');
      else reload.value++;
      toggle.value?.focus({ preventScroll: true });
    } else editError.value = 'stale';
  } catch {
    if (previous === report.value) editError.value = 'failed';
  } finally {
    editing.value = false;
  }
}

watch([open, () => props.project, () => props.hit, reload, () => props.checked], async ([visible, project, hit], _, cleanup) => {
  editError.value = '';
  selected.value = '';
  scripts.value = undefined;
  report.value = undefined;
  failed.value = false;
  if (!visible) return;
  if (props.checked) {
    report.value = props.checked;
    return;
  }
  const controller = new AbortController();
  cleanup(() => controller.abort());
  try {
    const data = await inspectImpact(project, hit, controller.signal);
    if (!controller.signal.aborted) report.value = data;
  } catch {
    if (!controller.signal.aborted) failed.value = true;
  }
});

function preview(id: string) {
  selected.value = selected.value === id ? '' : id;
}

watch(selected, async (id, _, cleanup) => {
  previewFailed.value = false;
  if (!id || scripts.value) return;
  const controller = new AbortController();
  cleanup(() => controller.abort());
  try {
    const data = await listExcerpts(props.project, controller.signal);
    if (!controller.signal.aborted) scripts.value = data;
  } catch {
    if (!controller.signal.aborted) previewFailed.value = true;
  }
});
</script>

<style scoped>
.impact { font-size: .92em; overflow-wrap: anywhere; }
button { display: inline-flex; gap: 6px; align-items: center; color: var(--spark-revision-mark); min-height: 36px; }
.turned { transform: rotate(180deg); }
.sheet { padding: 8px 14px; background: linear-gradient(110deg, var(--spark-revision-wash), transparent); }
section { padding-block: 8px; border-top: 1px solid var(--spark-revision-rule); }
small { color: var(--spark-text-muted); }
mark, .linked { color: var(--spark-revision-mark); background: var(--spark-revision-wash); }
.script { padding: 10px; background: var(--spark-revision-paper); line-height: 1.8; white-space: pre-wrap; }
.script small { display: inline-block; min-width: 2em; }
@media (prefers-reduced-motion: no-preference) { button svg { transition: transform .18s; } }
</style>
