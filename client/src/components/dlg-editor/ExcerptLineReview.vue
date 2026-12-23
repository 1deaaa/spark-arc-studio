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
      <p>{{ t('excerpt.pairHint') }}</p>
      <h3>{{ t('excerpt.selected') }}</h3>
      <div class="lines">
        <button v-for="row in sources" :key="row.id" :disabled="busy" :aria-pressed="selected === row.id"
          @click="selected = row.id">
          <span>{{ row.id + 1 }}</span>{{ row.text }}
        </button>
      </div>
      <h3>{{ t('excerpt.current') }} · {{ t('excerpt.paired', { count: assignments.size }) }}</h3>
      <div class="lines">
        <button v-for="(row, at) in targets" :key="row.id" :disabled="busy || selected == null || item.locked_lines?.includes(row.id)"
          :aria-pressed="assignments.has(row.id)" @click="assign(row.id, at)">
          <span>{{ row.id + 1 }}</span>
          <div>
            <template v-if="assignments.has(row.id)">
              <del>{{ row.text }}</del>
              <ins>{{ lines[assignments.get(row.id)!] }}</ins>
              <small v-if="item.shots?.some(shot => shot.line === row.id)">{{ t('shots.review') }}</small>
            </template>
            <template v-else>{{ row.text }}</template>
          </div>
          <LockKeyhole v-if="item.locked_lines?.includes(row.id)" :aria-label="t('excerpt.lockLines')" :size="16" />
          <Undo2 v-else-if="assignments.get(row.id) === selected" :size="16" />
        </button>
      </div>
      <p v-if="!valid" role="alert">{{ t('excerpt.lineLimit') }}</p>
      <p v-else-if="!preview" role="alert">{{ t('excerpt.error') }}</p>
      <p v-else>{{ t('excerpt.pairScope') }}</p>
      <div class="actions">
        <button :disabled="busy || !assignments.size" @click="assignments.clear(); before = false">{{ t('excerpt.resetLines') }}</button>
        <button class="submit" :disabled="busy || before || !assignments.size || !preview || !valid"
          @click="submit">{{ t('excerpt.applyLines') }}</button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { LockKeyhole, Undo2 } from '@lucide/vue';
import type { Anchor, Review, SavedExcerpt } from '@/services/excerptDrafts';
import type { PresentationPayload } from '@/services/presentationService';
import { compileExcerpt, excerptRows } from '@/services/excerptScene';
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
const targets = computed(() => excerptRows(props.item.text));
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
  if (target == null || sources.value.length !== 1 || props.item.locked_lines?.includes(target)) return;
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
.preview { min-width: 0; align-self: start; background: #162c43; }
.switcher { display: flex; gap: 4px; padding: 8px 12px; color: #b6d9df; font-size: 14px; }
.switcher button { flex: 1; border-radius: 7px; transition: background .18s, color .18s; }
.switcher button[aria-pressed=true] { color: #162c43; background: #93eade; }
.switcher button:first-child[aria-pressed=true] { background: #ffce99; }
@media (prefers-reduced-motion: reduce) { .switcher button { transition: none; } }
.panel { min-width: 0; padding: 0 20px 16px; }
h3 { font-size: 14px; margin: 14px 0 6px; }
p { font-size: 13px; color: #486478; margin: 10px 0; }
.lines { max-height: clamp(175px, 24dvh, 300px); overflow: auto; background: white; border: 1px solid #cad8de; border-radius: 8px; }
button { cursor: pointer; font: inherit; color: inherit; border: 0; background: transparent; padding: 10px; }
button:focus-visible { outline: 2px solid #26756e; outline-offset: -2px; }
button:disabled { cursor: default; opacity: .62; }
.lines button { width: 100%; display: grid; grid-template-columns: 2em 1fr auto; align-items: center; text-align: left;
  font: 16px/1.6 Georgia, 'Songti SC', serif; overflow-wrap: anywhere; }
.lines button + button { border-top: 1px solid #e6edf0; }
.lines button:enabled:hover { background: #edf7f6; }
.lines button[aria-pressed=true] { background: #def3ec; box-shadow: inset 3px 0 #26756e; }
span { color: #456579; font: 13px system-ui; }
del { color: #83483a; }
ins { display: block; color: #13574b; text-decoration: none; }
.actions { display: flex; gap: 8px; justify-content: flex-end; }
.submit { background: #24575e; color: white; border-radius: 6px; }
[role=alert] { color: #a62716; }
@media (max-width: 720px) {
  .layout { grid-template-columns: minmax(0, 1fr); }
  .panel { padding: 0 12px 12px; }
}
</style>
