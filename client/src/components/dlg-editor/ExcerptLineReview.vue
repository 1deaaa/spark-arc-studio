<template>
  <div class="layout">
    <div class="preview">
      <div v-if="assignments.size" class="switcher" role="group" :aria-label="t('excerpt.compare')">
        <button :aria-pressed="before" @click="before = true">{{ t('sourceAudit.before') }}</button>
        <button :aria-pressed="!before" @click="before = false">{{ t('sourceAudit.after') }}</button>
      </div>
      <ExcerptStage ref="stage" :payload="payload" :scenes="(before ? baseline : preview)?.scenes" />
    </div>
    <div class="panel">
      <details v-if="suggestions.length" class="suggestions">
        <summary>{{ t('excerpt.pairSuggestions',{n:suggestions.length}) }}</summary>
        <p>{{ t('excerpt.pairRule') }}</p>
        <div class="lines">
          <button v-for="pair in suggestions" :key="pair.target" type="button"
            :aria-pressed="assignments.get(pair.target)===pair.source"
            :disabled="busy || manuallyPaired(pair.target,pair.source)" @click="tryPair(pair)">
            <span>{{ pair.target+1 }}</span>
            <div><del>{{ pair.from }}</del><ins>{{ pair.to }}</ins>
              <small v-if="manuallyPaired(pair.target,pair.source)">{{ t('excerpt.pairManual') }}</small>
            </div>
            <Undo2 v-if="assignments.get(pair.target)===pair.source" :size="16" />
          </button>
        </div>
      </details>
      <p>{{ t('excerpt.pairHint') }}</p>
      <label v-if="synced.targets.size" class="sync-toggle">
        <input type="checkbox" v-model="hideSynced" :disabled="busy" />
        {{ t('excerpt.hideSynced') }} · {{ t('excerpt.syncedLines',{n:synced.targets.size}) }}
      </label>
      <h3>{{ t('excerpt.selected') }}</h3>
      <div class="lines">
        <button v-for="row in visibleSources" :key="row.id" :disabled="busy" :aria-pressed="selected === row.id"
          @click="selected = row.id">
          <span>{{ row.id + 1 }}</span><div>{{ row.text }}
            <small v-if="synced.sources.has(row.id)">{{ t('excerpt.syncedTarget',{n:synced.sources.get(row.id)!.map(i=>i+1).join(' / ')}) }}</small>
          </div>
        </button>
      </div>
      <h3>{{ t('excerpt.current') }} · {{ t('excerpt.paired', { count: assignments.size }) }}</h3>
      <div class="lines">
        <button v-for="row in visibleTargets" :key="row.id" :disabled="busy || selected == null || item.locked_lines?.includes(row.id)"
          :aria-pressed="assignments.has(row.id)" @click="assign(row.id, row.at)">
          <span>{{ row.id + 1 }}</span>
          <div>
            <template v-if="assignments.has(row.id)">
              <del>{{ row.text }}</del>
              <ins>{{ lines[assignments.get(row.id)!] }}</ins>
            </template>
            <template v-else>{{ row.text }}
              <small v-if="synced.targets.has(row.id)">{{ t('excerpt.syncedSource',{n:synced.targets.get(row.id)!+1}) }}</small>
            </template>
          </div>
          <LockKeyhole v-if="item.locked_lines?.includes(row.id)" :aria-label="t('excerpt.lockLines')" :size="16" />
          <Undo2 v-else-if="assignments.get(row.id) === selected" :size="16" />
        </button>
      </div>
      <p v-if="!valid" role="alert">{{ t('excerpt.lineLimit') }}</p>
      <p v-else-if="!preview" role="alert">{{ t('excerpt.error') }}</p>
      <p v-else>{{ t('excerpt.pairScope') }}</p>
      <LineImpacts v-if="valid && preview && assignments.size" :item="item" :text="result" :targets="[...assignments.keys()]" />
      <div class="actions">
        <button :disabled="busy || !assignments.size" @click="assignments.clear(); before = false">{{ t('excerpt.resetLines') }}</button>
        <button class="submit" :disabled="busy || before || !assignments.size || !preview || !valid"
          @click="submit">{{ t('excerpt.applyLines') }}</button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { LockKeyhole, Undo2 } from '@lucide/vue';
import type { Anchor, Review, SavedExcerpt } from '@/services/excerptDrafts';
import type { PresentationPayload } from '@/services/presentationService';
import { excerptPairs, syncedExcerptLines } from '@/services/excerptPairs';
import { compileExcerpt, excerptRows } from '@/services/excerptScene';
import LineImpacts from './LineImpacts.vue';
import ExcerptStage from './ExcerptStage.vue';

const props = defineProps<{ item: SavedExcerpt; payload?: PresentationPayload; anchor: Anchor; suggestedLine?: number; busy: boolean }>();
const emit = defineEmits<{ apply: [request: Review] }>();
const { t } = useI18n();
const stage = ref<InstanceType<typeof ExcerptStage>>();
const selected = ref<number>();
const assignments = ref(new Map<number, number>());
const lines = computed(() => props.anchor.matched.split(/\r?\n/));
const original = computed(() => props.item.text.split(/\r?\n/));
const sources = computed(() => excerptRows(props.anchor.matched));
const targets = computed(() => excerptRows(props.item.text).map((row,at)=>({...row,at})));
const synced = computed(()=>syncedExcerptLines(props.item,props.anchor));
const hideSynced = ref(false);
const visibleSources = computed(()=>hideSynced.value
  ? sources.value.filter(row=>!synced.value.sources.has(row.id)) : sources.value);
