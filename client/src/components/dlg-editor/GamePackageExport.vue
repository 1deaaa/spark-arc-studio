<template>
  <section class="package">
    <GameHandoff v-model:intent="intent" :arc="arc" :idea="idea" :novel="novel" :routes="routes"
      :branches="branches" :compile-candidate="compileCandidate" @update:branches="emit('update:branches', $event)">
      <template #trial="{draft,branches:proposed}">
        <PlayOpening preview-only :key="draft.arc" :draft="draft" :branches="proposed" />
      </template>
    </GameHandoff>
    <details>
      <summary>{{ t('gameExport.advanced') }}</summary>
      <div class="tools">
        <button :disabled="!arc || loading" @click="compile" v-if="!result">
          <Boxes :size="16" />{{ t(loading ? 'excerpt.loading' : 'gameExport.build') }}
        </button>
        <small v-if="!result">{{ t('gameExport.scope') }}</small>
        <p role="alert" v-if="error">{{ t(error) }}</p>
        <template v-if="result">
          <header><strong>Unity · Godot</strong><code>{{ result.receipt.revision.slice(0, 10) }}</code></header>
          <p>{{ t('gameExport.summary', { lines: result.receipt.lines, actions: result.receipt.actions.length }) }}</p>
          <section v-if="entrances.length" class="events">
            <strong>{{ t('gameExport.eventCount',{n:entrances.length}) }}</strong>
            <small>{{ t('gameExport.eventBoundary') }}</small>
            <details v-for="row in entrances" :key="row.entry">
              <summary>{{ t('consequence.when',{event:row.event}) }}</summary>
              <blockquote>{{ row.text }}</blockquote>
              <small>{{ row.scene }}<template v-if="row.line"> · {{ t('gameExport.arcLine',{n:row.line}) }}</template></small>
            </details>
          </section>
          <ol v-if="edges.length">
            <li v-for="(edge, i) in edges" :key="i">
              <b>{{ edge.label }}</b><span aria-hidden="true">→</span>
              {{ result.package.lines[edge.to]?.text ?? t('gameExport.end') }}
            </li>
          </ol>
          <p v-if="result.receipt.omitted_visuals">{{ t('gameExport.omitted', { count: result.receipt.omitted_visuals }) }}</p>
          <button @click="save"><Download :size="16" />{{ t('gameExport.download') }}</button>
        </template>
      </div>
    </details>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, shallowRef, watch, onBeforeUnmount } from 'vue';
import { Boxes, Download } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import { eventEntrances, previewGamePackage, type GamePreview } from '@/services/gamePackage';
import { downloadBlob } from '@/utils/downloadBlob';
import GameHandoff from './GameHandoff.vue';

import PlayOpening from './PlayOpening.vue';
import type { BranchCompiler } from '@/services/gameProposal';
import type { StageBranch } from '@/services/excerptScene';
const props = defineProps<{ compileCandidate?:BranchCompiler; arc?: string; idea?: string; novel?: string; routes?: readonly unknown[]; branches?: StageBranch[] }>();
const emit = defineEmits<{ 'update:branches': [StageBranch[]] }>();
const intent = defineModel<string>('intent', { required: true });
const { t } = useI18n();
const result = shallowRef<GamePreview>();
const entrances = computed(() => result.value ? eventEntrances(result.value.package) : []);
const edges = computed(() => result.value?.package.lines.flatMap(line => line.choices) ?? []);
const loading = ref(false);
const error = ref('');
let controller: AbortController | undefined;
function reset() {
  controller?.abort();
  result.value = undefined;
  error.value = '';
  loading.value = false;
}
watch(() => props.arc, reset, { flush: 'sync' });
onBeforeUnmount(reset);

async function compile() {
  if (!props.arc || loading.value) return;
  reset();
  controller = new AbortController();
  const { signal } = controller;
  loading.value = true;
  try {
    const preview = await previewGamePackage(props.arc, signal);
    if (!signal.aborted) result.value = preview;
  } catch (e) {
    if (!signal.aborted) error.value = e instanceof Error && e.message === '422' ? 'gameExport.invalid' : 'gameExport.failed';
  } finally {
    if (!signal.aborted) loading.value = false;
  }
}
function save() {
  if (result.value) downloadBlob(new Blob([JSON.stringify(result.value.package, null, 2) + '\n'],
    { type: 'application/json' }), 'story.json');
}
</script>

<style scoped>
summary { cursor: pointer; font-size: 13px; color: var(--spark-text); }
.tools { display: grid; gap: 9px; margin-block-start: 10px; }
.events { display:grid; gap:8px; padding:12px; background:linear-gradient(120deg,var(--spark-revision-wash),transparent); }
.events summary { font-size:15px; color:var(--spark-revision-mark); }
.events blockquote { margin:6px 0; padding-inline-start:12px; border-inline-start:2px solid var(--spark-revision-rule); }
.package { display: grid; gap: 9px; border-top: 1px solid var(--spark-revision-rule); padding-top: 14px; overflow-wrap: anywhere; }
.package button, header { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.package button { font: inherit; cursor: pointer; justify-content: center; padding: 10px; border: none;
  border-radius: var(--spark-radius-sm); background: var(--action-paper); color: var(--action-ink); border: 1px solid var(--action-edge); }
button:disabled { opacity: .5; cursor: default; }
p, ol { margin: 0; padding: 0; font-size: 14px; }
li { list-style: none; padding-block: 6px; border-bottom: 1px solid var(--spark-revision-rule); }
span { padding: 0 8px; }
small, code { font-size: 12px; line-height: 1.6; color: var(--spark-text); }
[role=alert] { color: var(--spark-revision-cut); }
</style>
