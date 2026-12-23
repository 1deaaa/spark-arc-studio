<template>
  <div class="shelf">
    <div class="bar">
      <button :disabled="busy" :aria-expanded="!!items" @click="browse">
        <Library :size="15" />{{ t('ideaShelf.library') }}
      </button>
      <span v-if="version">v{{ version }}{{ dirty ? ' •' : '' }}</span>
      <button class="save" :disabled="busy || (!!version && !dirty)" @click="save(false)">
        <Save :size="15" />{{ t(busy ? 'ideaShelf.busy' : version ? 'ideaShelf.update' : 'ideaShelf.save') }}
      </button>
      <button v-if="version || conflict" :disabled="busy" @click="save(true)">
        {{ t('ideaShelf.copy') }}
      </button>
    </div>
    <p v-if="status" role="status">{{ t(status) }}</p>
    <section class="entries" v-if="items" :aria-label="t('ideaShelf.library')">
      <small>{{ project }} · {{ t('ideaShelf.private') }}</small>
      <p v-if="!items.length">{{ t('ideaShelf.empty') }}</p>
      <button v-for="item in items" :key="item.id" :disabled="busy" @click="choose(item)">
        <span>v{{ item.version }}</span>
        <strong>{{ item.seed }}</strong>
        <small>{{ item.novel || item.dialogue }}</small>
        <small v-if="item.fork">{{ item.branches.map(b => b.label).join(' / ') }}</small>
      </button>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Library, Save } from '@lucide/vue';
import { newRequestId } from '@/utils/requestId';
import { listIdeas, saveIdea, type IdeaContent, type SavedIdea } from '@/services/ideaDrafts';

const props = defineProps<{ content: IdeaContent; project: string }>();
const emit = defineEmits<{ load: [item: SavedIdea] }>();
const { t } = useI18n();
const controller = new AbortController();
onBeforeUnmount(() => controller.abort());
let id = newRequestId();
const version = ref(0);
const serialized = computed(() => JSON.stringify(props.content));
const baseline = ref(serialized.value);
const dirty = computed(() => baseline.value !== serialized.value);
const items = shallowRef<SavedIdea[]>();
const busy = ref(false);
const status = ref('');
const conflict = ref(false);
watch(serialized, () => {
  if (!conflict.value) status.value = '';
});

async function browse() {
  if (items.value) {
    items.value = undefined;
    return;
  }
  busy.value = true;
  try {
    items.value = await listIdeas(props.project, controller.signal);
  } catch {
    status.value = 'ideaShelf.failed';
  } finally {
    busy.value = false;
  }
}

function choose(item: SavedIdea) {
  if (dirty.value && !window.confirm(t('ideaShelf.discard'))) return;
  copyId = undefined;
  id = item.id;
  version.value = item.version;
  const { seed, novel, dialogue, speaker, fork, branches } = item;
  baseline.value = JSON.stringify({ seed, novel, dialogue, speaker, fork, branches });
  conflict.value = false;
  status.value = '';
  items.value = undefined;
  emit('load', item);
}

let copyId: string | undefined;
async function save(copy: boolean) {
  if (busy.value) return;
  busy.value = true;
  const snapshot = serialized.value;
  const target = copy ? (copyId ??= newRequestId()) : id;
  try {
    const saved = await saveIdea(props.project, target, copy ? 0 : version.value, props.content, controller.signal);
    copyId = undefined;
    id = saved.id;
    version.value = saved.version;
    baseline.value = snapshot;
    items.value = undefined;
    conflict.value = false;
    status.value = dirty.value ? 'ideaShelf.newer' : 'ideaShelf.saved';
  } catch (e) {
    const code = e instanceof Error ? e.message : '';
    conflict.value = code === '409';
    if (conflict.value && copy) copyId = undefined;
    status.value = conflict.value ? 'ideaShelf.conflict' : code === '422' ? 'ideaShelf.limit' : 'ideaShelf.failed';
  } finally {
    busy.value = false;
  }
}
</script>

<style scoped>
.shelf { font-size: 13px; margin: 14px 0; }
.bar { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
button { background: transparent; font: inherit; color: inherit; cursor: pointer; padding: 7px 9px;
  border: 1px solid var(--spark-revision-rule); border-radius: var(--spark-radius-sm); display: flex; gap: 6px; align-items: center; }
button:enabled:hover, button:focus-visible { outline: 1px solid var(--spark-revision-mark); }
button:disabled { opacity: .6; cursor: default; }
.save { margin-inline-start: auto; background: var(--spark-revision-wash); }
span { font: 12px var(--spark-mono); color: var(--spark-revision-mark); }
p { margin: 8px 0; }
.entries { padding-top: 10px; max-height: 32dvh; overflow: auto; }
.entries button { display: grid; width: 100%; grid-template-columns: 3em minmax(0,1fr); text-align: left;
  border: none; border-bottom: 1px solid var(--spark-revision-rule); border-radius: 0; }
.entries button:hover { background: var(--spark-revision-wash); }
small { grid-column: 2; font-size: 12px; color: var(--spark-text); }
strong, small { overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
</style>
