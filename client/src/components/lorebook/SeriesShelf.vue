<template>
  <details class="shelf" @toggle="toggle">
    <summary><LibraryBig :size="16" />{{ t('seriesShelf.title') }}</summary>
    <template v-if="shown">
      <small>{{ t('seriesShelf.scope') }}</small>
      <div class="tools">
        <button v-if="!incoming" type="button" :disabled="busy || !snapshot" @click="publish">
          <BookPlus :size="15"/>{{ t('seriesShelf.save',{n:count}) }}
        </button>
        <button type="button" :disabled="busy" @click="refresh">{{ t('seriesShelf.refresh') }}</button>
      </div>
      <p v-if="message" role="status">{{ t(message) }}</p>
      <p v-else-if="busy">{{ t('excerpt.loading') }}</p>
      <small v-else-if="!versions.length">{{ t('seriesShelf.empty') }}</small>
      <div class="versions">
        <article v-for="row in versions" :key="row.id">
          <b>{{ row.series }} · {{ row.edition }} <small>{{ t('seriesShelf.items',{n:row.count}) }}</small></b>
          <div v-if="removing===row.id" class="tools">
            <small>{{ t('seriesShelf.warning') }}</small>
            <button type="button" :disabled="busy" @click="removing=''">{{ t('common.cancel') }}</button>
            <button type="button" :disabled="busy" @click="remove(row)">{{ t('seriesShelf.confirm') }}</button>
          </div>
          <div v-else class="tools">
            <button type="button" :disabled="busy" @click="select(row,false)">{{ t('seriesShelf.open') }}</button>
            <button v-if="incoming && row.series===incoming.series && row.edition!==incoming.edition"
              type="button" :disabled="busy" @click="select(row,true)">{{ t('seriesShelf.compare') }}</button>
            <button type="button" :disabled="busy" @click="removing=row.id">{{ t('seriesShelf.remove') }}</button>
          </div>
        </article>
      </div>
    </template>
  </details>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { LibraryBig, BookPlus } from '@lucide/vue';
import { getUserId } from '@/services/apiClient';
import { publishWorld, readEdition, shelfCatalog, withdrawWorld, type Edition } from '@/services/seriesShelf';
import type { SeriesWorld } from '@/services/seriesWorld';

const props=defineProps<{epoch:number;snapshot:string;count:number;incoming?:SeriesWorld}>();
const emit=defineEmits<{read:[world:SeriesWorld,asBase:boolean]}>();
const {t}=useI18n();
const versions=shallowRef<Edition[]>([]);
const shown=ref(false);
const busy=ref(false);
const removing=ref('');
const message=ref('');
let generation=0;
function reset(){
  generation++;
  busy.value=false;
  removing.value=message.value='';
}
watch([()=>props.incoming,()=>props.epoch],reset,{flush:'sync'});
onBeforeUnmount(reset);

async function run<T>(request:()=>Promise<T>, done:(result:T)=>void) {
  if(busy.value) return;
  const token=++generation;
  const user=getUserId();
  message.value='';
  busy.value=true;
  try {
    const result=await request();
    if(token===generation && user===getUserId()) done(result);
  } catch(e) {
    if(token!==generation) return;
    const code=e instanceof Error ? e.message : '';
    message.value=code==='409'?'seriesShelf.conflict':code==='413'?'seriesShelf.full':
      code==='404'?'seriesShelf.gone':'seriesShelf.failed';
  } finally {
    if(token===generation) {
      if(user!==getUserId()) versions.value=[];
      busy.value=false;
    }
  }
}
function toggle(event:Event){
  shown.value=(event.target as HTMLDetailsElement).open;
  reset();
  versions.value=[];
  if(shown.value) refresh();
}
function refresh(){
  removing.value='';
  return run(shelfCatalog,rows=>{versions.value=rows;});
}
function publish(){
  if(!props.snapshot || props.incoming) return;
  return run(()=>publishWorld(props.snapshot),rows=>{
    versions.value=rows;
    message.value='seriesShelf.saved';
  });
}
function select(row:Edition,asBase:boolean){
  removing.value='';
  return run(()=>readEdition(row.id),world=>emit('read',world,asBase));
}
function remove(row:Edition){
  if(removing.value!==row.id) return;
  return run(()=>withdrawWorld(row.id),rows=>{
    versions.value=rows;
    removing.value='';
    message.value='seriesShelf.removed';
  });
}
</script>

<style scoped>
.shelf {padding-block:8px;border-block:1px solid var(--spark-revision-rule);margin-bottom:12px;overflow-wrap:anywhere}
summary,button,.tools {display:flex;align-items:center;gap:7px;flex-wrap:wrap}
summary,button {cursor:pointer;color:var(--spark-revision-mark);min-height:36px}
small {color:var(--spark-text-muted);line-height:1.65}
button {padding-inline:7px;border-radius:5px}
button:disabled {opacity:.45;cursor:default}
button:hover:not(:disabled) {background:linear-gradient(108deg,var(--spark-revision-wash),transparent)}
.versions {max-height:32dvh;overflow:auto}
article {display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;padding:8px 0;border-top:1px dashed var(--spark-revision-rule)}
b {font-weight:500}
</style>
