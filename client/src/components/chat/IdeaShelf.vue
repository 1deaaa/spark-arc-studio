<template>
  <div class="shelf">
    <div class="bar">
      <button :disabled="!scope || busy" :aria-expanded="!!items" @click="browse">
        <Library :size="15" />{{ t('ideaShelf.library') }}
      </button>
      <span v-if="version">v{{ version }}{{ dirty ? ' •' : '' }}</span>
      <button class="save" :disabled="!scope || busy || !content.seed.trim() || (!!version && !dirty)" @click="save(false)">
        <Save :size="15" />{{ t(busy ? 'ideaShelf.busy' : version ? 'ideaShelf.update' : 'ideaShelf.save') }}
      </button>
      <button v-if="version || conflict" :disabled="!scope || busy || !content.seed.trim()" @click="save(true)">
        {{ t('ideaShelf.copy') }}
      </button>
    </div>
    <p v-if="status" role="status">{{ t(status) }}</p>
    <section class="entries" v-if="items" :aria-label="t('ideaShelf.library')">
      <div class="finder">
        <small>{{ project }} · {{ t('ideaShelf.private') }} · {{ matches.length }} / {{ items.length }}</small>
        <input v-if="items.length>3" type="search" v-model="query"
          :placeholder="t('ideaShelf.search')" :aria-label="t('ideaShelf.search')" />
      </div>
      <p v-if="!items.length">{{ t('ideaShelf.empty') }}</p>
      <p v-else-if="!matches.length">{{ t('ideaShelf.noMatch') }}</p>
      <article v-for="{item,excerpt} in matches" :key="item.id">
        <button type="button" class="entry" :aria-expanded="picked===item.id"
          @click="picked=picked===item.id?'':item.id">
          <span>v{{ item.version }}</span>
          <strong>{{ item.seed }}</strong>
          <small v-if="item.id===id && version">{{ t(item.version===version?'ideaShelf.current':'ideaShelf.changed') }}</small>
          <small>{{ excerpt }}</small>
        </button>
        <div v-if="picked===item.id" class="leaf">
          <button type="button" :disabled="!scope || busy" @click="choose(item)">{{ t('ideaShelf.open') }}</button>
          <b>{{ item.scene }}</b>
          <p>{{ item.seed }}</p>
          <p v-if="item.novel && item.novel!==item.seed">{{ item.novel }}</p>
          <details v-if="item.dialogue || item.fork || item.intent">
            <summary>{{ t('ideaStage.script') }} · {{ t('ideaStage.game') }}</summary>
            <p v-if="item.dialogue">{{ item.dialogue }}</p>
            <template v-if="item.fork">
              <p v-for="(branch,index) in item.branches" :key="index">{{ branch.label }} → {{ branch.outcome }}</p>
            </template>
            <p v-if="item.intent">{{ item.intent }}</p>
          </details>
        </div>
      </article>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Library, Save } from '@lucide/vue';
import { newRequestId } from '@/utils/requestId';
import { listIdeas, saveIdea, type IdeaContent, type SavedIdea } from '@/services/ideaDrafts';

const props = defineProps<{ content: IdeaContent; temporary?:boolean; project: string; scope: string }>();
const emit = defineEmits<{ load: [item: SavedIdea] }>();
const { t } = useI18n();
const controller = new AbortController();
onBeforeUnmount(() => controller.abort());
const id = ref(newRequestId());
const version = ref(0);
const serialized = computed(() => JSON.stringify(props.content));
const baseline = ref(serialized.value);
const dirty = computed(() => baseline.value !== serialized.value);
const items = shallowRef<SavedIdea[]>();
const query=ref('');
const picked=ref('');
watch(items,()=>{query.value='';picked.value='';});
const matches=computed(()=>{
  const term=query.value.trim().toLowerCase();
  return (items.value??[]).flatMap(item=>{
    const fallback=(item.novel||item.dialogue||item.scene||'').slice(0,90);
    if(!term) return [{item,excerpt:fallback}];
    const fields=[item.scene,item.speaker,item.novel,item.dialogue,item.intent,
      ...(item.fork?item.branches.flatMap(branch=>[branch.label,branch.outcome]):[]),item.seed];
    for(const value of fields){
      if(!value) continue;
      const at=value.toLowerCase().indexOf(term);
      if(at<0)continue;
      return [{item,excerpt:(at>14?'…':'')+value.slice(Math.max(0,at-14),at+term.length+42)}];
    }
    return [];
  });
});
const busy = ref(false);
const status = ref('');
const conflict = ref(false);
watch(serialized, () => {
  if (!conflict.value) status.value = '';
});

