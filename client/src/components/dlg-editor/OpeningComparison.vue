<template>
  <section class="compare">
    <button type="button" class="ask" :disabled="pending" @click="compare">
      <Split :size="16" />{{ t(pending ? 'excerpt.loading' : rows.length ? 'inventoryTrial.again' : 'differentStart.compare') }}
    </button>
    <p v-if="failed" role="alert">{{ t('inventoryTrial.failed') }}</p>
    <div v-if="rows.length" aria-live="polite">
      <small>{{ t('differentStart.scope') }}</small>
      <article v-for="(row,branch) in rows" :key="branch">
        <h4>{{ row.choice }}</h4>
        <div class="readings">
          <div v-for="(outcome,index) in row.outcomes" :key="index" :class="{current:mode===index}">
            <button type="button" :title="t('differentStart.try')" :aria-label="t('differentStart.try')+' · '+options[index].label"
              @click="emit('play',index)">
              <Play :size="14"/>{{ options[index].label }}
            </button>
            <p>{{ outcome.text }}</p>
            <small v-if="outcome.status==='end'"><Check :size="15"/>{{ t('inventoryTrial.complete') }}</small>
            <small v-else-if="outcome.status==='event'"><Clock3 :size="15"/>{{ t('quest.waiting',{event:outcome.key}) }}</small>
            <small v-else><LockKeyhole :size="15"/>{{ quests.includes(outcome.key)
              ? t('differentStart.task',{name:questName(outcome.key)})
              : t('differentStart.need',{item:outcome.key}) }}</small>
          </div>
        </div>
        <button type="button" v-if="!previewOnly && row.outcomes.some(outcome=>outcome.status!=='end')" @click="emit('revise',branch)">
          <PenLine :size="14"/>{{ t('inventoryTrial.revise') }}
        </button>
      </article>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Check, Clock3, LockKeyhole, PenLine, Play, Split } from '@lucide/vue';
import type { CompiledExcerpt } from '@/services/excerptScene';
import { compareOpenings, type OpeningVariant } from '@/services/playOpening';
import { questName } from '@/services/questRules';

const props=defineProps<{previewOnly?:boolean;draft:CompiledExcerpt;options:OpeningVariant[];mode:number;quests:string[]}>();
const emit=defineEmits<{play:[index:number];revise:[index:number]}>();
const {t}=useI18n();
const rows=shallowRef<Awaited<ReturnType<typeof compareOpenings>>>([]);
const pending=ref(false);
const failed=ref(false);
let current:AbortController | undefined;
function clear() {
  current?.abort();
  rows.value=[];
  failed.value=pending.value=false;
}
watch([()=>props.draft,()=>props.options],clear);
onBeforeUnmount(clear);

async function compare() {
  if (pending.value) return;
  clear();
  current=new AbortController();
  const {signal}=current;
  pending.value=true;
  try {
    const readings=await compareOpenings(props.draft,props.options,signal);
    if (!signal.aborted) rows.value=readings;
  } catch {
    if (!signal.aborted) failed.value=true;
  } finally {
    if (!signal.aborted) pending.value=false;
  }
}
</script>

<style scoped>
.compare {margin-block:10px;color:var(--spark-revision-ink);overflow-wrap:anywhere}
button,small {display:flex;align-items:center;gap:6px}
button {border:0;background:none;color:var(--spark-revision-mark);font:inherit;font-size:.92em;text-align:start;
  padding:5px 0;cursor:pointer}
button:disabled {cursor:wait}
button:hover {text-decoration:underline;text-underline-offset:4px}
svg {flex:none}
.ask {font-size:1em}
h4 {margin:12px 0 6px;letter-spacing:.025em}
small {font-size:.88em;line-height:1.55;color:var(--spark-text-muted)}
.readings {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,13em),1fr));gap:8px}
.readings>div {padding:4px 12px 10px;border-inline-start:1px solid var(--spark-revision-rule)}
.readings .current {border-color:var(--spark-primary);background:linear-gradient(108deg,var(--spark-revision-wash),transparent 91%)}
p {margin:4px 0;line-height:1.7;max-height:9em;overflow:auto}
</style>
