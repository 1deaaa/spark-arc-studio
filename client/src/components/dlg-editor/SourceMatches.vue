<template>
  <div class="matches">
    <button type="button" :disabled="busy" :aria-expanded="open" @click="open ? close() : load([0])">
      {{ t('sourceAudit.find') }} {{ open ? '−' : '+' }}
    </button>
    <section v-if="open">
      <small>{{ t('sourceAudit.was') }}</small>
      <p>{{ hit.before }}<mark>{{ hit.matched }}</mark>{{ hit.after }}</p>
      <small v-if="loading" role="status">{{ t('excerpt.loading') }}</small>
      <small v-else-if="error" role="alert">{{ t(error) }}</small>
      <template v-else-if="page?.items.length">
        <small>{{ t('sourceAudit.choose') }}</small>
        <button v-for="row in page.items" :key="row.offset" type="button" class="passage"
          :aria-pressed="selected===row" :disabled="busy" @click="selected=row">
          <small>{{ row.display_path }} · {{ t('reviewDesk.location',row) }}</small>
          <span>{{ row.before }}<mark>{{ row.matched }}</mark>{{ row.after }}</span>
        </button>
        <nav v-if="starts.length>1 || page.more">
          <button type="button" v-if="starts.length>1" :disabled="busy" @click="load(starts.slice(0,-1))">← {{ t('sourceAudit.prev') }}</button>
          <button type="button" v-if="page.more" :disabled="busy" @click="load([...starts,page.items.at(-1)!.offset+1])">{{ t('sourceAudit.next') }} →</button>
        </nav>
        <nav v-if="selected">
          <button type="button" :disabled="busy" @click="emit('source',selected)">{{ t('sourceAudit.locate') }}</button>
          <button type="button" :disabled="busy || (hit.offset===selected.offset && hit.revision===selected.revision && hit.path===selected.path)"
            @click="relink">{{ t('sourceAudit.bind') }}</button>
        </nav>
      </template>
      <small v-else>{{ t('sourceAudit.none') }}</small>
    </section>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { findSourceMatches, type SavedExcerpt, type RelinkSource, type SourcePage } from '@/services/excerptDrafts';
import type { NovelHit } from '@/services/novelSearch';

const props=defineProps<{project:string;item:SavedExcerpt;line:number|null;hit:NovelHit;busy:boolean}>();
const emit=defineEmits<{source:[hit:NovelHit];relink:[request:RelinkSource]}>();
const {t}=useI18n();
const open=ref(false);
const loading=ref(false);
const error=ref('');
const page=shallowRef<SourcePage>();
const selected=shallowRef<NovelHit>();
const starts=ref([0]);
let request:AbortController | undefined;

function close(){
  request?.abort();
  open.value=false;
  page.value=selected.value=undefined;
}
watch([()=>props.project,()=>props.item.id,()=>props.item.version,()=>props.line],close,{flush:'sync'});
onBeforeUnmount(close);

async function load(offsets:number[]){
  if(loading.value && open.value || props.busy) return;
  const current=request=new AbortController();
  loading.value=open.value=true;
  selected.value=undefined;
  error.value='';
  try {
    const next=await findSourceMatches(props.project,props.item,props.line,offsets.at(-1)!,
      page.value?.items[0]?.revision,current.signal);
    if(current.signal.aborted) return;
    page.value=next;
    starts.value=offsets;
  } catch(e) {
    if(!current.signal.aborted) error.value=e instanceof Error && e.message==='409'?'excerpt.reviewConflict':'sourceAudit.failed';
  } finally {
    if(request===current) loading.value=false;
  }
}

function relink(){
  if(!selected.value || props.busy) return;
  const {path,unit_id,offset,revision,matched}=selected.value;
  emit('relink',{action:'relink',line:props.line,anchor:{path,unit_id,offset,revision,matched}});
}
</script>

<style scoped>
.matches { margin-top:8px; overflow-wrap:anywhere; }
section { padding:8px 0; border-top:1px solid var(--spark-revision-rule); }
small { display:block; opacity:.8; }
button { font:inherit; color:var(--spark-revision-mark); background:transparent; border:none; cursor:pointer; padding:8px 0; }
p, .passage span { display:block; white-space:pre-wrap; max-height:8em; overflow:auto; margin:4px 0 10px; line-height:1.65; }
.passage { display:block; width:100%; text-align:left; padding:8px 12px; border-inline-start:2px solid var(--spark-revision-rule); color:inherit; }
.passage[aria-pressed=true], .passage:hover { border-color:var(--spark-revision-mark); background:var(--spark-revision-wash); }
mark { background:var(--spark-revision-wash); color:var(--spark-revision-mark); font-weight:bold; }
nav { display:flex; flex-wrap:wrap; justify-content:space-between; gap:6px; }
button:disabled { cursor:default; opacity:.55; }
</style>
