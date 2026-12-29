<template>
  <div class="files">
    <button type="button" :disabled="busy" @click="search(true)">
      <Search :size="14"/>{{ t(searched ? 'voiceEdit.again':'voiceEdit.other') }}
    </button>
    <small v-if="busy" role="status">{{ t('excerpt.loading') }}</small>
    <p v-if="error" role="alert">{{ t(error) }}</p>
    <template v-if="searched">
      <small>{{ t('voiceEdit.found',{ n:files.length, skipped }) }}</small>
      <div class="results">
        <button type="button" v-for="file in files" :key="file.path" :disabled="busy"
          :aria-pressed="file.path===target?.path" @click="load(file)">
          {{ file.display_path }}
          <small v-if="duplicates.has(file.display_path)">· {{ file.unit_id?.slice(0,8) }}</small>
          <small v-if="sent.has(file.path)">{{ t('voiceEdit.sent') }}</small>
        </button>
      </div>
      <button type="button" v-if="cursor" :disabled="busy" @click="search(false)">{{ t('voiceEdit.moreFiles') }}</button>
    </template>
    <div v-if="target" class="current">
      <b>{{ t('voiceEdit.target',{ name:target.name }) }}</b>
      <button type="button" :disabled="busy" @click="emit('pick',undefined)">{{ t('voiceEdit.back') }}</button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Search } from '@lucide/vue';
import { searchManuscripts, type ManuscriptHit } from '@/services/novelSearch';
import { fetchStoryFile } from '@/services/storyService';
import { parseArc } from '@/services/arcParser';

export type SpeakerFile = { name:string; path:string; unit_id:string; base:string; scenes:ReturnType<typeof parseArc> };
type Hit = Pick<ManuscriptHit,'path'|'display_path'|'unit_id'|'revision'>;
const props=defineProps<{ project:string; current:string; speaker:string; word:string; target?:SpeakerFile; receipt:string }>();
const emit=defineEmits<{pick:[file:SpeakerFile|undefined]}>();
const {t}=useI18n();
const files=shallowRef<Hit[]>([]);
const duplicates=computed(()=>{
  const seen=new Set<string>(), repeated=new Set<string>();
  for(const file of files.value){
    if(seen.has(file.display_path)) repeated.add(file.display_path);
    seen.add(file.display_path);
  }
  return repeated;
});
const sent=ref(new Set<string>());
const cursor=ref('');
const skipped=ref(0);
const searched=ref(false);
const busy=ref(false);
const error=ref('');
let controller:AbortController|undefined;
watch(()=>props.receipt,id=>{ if(id && props.target) sent.value.add(props.target.path); });
function clear(){
  controller?.abort();
  controller=undefined;
  files.value=[];
  sent.value.clear();
  error.value=cursor.value='';
  skipped.value=0;
  busy.value=searched.value=false;
  emit('pick',undefined);
}
watch([()=>props.project,()=>props.current,()=>props.word,()=>props.speaker],clear,{flush:'sync'});
onBeforeUnmount(()=>controller?.abort());
async function search(fresh:boolean){
  if(busy.value) return;
  if(fresh) clear();
  const active=controller=new AbortController();
  busy.value=true;
  error.value='';
  try {
    const page=await searchManuscripts(props.project,props.word,cursor.value || '0:0',active.signal,{scope:'arc'});
    if(active.signal.aborted) return;
    const byPath=new Map(files.value.map(file=>[file.path,file]));
    for(const {path,display_path,unit_id,revision,arc} of page.items){
      if(arc?.kind!=='dialogue' || arc.speaker!==props.speaker ||
        [path,display_path].includes(props.current) || byPath.has(path)) continue;
      byPath.set(path,{path,display_path,unit_id,revision});
    }
    files.value=[...byPath.values()];
    skipped.value+=page.skipped.length;
    cursor.value=page.next_cursor ?? '';
    searched.value=true;
  } catch {
    if(!active.signal.aborted) error.value='reviewDesk.failed';
  } finally { if(!active.signal.aborted) busy.value=false; }
}
async function load(file:Hit){
  if(busy.value) return;
  const active=controller=new AbortController();
  busy.value=true;
  error.value='';
  try {
    const data=await fetchStoryFile(props.project,file.path);
    if(active.signal.aborted) return;
    if(!file.unit_id || data.format!=='arc' || data.revision!==file.revision || data.unit_id!==file.unit_id) {
      error.value='reviewDesk.stale';
      return;
    }
    if(data.edit_issue || data.edit_issues?.length) {
      error.value='routeReplay.invalidEdit';
      return;
    }
    emit('pick',{name:file.display_path,path:file.path,unit_id:file.unit_id,base:file.revision,scenes:parseArc(data.content)});
  } catch {
    if(!active.signal.aborted) error.value='reviewDesk.failed';
  } finally { if(!active.signal.aborted) busy.value=false; }
}
</script>

<style scoped>
.files { border-block:1px dashed var(--spark-revision-rule);padding-block:6px }
.results { max-height:24dvh;overflow:auto }
button { display:flex;gap:6px;align-items:center;min-height:36px;color:var(--spark-revision-mark);cursor:pointer;flex-wrap:wrap;text-align:start;overflow-wrap:anywhere }
.results button { width:100%;padding-inline:6px }
button[aria-pressed=true],.current { background:linear-gradient(100deg,var(--spark-revision-wash),transparent) }
.current { padding:6px;overflow-wrap:anywhere }
small { display:block;color:var(--spark-text-muted) }
</style>