async function browse() {
  if (!props.scope) return;
  if (items.value) {
    items.value = undefined;
    return;
  }
  busy.value = true;
  try {
    items.value = await listIdeas(props.project, controller.signal, props.scope);
  } catch (e) {
    status.value = e instanceof Error && e.message === '412' ? 'writingScope.changed' : 'ideaShelf.failed';
  } finally {
    busy.value = false;
  }
}

function choose(item: SavedIdea) {
  if ((props.temporary || dirty.value) && !window.confirm(t(props.temporary?'ideaShelf.localDiscard':'ideaShelf.discard'))) return;
  copyId = undefined;
  id.value = item.id;
  version.value = item.version;
  const { seed, novel, dialogue, speaker, fork, branches } = item;
  baseline.value = JSON.stringify({ scene: item.scene || t('excerpt.scene'), intent: item.intent ?? '', seed, novel, dialogue, speaker, fork, branches });
  conflict.value = false;
  status.value = '';
  items.value = undefined;
  emit('load', item);
}

let copyId: string | undefined;
async function save(copy: boolean) {
  if (!props.scope || busy.value) return;
  busy.value = true;
  const snapshot = serialized.value;
  const target = copy ? (copyId ??= newRequestId()) : id.value;
  try {
    const saved = await saveIdea(props.project, target, copy ? 0 : version.value, props.content, controller.signal, props.scope);
    copyId = undefined;
    id.value = saved.id;
    version.value = saved.version;
    baseline.value = snapshot;
    items.value = undefined;
    conflict.value = false;
    status.value = dirty.value ? 'ideaShelf.newer' : 'ideaShelf.saved';
  } catch (e) {
    const code = e instanceof Error ? e.message : '';
    conflict.value = code === '409';
    if (conflict.value && copy) copyId = undefined;
    status.value = code === '412' ? 'writingScope.changed' : conflict.value ? 'ideaShelf.conflict' : code === '422' ? 'ideaShelf.limit' : 'ideaShelf.failed';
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
.entries .entry { display: grid; width: 100%; grid-template-columns: 3em minmax(0,1fr); text-align: left;
  border: none; border-bottom: 1px solid var(--spark-revision-rule); border-radius: 0; }
.finder {display:grid;gap:6px;position:sticky;top:0;background:var(--spark-revision-paper);padding:5px 0}
.finder small {grid-column:1}
.finder input {min-width:0;width:100%;padding:6px 9px;font:inherit;font-size:16px;color:inherit;
  border:1px solid var(--spark-revision-rule);border-radius:6px;background:transparent}
.entry[aria-expanded=true],.leaf {background:linear-gradient(112deg,var(--spark-revision-wash),transparent)}
.leaf {padding:8px 12px;overflow-wrap:anywhere;font-size:15px;line-height:1.75}
.leaf p {white-space:pre-wrap}
.leaf button {margin:0 0 10px auto}
.leaf summary {cursor:pointer;color:var(--spark-revision-mark)}
.entries button:hover { background: var(--spark-revision-wash); }
small { grid-column: 2; font-size: 12px; color: var(--spark-text); }
strong, small { overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
</style>
