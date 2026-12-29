<template>
  <section class="relocate">
    <strong>{{ t('relocation.title') }}</strong>
    <p>{{ t('relocation.description') }}</p>
    <div class="lines" v-if="edits.length > 1">
      <button v-for="(_, i) in edits" :key="i" :aria-pressed="i === active" :disabled="busy" @click="go(i)">
        {{ i + 1 }} {{ chosen[i] ? '✓' : '' }}
      </button>
    </div>
    <div class="revision">
      <del>{{ edits[active].search }}</del> → <ins>{{ edits[active].replacement }}</ins>
    </div>
    <button v-if="!page && !loading" :disabled="busy" @click="lookup(0)">{{ t('relocation.find') }}</button>
    <p v-if="error" role="alert">{{ t(error) }}</p>
    <p v-if="loading" role="status">{{ t('ideaShelf.busy') }}</p>
    <template v-if="page">
      <p v-if="!page.hits.length">{{ t('relocation.missing') }}</p>
      <div v-else class="matches">
        <button v-for="hit in page.hits" :key="hit.offset" :aria-pressed="chosen[active]?.offset === hit.offset"
          :disabled="busy || loading" @click="toggle(hit)">
          <small>{{ t('relocation.line', { n: hit.line }) }} {{ chosen[active]?.offset === hit.offset ? '✓' : '' }}</small>
          <strong v-if="hit.outline_scene">{{ hit.outline_scene }}</strong>
          <span v-if="hit.previous">{{ hit.previous }}</span>
          <span>{{ hit.before }}<mark>{{ edits[active].search }}</mark>{{ hit.after }}</span>
          <span v-if="hit.following">{{ hit.following }}</span>
        </button>
      </div>
      <button v-if="start" :disabled="busy || loading" @click="lookup(0)">{{ t('relocation.first') }}</button>
      <button v-if="page.next !== null" :disabled="busy || loading" @click="lookup(page.next)">{{ t('relocation.more') }}</button>
    </template>
    <div class="submit" v-if="targets.length">
      <button v-for="target in targets" :key="target.index" :disabled="busy" @click="delete chosen[target.index]">
        {{ target.index + 1 }} → {{ t('relocation.line', { n: chosen[target.index].line }) }} ×
      </button>
      <button :disabled="busy || loading || !!error" @click="emit('send', targets)">
        {{ t('relocation.send', { n: targets.length }) }}
      </button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef } from 'vue';
import { useI18n } from 'vue-i18n';
import { locateChange, type ChangeItem, type TargetHit, type TargetChoice } from '@/services/changes';

const props = defineProps<{ item: ChangeItem; project: string; revision: string; busy: boolean; initialIndex?:number }>();
const emit = defineEmits<{ send: [targets: TargetChoice[]] }>();
const { t } = useI18n();
const edits = computed(() => props.item.proposal.edits);
const active = ref(props.initialIndex!==undefined && edits.value[props.initialIndex] ? props.initialIndex : 0);
const chosen = ref<Record<number, TargetHit>>({});
const targets = computed(() => Object.entries(chosen.value).map(([index, hit]) => ({ index: Number(index), offset: hit.offset })));
const page = shallowRef<Awaited<ReturnType<typeof locateChange>>>();
const loading = ref(false);
const start = ref(0);
const error = ref('');
let request: AbortController | undefined;
onBeforeUnmount(() => request?.abort());

function go(i: number) {
  active.value = i;
  void lookup(0);
}

function toggle(hit: TargetHit) {
  if (chosen.value[active.value]?.offset === hit.offset) delete chosen.value[active.value];
  else chosen.value[active.value] = hit;
}

async function lookup(offset: number) {
  request?.abort();
  request = new AbortController();
  const { signal } = request;
  loading.value = true;
  error.value = '';
  page.value = undefined;
  try {
    const data = await locateChange(props.project, props.item, props.revision, active.value, offset, signal);
    if (signal.aborted) return;
    if (data.base !== props.revision) throw new Error('409');
    page.value = data;
    start.value = offset;
  } catch (e) {
    if (!signal.aborted) error.value = e instanceof Error && e.message === '409' ? 'relocation.changed' : 'relocation.failed';
  } finally {
    if (!signal.aborted) loading.value = false;
  }
}
</script>

<style scoped>
.relocate {
  margin: 10px 0;
  padding: 12px;
  background: linear-gradient(115deg, var(--spark-revision-wash), transparent);
  color: var(--spark-revision-ink);
  overflow-wrap: anywhere;
}
p, small { color: var(--spark-text-muted); }
p { margin: 6px 0; font-size: 14px; }
.lines, .submit { display: flex; flex-wrap: wrap; gap: 6px; margin: 8px 0; }
button {
  padding: 7px 10px;
  cursor: pointer;
  color: var(--spark-revision-mark);
  font: inherit;
  border-radius: 6px;
  border: 1px solid transparent;
}
button:disabled { opacity: .6; cursor: default; }
button:hover, button[aria-pressed=true], .submit button:last-child {
  border-color: var(--spark-revision-rule);
  background: var(--action-paper);
}
.revision { line-height: 1.9; }
ins, mark { text-decoration: none; color: var(--spark-revision-mark); background: var(--spark-revision-wash); }
.matches {
  display: grid;
  gap: 4px;
  grid-template-columns: repeat(auto-fit,minmax(min(240px,100%),1fr));
  max-height: min(38vh, 340px);
  overflow-y: auto;
}
.matches button { text-align: start; line-height: 1.6; border-top-color: var(--spark-revision-rule); }
.matches span { display: block; color: var(--spark-revision-ink); white-space: pre-wrap; }
.matches button[aria-pressed=true] { border-inline-start: 2px solid var(--spark-revision-mark); }
[role=alert] { color: var(--spark-danger); }
</style>
