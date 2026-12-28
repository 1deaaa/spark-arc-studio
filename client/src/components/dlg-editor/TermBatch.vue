<template>
  <button type="button" class="entry" :disabled="busy" :aria-expanded="selecting" @click="selecting=!selecting">
    <Layers :size="16"/>{{ t(selecting?'jointTerms.exit':'jointTerms.enter') }}
  </button>
  <section v-if="selecting">
    <p>{{ t('jointTerms.hint') }}</p>
    <label v-for="row in library" :key="row.id">
      <input type="checkbox" v-model="keys" :value="row.id" :disabled="busy || keys.length>=6 && !keys.includes(row.id)"/>
      <span>{{ row.word }} → {{ row.replacement }}</span><small>{{ row.count }}</small>
    </label>
    <button type="button" class="entry" :disabled="busy || keys.length<2" @click="compare">
      <BookOpenCheck :size="16"/>{{ t('jointTerms.compare',{n:keys.length}) }}
    </button>
    <template v-if="chapters">
      <p role="status">{{ t('jointTerms.summary',{n:ready,total:chapters.length}) }}</p>
      <article v-for="chapter in chapters" :key="chapter.path">
        <b>{{ chapter.path }}</b>
        <small v-if="chapter.kept">{{ t('terms.preserved',{n:chapter.kept}) }}</small>
        <p v-if="chapter.issue">{{ t('jointTerms.'+chapter.issue) }}</p>
        <details v-if="chapter.edits">
          <summary>{{ t('jointTerms.edits',{n:chapter.edits.length}) }}</summary>
          <div v-for="edit in chapter.edits" :key="edit.offset" class="sample">
            <span>{{ edit.search }}</span><span>→</span><ins>{{ edit.replacement }}</ins>
          </div>
        </details>
        <button type="button" v-if="chapter.receipt" :disabled="busy" @click="emit('review',chapter.receipt.request_id)">
          {{ t('reviewDesk.'+chapter.receipt.status) }}
          <small v-if="chapter.receipt.status==='committed'">
            {{ chapter.receipt.selected?.length ?? chapter.edits?.length }}/{{ chapter.edits?.length }}
          </small><ChevronRight :size="14" />
        </button>
        <button type="button" v-else-if="!chapter.issue && chapter.key" :disabled="busy" @click="send(chapter)">
          {{ t('revealStudy.send',{count:chapter.edits?.length}) }}
        </button>
      </article>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { BookOpenCheck, ChevronRight, Layers } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import type { JointChapter, TermSummary, termApi } from '@/services/termSheet';

const props=defineProps<{library:TermSummary[];busy:boolean;reviewing:boolean}>();
const emit=defineEmits<{run:[task:(api:ReturnType<typeof termApi>)=>Promise<void>];review:[request:string]}>();
const selecting=defineModel<boolean>('selecting',{required:true});
const {t}=useI18n();
const keys=ref<string[]>([]);
const chapters=ref<JointChapter[]>();
const ready=computed(()=>chapters.value?.filter(c=>!c.issue && !c.receipt).length ?? 0);

watch(keys,()=>{chapters.value=undefined;});
watch(()=>props.reviewing,(next,prev)=>{if (prev && !next && selecting.value && chapters.value) compare();});

function compare() {
  if (props.busy || keys.value.length<2) return;
  const selected=keys.value;
  chapters.value=undefined;
  emit('run',async api=>{
    const result=await api.compare(selected);
    if (keys.value===selected) chapters.value=result.items;
  });
}

function send(chapter:JointChapter) {
  const key=chapter.key;
  if (!key || props.busy || chapter.receipt || chapter.issue) return;
  emit('run',async api=>{chapter.receipt=await api.sendChapter(keys.value,key);});
}
</script>

<style scoped>
section {font-size:.95em;line-height:1.7;overflow-wrap:anywhere}
button,summary {color:var(--spark-revision-mark);cursor:pointer;font:inherit}
button {display:inline-flex;align-items:center;gap:7px;padding:7px 9px;border:none;border-radius:6px;background:transparent}
button:disabled {opacity:.5;cursor:default}
.entry,button:enabled:hover {background:linear-gradient(100deg,var(--spark-revision-wash),transparent)}
label {display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:center;gap:10px;padding:9px 6px;cursor:pointer}
input {accent-color:var(--spark-revision-mark)}
article {border-top:1px solid var(--spark-revision-rule);padding:12px 0}
b,small {display:block}
small {color:var(--spark-text-muted)}
p {margin:8px 0}
.sample {display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);gap:12px;padding:5px 0}
ins {color:var(--spark-revision-mark);text-underline-offset:4px}
</style>
