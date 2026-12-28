<template>
  <details class="identity">
    <summary>{{ t('identityStudy.title') }} <small v-if="groups.size">· {{ groups.size }}</small></summary>
    <p>{{ t('identityStudy.guide') }}</p>
    <template v-if="group">
      <select :value="group.subject" :disabled="busy" :aria-label="t('storyTime.subject')"
        @change="selected=($event.target as HTMLSelectElement).value">
        <option v-for="[subject,entries] in groups" :key="subject" :value="subject">{{ subject }} · {{ entries.length }}</option>
      </select>
      <p v-if="shared.length" class="warning">{{ t('identityStudy.shared') }} {{ shared.join('、') }}</p>
      <button v-if="canEdit && group.notes.length>1" class="trial" :disabled="disabled || busy" @click="study">
        <Eclipse :size="16"/> {{ t(busy?'identityStudy.locating':'identityStudy.try') }}
      </button>
      <p v-if="error" role="alert">{{ t(error) }}</p>
      <ol>
        <li v-for="note in group.notes.slice(0,limit)" :key="note.id">
          <button :disabled="disabled || busy" @click="emit('open',note.hit)">
            <small>{{ t('storyTime.'+note.moment?.aspect) }} · {{ note.hit.display_path }}</small>
            <span>{{ note.hit.before }}<mark>{{ note.hit.matched }}</mark>{{ note.hit.after }}</span>
            <em>{{ note.text }}</em>
          </button>
          <button v-if="canEdit" class="edit" :disabled="disabled || busy" @click="emit('edit',note)">{{ t('notes.edit') }}</button>
        </li>
      </ol>
      <button v-if="limit<group.notes.length" @click="limit+=16">{{ t('novelSearch.more') }}</button>
    </template>
  </details>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Eclipse } from '@lucide/vue';
import { locateNotes, type NovelNote, type NovelHit } from '@/services/novelSearch';
import { identityGroups, identityStudy } from '@/services/revealStudy';
const props = defineProps<{project:string; notes:NovelNote[]; paths:string[]; disabled:boolean; canEdit:boolean}>();
const emit = defineEmits<{open:[hit:NovelHit]; edit:[note:NovelNote]; study:[session:ReturnType<typeof identityStudy>]}>();
const {t} = useI18n();
const groups = computed(()=>identityGroups(props.notes));
const selected = ref('');
const group = computed(()=>{
  const subject = groups.value.has(selected.value) ? selected.value : groups.value.keys().next().value;
  return subject ? {subject,notes:groups.value.get(subject)!} : null;
});
const shared = computed(()=>{
  const other = new Set<string>();
  for (const [subject,notes] of groups.value) {
    if (subject!==group.value?.subject) notes.forEach(n=>other.add(n.hit.matched));
  }
  return [...new Set(group.value?.notes.map(n=>n.hit.matched).filter(word=>other.has(word)))];
});
const limit=ref(16);
const busy=ref(false);
const error=ref('');
const controller=new AbortController();
watch(group,()=>{limit.value=16; error.value='';});
onBeforeUnmount(()=>controller.abort());

async function study() {
  const current = group.value;
  if (!current || busy.value) return;
  busy.value=true;
  error.value='';
  try {
    // 同章其他主体也可能圈中了这句话的一部分，定位时一起核对。
    const paths=new Set(current.notes.map(note=>note.hit.path));
    const related=[...groups.value.values()].flat().filter(note=>paths.has(note.hit.path));
    const locations=await locateNotes(props.project,related,controller.signal);
    if (!controller.signal.aborted && current===group.value)
      emit('study',identityStudy(current.subject,related,locations,props.paths));
  } catch (e) {
    if (!controller.signal.aborted) error.value=e instanceof Error && e.message==='409'?'notes.conflict':'notes.failed';
  } finally { busy.value=false; }
}
</script>

<style scoped>
.identity { padding:10px 0; border-block:1px dashed var(--spark-revision-rule); }
summary,.trial,mark { color:var(--spark-revision-mark); }
summary { cursor:pointer; padding:4px 0; }
p,small,em,.edit { color:var(--spark-text-muted); font-size:.9em; }
.warning,[role=alert] { color:var(--spark-revision-cut); }
select,button { display:block; font:inherit; border:0; background:none; color:inherit; cursor:pointer; text-align:start; }
select { max-width:100%; background:var(--spark-revision-paper); padding:6px; }
button { overflow-wrap:anywhere; padding:6px 0; }
button:disabled { cursor:default; opacity:.6; }
button:hover:not(:disabled) { color:var(--spark-revision-mark); }
.trial { display:flex; gap:8px; align-items:center; margin:8px 0; padding:8px; background:linear-gradient(110deg,var(--spark-revision-wash),transparent); }
ol { padding-inline-start:14px; border-inline-start:1px solid var(--spark-revision-rule); }
li::marker { color:var(--spark-revision-mark); content:'◇  '; }
span,em { display:block; margin:4px 0; white-space:pre-wrap; }
mark { background:var(--spark-revision-wash); }
</style>
