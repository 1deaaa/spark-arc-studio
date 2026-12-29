<template>
  <details class="evidence" @toggle="toggle">
    <summary>{{ t('excerptEvidence.title') }}</summary>
    <template v-if="opened">
      <p v-if="!source">{{ t('excerptEvidence.unbound') }}</p>
      <p v-else-if="pending" role="status">{{ t('excerpt.loading') }}</p>
      <p v-else-if="failed" role="alert">{{ t('notes.failed') }}</p>
      <p v-else-if="!report">{{ t('excerptEvidence.unbound') }}</p>
      <template v-else>
        <small>{{ source.display_path }} · {{ source.line }} · {{ t('excerptEvidence.scope') }}</small>
        <small v-if="report.skipped">{{ t('excerptEvidence.skipped',{count:report.skipped}) }}</small>
        <button v-if="echoes.length" type="button" class="echo" :aria-pressed="tab==='echoes'" @click="tab='echoes'">
          {{ t('excerptEvidence.echoes',{count:echoes.length}) }} →
        </button>
        <div class="sections">
          <button type="button" v-for="key in sections" :key="key" :aria-pressed="tab===key"
            @click="tab=key">{{ t('excerptEvidence.'+key) }} · {{ report.groups[key].length }}</button>
        </div>
        <p v-if="tab==='echoes'">{{ t('excerptEvidence.echoScope') }}</p>
        <p v-if="!selected.length">{{ t('excerptEvidence.empty') }}</p>
        <template v-else>
          <input v-if="selected.length>5 || query" v-model="query" type="search"
            :placeholder="t('excerptEvidence.search')" :aria-label="t('excerptEvidence.search')" />
          <div class="rows">
            <p v-if="!filtered.length">{{ t('excerptEvidence.empty') }}</p>
            <section v-for="note in filtered.slice(0,limit)" :key="note.id">
              <small>{{ note.hit.display_path }} · {{ note.hit.line }}</small>
              <blockquote>{{ note.hit.matched }}</blockquote>
              <button type="button" :aria-expanded="annotation===note.id" @click="annotation=annotation===note.id?'':note.id">
                {{ t('excerptEvidence.annotation') }}
              </button>
              <div v-if="annotation===note.id">
                <div><template v-if="note.moment?.subject">{{ note.moment.subject }} · </template>{{ note.moment ? t('storyTime.'+note.moment.aspect) : t('notes.'+note.kind) }}
                  <small v-if="note.resolved">{{ t('notes.resolved') }}</small>
                </div>
                <p>{{ note.text }}</p>
              </div>
              <button type="button" :disabled="busy" @click="emit('source',note.hit)">{{ t('sourceAudit.locate') }} →</button>
            </section>
            <button type="button" v-if="filtered.length>limit" @click="limit+=8">{{ t('playtest.moreLines') }}</button>
          </div>
        </template>
      </template>
    </template>
  </details>
</template>

<script setup lang="ts">
import {computed,onBeforeUnmount,ref,shallowRef,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {futureEchoes,checkedStoryNotes,excerptEvidence,type CheckedNotes,type Section} from '@/services/excerptEvidence';
import type {NovelHit} from '@/services/novelSearch';
import {useStoryFileOptions} from '@/composables/useStoryFileOptions';
import {useFileStore} from '../stores/fileStore';

const props=defineProps<{project:string;source?:NovelHit;dialogue:string;busy:boolean}>();
const emit=defineEmits<{source:[hit:NovelHit]}>();
const {t}=useI18n();
const files=useFileStore();
const {flatOptions}=useStoryFileOptions(()=>'');
const opened=ref(false);
const pending=ref(false);
const failed=ref(false);
const checked=shallowRef<CheckedNotes>();
const sections=['before','within','later'] as const;
const tab=ref<Section|'echoes'>('before');
const annotation=ref('');
const query=ref('');
const limit=ref(8);
let request:AbortController|undefined;
const report=computed(()=>props.source && checked.value
  ? excerptEvidence(props.source,checked.value,flatOptions.value.map(opt=>opt.value),files.pathsByUnit) : null);
const echoes=computed(()=>futureEchoes(props.dialogue,report.value?.groups.later ?? []));
const selected=computed(()=>tab.value==='echoes' ? echoes.value : report.value?.groups[tab.value] ?? []);
const filtered=computed(()=>{
  const term=query.value.trim().toLowerCase();
  return selected.value.filter(note=>!term || note.hit.matched.toLowerCase().includes(term));
});
function toggle(event:Event){opened.value=(event.currentTarget as HTMLDetailsElement).open;}
watch(query,()=>{limit.value=8;annotation.value='';});
watch(tab,()=>{query.value='';limit.value=8;annotation.value='';});
watch([()=>props.source,()=>props.dialogue],()=>{tab.value='before';query.value='';limit.value=8;annotation.value='';});
watch([opened,()=>props.project,()=>!!props.source],async ([open,project,bound])=>{
  request?.abort();
  checked.value=undefined;
  annotation.value='';
  failed.value=false;
  tab.value='before';
  query.value='';
  if(!open||!bound) return;
  const controller=new AbortController();
  request=controller;
  pending.value=true;
  try {
    const result=await checkedStoryNotes(project,controller.signal);
    if(!controller.signal.aborted) checked.value=result;
  } catch {
    if(!controller.signal.aborted) failed.value=true;
  } finally {if(!controller.signal.aborted) pending.value=false;}
});
onBeforeUnmount(()=>request?.abort());
</script>
<style scoped>
.evidence {padding:7px 0;overflow-wrap:anywhere;border-block:1px dashed var(--spark-revision-rule);}
button,summary {cursor:pointer;font:inherit;color:var(--spark-revision-mark);padding:5px 0;}
button:disabled {opacity:.5;}
.echo {width:100%; text-align:start; margin-block:6px; padding:8px;
  background:linear-gradient(100deg,var(--spark-revision-wash),transparent);border-inline-start:2px solid currentColor;}
section button {margin-inline-end:10px;}
.sections {display:flex;gap:4px 12px;flex-wrap:wrap;}
[aria-pressed=true] {box-shadow:inset 0 -2px currentColor;}
input {width:100%;box-sizing:border-box;padding:6px;border:1px solid var(--spark-revision-rule);background:var(--spark-revision-paper);color:inherit;font:inherit;}
.rows {max-height:35dvh;overflow:auto;}
section {margin:8px 0;padding:8px 10px;background:linear-gradient(105deg,var(--spark-revision-wash),transparent);}
small {display:block;color:var(--spark-text-muted);}
blockquote,p {margin:5px 0;white-space:pre-wrap;}
blockquote {font-size:1rem;}
</style>