const visibleTargets = computed(()=>hideSynced.value
  ? targets.value.filter(row=>!synced.value.targets.has(row.id) || assignments.value.has(row.id)) : targets.value);
watch(hideSynced, hidden=>{
  if(hidden && selected.value!=null && synced.value.sources.has(selected.value)) selected.value=undefined;
});
const suggestions = computed(() => props.suggestedLine == null ? excerptPairs(props.item,props.anchor) : []);
function manuallyPaired(target:number, source:number) {
  if (assignments.value.has(target)) return assignments.value.get(target)!==source;
  return [...assignments.value.values()].includes(source);
}
function tryPair(pair:ReturnType<typeof excerptPairs>[number]){
  if (manuallyPaired(pair.target,pair.source) || props.busy) return;
  selected.value=pair.source;
  void assign(pair.target,pair.at);
}
const result = computed(() => original.value.map((text, id) => {
  const source = assignments.value.get(id);
  return source == null ? text : lines.value[source];
}).join('\n'));
const valid = computed(() => assignments.value.size <= 64 && Array.from(result.value).length <= 8192 &&
  new Set([...Object.keys(props.item.line_sources ?? {}).map(Number), ...assignments.value.keys()]).size <= 128);
const before = ref(false);
function render(text: string) {
  return compileExcerpt(t('excerpt.scene'), props.item.speaker, text,
    props.item.fork ? props.item.branches : [], undefined, props.item.shots);
}
const baseline = computed(() => render(props.item.text));
const preview = computed(() => valid.value ? render(result.value) : null);

onMounted(() => {
  const target = props.suggestedLine;
  if (target == null || synced.value.targets.has(target) || sources.value.length !== 1 || props.item.locked_lines?.includes(target)) return;
  const at = targets.value.findIndex(row => row.id === target);
  if (at < 0) return;
  selected.value = sources.value[0].id;
  void assign(target, at);
});

async function assign(target: number, at: number) {
  if (selected.value == null) return;
  before.value = false;
  if (assignments.value.get(target) === selected.value) assignments.value.delete(target);
  else assignments.value.set(target, selected.value);
  await nextTick();
  stage.value?.showLine(at);
}

function submit() {
  const pairs = Array.from(assignments.value, ([target, source]) => ({ target, source }));
  emit('apply', { action: 'lines', anchor: props.anchor, pairs });
}
</script>

<style scoped>
.layout { display: grid; grid-template-columns: 1fr 1fr; align-items: stretch; margin: 14px -20px 0; }
.preview { min-width: 0; align-self: start; background: var(--spark-stage-bg); }
.switcher { display: flex; gap: 0; padding: 4px 12px 0; border-bottom: 1px solid color-mix(in srgb, var(--spark-stage-text) 14%, transparent); color: var(--spark-stage-text); font-size: 14px; }
.switcher button { flex: 1; opacity: .67; transition: opacity .18s, box-shadow .18s; }
.switcher button[aria-pressed=true] { color: var(--spark-stage-text); box-shadow: inset 0 -2px var(--spark-stage-blue); font-weight: 600; opacity: 1; }
@media (prefers-reduced-motion: reduce) { .switcher button { transition: none; } }
.sync-toggle { display:flex; align-items:center; gap:8px; font-size:14px; cursor:pointer; }
.sync-toggle input { accent-color:var(--spark-revision-mark); }
.lines small { display:block; color:var(--spark-revision-mark); font-size:13px; }
.suggestions { margin-top: 12px; padding-block: 8px; border-block: 1px solid var(--spark-revision-rule); }
.suggestions summary { cursor:pointer; color:var(--spark-revision-mark); }
.suggestions small { font-size:13px; color:var(--spark-text); }
.panel { min-width: 0; padding: 0 20px 16px; }
h3 { font-size: 14px; margin: 18px 0 8px; }
p { font-size: 13px; line-height: 1.6; color: var(--spark-text); margin: 12px 0; }
.lines { max-height: clamp(210px, 29dvh, 340px); overflow: auto; background: var(--spark-revision-paper); border: 1px solid var(--spark-revision-rule); border-radius: 8px; }
button { cursor: pointer; font: inherit; color: inherit; border: 0; background: transparent; padding: 10px; }
button:focus-visible { outline: 2px solid var(--spark-revision-mark); outline-offset: -2px; }
button:disabled { cursor: default; opacity: .62; }
.lines button { width: 100%; display: grid; grid-template-columns: 2em 1fr auto; align-items: center; text-align: left;
  font: 16px/1.6 var(--spark-font); overflow-wrap: anywhere; }
.lines button + button { border-top: 1px solid var(--spark-revision-rule); }
.lines button:enabled:hover { background: var(--spark-revision-wash); }
.lines button[aria-pressed=true] { background: var(--spark-revision-wash); box-shadow: inset 3px 0 var(--spark-revision-mark); }
span { color: var(--spark-text); font: 13px var(--spark-mono); }
del { color: var(--spark-revision-cut); }
ins { display: block; font-weight: 600; color: var(--spark-revision-ink); text-decoration: none; }
.actions { display: flex; gap: 8px; justify-content: flex-end; }
.submit { background: var(--action-paper); color: var(--action-ink); border: 1px solid var(--action-edge); border-radius: 6px; }
[role=alert] { color: var(--spark-revision-cut); }
@media (max-width: 720px) {
  .layout { grid-template-columns: minmax(0, 1fr); }
  .panel { padding: 0 12px 12px; }
}
</style>
