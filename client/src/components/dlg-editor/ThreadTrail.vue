<template>
  <details :open="expanded" @toggle="toggle" class="trail">
    <summary>{{ t('threads.trail') }} · {{ groups.length }}</summary>
    <small>{{ t('threads.trailScope') }}</small>
    <UiSelect :options="options" filterable :value="selected?.seed.id ?? null"
      :placeholder="t('threads.pick')" :disabled="disabled" @update:value="choose" />
    <template v-if="selected">
      <p v-if="failed" role="alert">{{ t('notes.failed') }}</p>
      <UiSpin v-else-if="!trail" />
      <template v-else>
        <small>{{ t('threads.linked',{n:trail.rows.length}) }}</small>
        <button v-if="canEdit && study" class="edit" :disabled="disabled" @click="emit('study',study)">
          <PenLine :size="15" /> {{ t('threads.try',{n:study.pages[0].items.length-1}) }}
        </button>
        <small v-else-if="canEdit">{{ t('threads.repairFirst') }}</small>
        <article v-for="(row,i) in rows" :key="row.note.id" :class="{origin:!i}">
          <small>{{ t(i ? 'storyTime.payoff':'notes.clue') }} · {{ row.note.hit.display_path }}</small>
          <button v-if="row.current" :disabled="disabled" @click="emit('open',row.note.hit)">
            {{ row.note.hit.before }}<mark>{{ row.note.hit.matched }}</mark>{{ row.note.hit.after }}
          </button>
          <template v-else>
            <small>{{ t('threads.oldQuote') }}</small>
            <del>{{ row.note.hit.matched }}</del>
          </template>
          <small v-if="row.current && row.issue">{{ t('threads.'+row.issue) }}</small>
          <button v-if="canEdit" class="edit" :disabled="disabled" @click="emit('edit',row.note)">
            <PenLine :size="13" /> {{ t(i ? 'threads.repair' : 'threads.editSeed') }}
          </button>
        </article>
      </template>
    </template>
  </details>
</template>

<script setup lang="ts">
import {computed, ref, shallowRef, watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {PenLine} from '@lucide/vue';
import {UiSelect, UiSpin} from '@/components/controls';
import {useFileStore} from '../stores/fileStore';
import {threadStudy} from '@/services/revealStudy';
import {verifyNotes} from '@/services/excerptEvidence';
import type {NovelHit, NovelNote} from '@/services/novelSearch';
import {threadTrail, type threadGroups} from '@/utils/novelContinuity';

const props=defineProps<{project:string; groups:ReturnType<typeof threadGroups>; paths:string[]; disabled:boolean; canEdit:boolean}>();
const emit=defineEmits<{open:[hit:NovelHit];edit:[note:NovelNote];study:[session:NonNullable<ReturnType<typeof threadStudy>>]}>();
const active=defineModel<string>('active',{required:true});
const {t}=useI18n();
const files=useFileStore();
const selected=computed(()=>props.groups.find(group=>group.seed.id===active.value));
const expanded=ref(!!selected.value);
const options=computed(()=>props.groups.map(({seed,linked})=>({
  value:seed.id,label:seed.hit.display_path+' · '+seed.hit.matched+' ('+linked.length+')',
})));
function choose(value:string|null) {active.value=value??'';}
function toggle(event:Event) {
  expanded.value=(event.currentTarget as HTMLDetailsElement).open;
  if(!expanded.value) choose(null);
}
const checked=shallowRef<NovelNote[]>();
const failed=ref(false);
watch(selected,async(group,_,onCleanup)=>{
  checked.value=undefined;
  failed.value=false;
  if(!group) return;
  const controller=new AbortController();
  onCleanup(()=>controller.abort());
  try {
    const result=await verifyNotes(props.project,[group.seed,...group.linked],controller.signal);
    if(!controller.signal.aborted) checked.value=result.notes;
  } catch {
    if(!controller.signal.aborted) failed.value=true;
  }
},{immediate:true});
const trail=computed(()=>selected.value && checked.value &&
  threadTrail(selected.value,checked.value,props.paths,files.pathsByUnit));
const study=computed(()=>trail.value?.seed && threadStudy(trail.value.seed.hit,
  trail.value.rows.filter(row=>row.current && !row.issue).map(row=>row.note.hit),props.paths));
const rows=computed(()=>{
  if(!trail.value || !selected.value) return [];
  return [{note:trail.value.seed??selected.value.seed,current:!!trail.value.seed,issue:undefined},...trail.value.rows];
});
</script>

<style scoped>
.trail { line-height:1.7; overflow-wrap:anywhere; }
summary,button { cursor:pointer; color:var(--spark-revision-mark); font:inherit; }
summary { margin:.9em 0; }
small { display:block; color:var(--spark-text-muted); margin:.5em 0; }
article { position:relative; border-inline-start:1px dashed var(--spark-revision-rule); margin-inline-start:.42em; padding:.25em 0 .5em 1em; }
article::before { content:''; position:absolute; inset-inline-start:-.28em; top:1.12em; width:.5em; height:.5em;
  background:var(--spark-revision-mark); border-radius:67% 38% 55% 48%; transform:rotate(32deg); }
.origin { background:linear-gradient(110deg,var(--spark-revision-wash),transparent); }
button { display:block; text-align:start; padding:.2em; background:transparent; border:0; color:inherit; }
button:hover,button:focus-visible,mark { background:var(--spark-revision-wash); color:var(--spark-revision-mark); }
.edit { display:flex; align-items:center; gap:.4em; font-size:.9em; color:var(--spark-revision-mark); }
</style>
