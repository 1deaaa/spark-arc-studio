<template>
  <details class="shelf" @toggle="toggle">
    <summary><LibraryBig :size="16" />{{ t('seriesShelf.title') }}
      <small v-if="book?.updates.length">{{ t('seriesShelf.updates',{n:book.updates.length}) }}</small>
    </summary>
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
      <section v-if="pinned" class="reference">
        <b>{{ t('seriesShelf.reference') }} · {{ pinned.series }} / {{ pinned.edition }}</b>
        <small>{{ t('seriesShelf.hint') }}</small>
        <div class="tools">
          <button v-for="row in updates" :key="row.id" type="button" :disabled="busy" @click="compare(row)">
            {{ t('seriesShelf.upgrade',{edition:row.edition}) }}
          </button>
          <button type="button" :disabled="busy" @click="pin(null)">{{ t('seriesShelf.release') }}</button>
        </div>
      </section>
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
            <button v-if="book && row.id!==book.pinned" type="button" :disabled="busy" @click="pin(row.id)">
              {{ t('seriesShelf.pin') }}
            </button>
            <button type="button" :disabled="busy" @click="removing=row.id">{{ t('seriesShelf.remove') }}</button>
          </div>
        </article>
      </div>
    </template>
  </details>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { LibraryBig, BookPlus } from '@lucide/vue';
import { getUserId } from '@/services/apiClient';
import { bookCatalog, type BookCatalog, publishWorld, readEdition, shelfCatalog, withdrawWorld, type Edition } from '@/services/seriesShelf';
import type { SeriesWorld } from '@/services/seriesWorld';

const props=defineProps<{project?:string;epoch:number;snapshot:string;count:number;incoming?:SeriesWorld}>();
const emit=defineEmits<{read:[world:SeriesWorld,asBase:boolean,previous?:SeriesWorld]}>();
const {t}=useI18n();
const versions=shallowRef<Edition[]>([]);
const book=shallowRef<BookCatalog>();
const pinned=computed(()=>versions.value.find(row=>row.id===book.value?.pinned));
const updates=computed(()=>versions.value.filter(row=>book.value?.updates.includes(row.id)));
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
watch(()=>props.project,()=>{
  reset();
  book.value=undefined;
  versions.value=[];
  if(shown.value) refresh();
});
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
    message.value=code==='412'?'seriesShelf.stale':code==='409'?'seriesShelf.conflict':code==='413'?'seriesShelf.full':
      code==='404'?'seriesShelf.gone':'seriesShelf.failed';
  } finally {
    if(token===generation) {
      if(user!==getUserId()) {versions.value=[];book.value=undefined;}
      busy.value=false;
    }
  }
}
function toggle(event:Event){
  const open=(event.target as HTMLDetailsElement).open;
  if(shown.value===open) return;
  shown.value=open;
  reset();
  if(shown.value) refresh();
}
function acceptBook(result:BookCatalog){
  versions.value=result.editions;
  book.value=result;
}
function pin(target:string|null){
  if(!props.project || !book.value) return;
  removing.value='';
  const {scope,pinned}=book.value;
  const project=props.project;
  return run(()=>bookCatalog(project,{scope,pinned,target}),acceptBook);
}
function compare(row:Edition){
  const prior=book.value?.pinned;
  if(!prior || !book.value?.updates.includes(row.id)) return;
  return run(()=>Promise.all([readEdition(prior),readEdition(row.id)]),([previous,world])=>{
    if(previous.series===world.series) emit('read',world,false,previous);
  });
}
function refresh(){
  removing.value='';
  const project=props.project;
  if(project) return run(()=>bookCatalog(project),acceptBook);
  return run(shelfCatalog,rows=>{versions.value=rows;});
}
function publish(){
  if(!props.snapshot || props.incoming) return;
  return mutate(()=>publishWorld(props.snapshot),'seriesShelf.saved');
}
function mutate(request:()=>Promise<Edition[]>,status:string){
  const project=props.project;
  return run(async()=>{
    const rows=await request();
    // 上架或撤下已经成功，读取参考版失败时仍展示本次提交结果。
    const next=project ? await bookCatalog(project).catch(()=>undefined) : undefined;
    return {rows:next?.editions ?? rows, next};
  },result=>{
    versions.value=result.rows;
    book.value=result.next;
    removing.value='';
    message.value=project && !result.next ? 'seriesShelf.refreshNeeded' : status;
  });
}
function select(row:Edition,asBase:boolean){
  removing.value='';
  return run(()=>readEdition(row.id),world=>emit('read',world,asBase));
}
function remove(row:Edition){
  if(removing.value!==row.id) return;
  return mutate(()=>withdrawWorld(row.id),'seriesShelf.removed');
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
.reference {padding:10px 12px;margin-block:6px;background:linear-gradient(105deg,var(--spark-revision-wash),transparent)}
.reference small {display:block}
.versions {max-height:32dvh;overflow:auto}
article {display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;padding:8px 0;border-top:1px dashed var(--spark-revision-rule)}
b {font-weight:500}
</style>
