<template>
  <details class="quest-trial">
    <summary><GitFork :size="16"/> {{ t('questTrial.title') }}</summary>
    <small>{{ t('questTrial.scope') }}</small>
    <div class="conditions">
      <label v-for="key in quests" :key="key">
        <span>{{ questName(key) }}</span>
        <select :value="stock[key] ?? ''" @change="edit(key, ($event.target as HTMLSelectElement).value)">
          <option value="">{{ t('questTrial.absent') }}</option>
          <option v-for="(state,i) in questStates" :key="state" :value="i">{{ t('quest.'+state) }}</option>
        </select>
      </label>
    </div>
    <small v-for="([item,n]) in items" :key="item">{{ item }} × {{ n }}</small>
    <div class="controls">
      <button type="button" :disabled="pending" @click="run">
        <Split :size="15"/>{{ t(pending ? 'excerpt.loading' : 'questTrial.check') }}
      </button>
      <button v-if="edited" type="button" @click="reset">{{ t('questTrial.reset') }}</button>
    </div>
    <p v-if="failed" role="alert">{{ t('inventoryTrial.failed') }}</p>
    <div v-if="rows.length" aria-live="polite">
      <article v-for="(row,index) in rows" :key="index">
        <strong>{{ row.choice }}</strong>
        <div v-if="row.task" class="progress">
          {{ questName(row.task.key) }} · {{ stateLabel(row.task.before) }}
          <template v-if="row.task.after !== row.task.before">
            <ArrowRight :size="15"/>{{ stateLabel(row.task.after) }}
          </template>
        </div>
        <p>{{ row.outcome.text }}</p>
        <small v-if="row.outcome.status==='end'"><Check :size="15"/>{{ t('inventoryTrial.complete') }}</small>
        <small v-else-if="row.outcome.status==='event'"><Clock3 :size="15"/>{{ t('quest.waiting',{event:row.outcome.key}) }}</small>
        <small v-else>
          <LockKeyhole :size="15"/>
          {{ quests.includes(row.outcome.key)
            ? t('quest.blocked',{name:questName(row.outcome.key),state:stateLabel(stock[row.outcome.key])})
            : t('differentStart.need',{item:row.outcome.key}) }}
        </small>
        <div class="controls">
          <button type="button" v-if="row.suggestion" @click="retry(row.suggestion)">
            {{ t('questTrial.retry',{value: describe(row.suggestion)}) }}
          </button>
          <button type="button" @click="emit('play',{...stock},index)"><Play :size="14"/>{{ t('questTrial.resume') }}</button>
          <button v-if="!previewOnly" type="button" @click="emit('revise',index)"><PenLine :size="14"/>{{ t('inventoryTrial.revise') }}</button>
        </div>
      </article>
      <button type="button" @click="emit('play',{...stock})"><Play :size="15"/>{{ t('differentStart.try') }}</button>
    </div>
  </details>
</template>

<script setup lang="ts">
import {computed, onBeforeUnmount, ref, shallowRef, watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {ArrowRight, Check, Clock3, GitFork, LockKeyhole, PenLine, Play, Split} from '@lucide/vue';
import {compareQuestPaths, type Stock} from '@/services/playOpening';
import {questName, questStates} from '@/services/questRules';
import type {CompiledExcerpt, StageBranch} from '@/services/excerptScene';

const props = defineProps<{previewOnly?:boolean;draft:CompiledExcerpt; branches:StageBranch[]; initial:Stock; quests:string[]}>();
const emit = defineEmits<{play:[stock:Stock,branch?:number];revise:[index:number]}>();
const {t} = useI18n();
const edited = shallowRef<Stock>();
const stock = computed(() => edited.value ?? props.initial);
const items = computed(() => Object.entries(stock.value).filter(([key]) => !props.quests.includes(key)));
const rows = shallowRef<Awaited<ReturnType<typeof compareQuestPaths>>>([]);
const pending = ref(false);
const failed = ref(false);
let request:AbortController | undefined;

function stateLabel(n?:number) {
  if (n === undefined) return t('questTrial.absent');
  return questStates[n] ? t('quest.'+questStates[n]) : String(n);
}
function describe({key,value}:{key:string;value:number}) {
  return props.quests.includes(key) ? questName(key)+' · '+stateLabel(value) : key+' × '+value;
}
function clear() {
  request?.abort();
  pending.value = failed.value = false;
  rows.value = [];
}
function reset() {
  clear();
  edited.value = undefined;
}
watch([() => props.draft, () => props.initial], reset);
onBeforeUnmount(clear);
function edit(key:string, value:string) {
  clear();
  const next = {...stock.value};
  if (!value) delete next[key];
  else next[key] = Number(value);
  edited.value = next;
}
function retry({key,value}:{key:string;value:number}) {
  edit(key,String(value));
  void run();
}
async function run() {
  if (pending.value) return;
  clear();
  request = new AbortController();
  const {signal} = request;
  pending.value = true;
  try {
    const result = await compareQuestPaths(props.draft,props.branches,stock.value,signal);
    if (!signal.aborted) rows.value = result;
  } catch {
    if (!signal.aborted) failed.value = true;
  } finally {
    if (!signal.aborted) pending.value = false;
  }
}
</script>

<style scoped>
.quest-trial {margin-block:.7em;min-width:0;overflow-wrap:anywhere;color:var(--spark-revision-ink)}
summary,button {cursor:pointer;color:var(--spark-revision-mark)}
svg {vertical-align:middle;flex:none;margin-inline-end:4px}
.conditions {display:grid;gap:8px;grid-template-columns:repeat(auto-fit,minmax(min(100%,12em),1fr));margin-block:.65em}
label {display:grid;gap:4px;align-content:end;min-width:0}
select {font:inherit;min-width:0;padding:6px;border-radius:6px;border:1px solid var(--spark-revision-rule);background:var(--spark-revision-paper);color:inherit}
.controls,.progress {display:flex;align-items:center;gap:4px 10px;flex-wrap:wrap}
button {font:inherit;text-align:start;padding:8px 0;border:0;background:transparent}
button:hover {text-decoration:underline;text-underline-offset:4px}
article {padding:.55em .85em;border-inline-start:2px solid var(--spark-revision-rule);background:linear-gradient(110deg,var(--spark-revision-wash),transparent);margin-block:.45em}
p {max-height:8em;overflow:auto;margin:.35em 0;line-height:1.65}
small,.progress {font-size:.9em;color:var(--spark-text-muted);line-height:1.65}
small {display:block;margin-top:4px}
</style>
