<template>
  <button type="button" class="image-use-trigger" :title="t(query?'imageUse.open':'imageUse.audit')" @click="open">
    <ScanEye :size="16"/><span>{{ t(query?'imageUse.open':'imageUse.audit') }}</span>
  </button>
  <Teleport v-if="mounted" to="body">
    <dialog ref="room" :aria-label="t(query?'imageUse.open':'imageUse.audit')" @close="close">
      <header>
        <b>{{ t(query?'imageUse.open':'imageUse.audit') }}</b>
        <button type="button" @click="room?.close()"><X :size="15"/>{{ t('walkIn.back') }}</button>
      </header>
      <div class="sheet">
        <ScriptImageReferences v-if="query" :key="JSON.stringify([project,query.id])" :project="project" :asset="query.id"/>
        <b v-if="query">{{ t('imageUse.excerpts') }}</b>
        <p v-if="pending" role="status">{{ t('excerpt.loading') }}</p>
        <p v-else-if="error" role="alert">{{ t('imageUse.failed') }}
          <button type="button" @click="refresh">{{ t('terms.sync') }}</button>
        </p>
        <template v-else-if="payload">
          <div v-if="query" class="picture">
            <img v-if="assetUrl && !broken" :src="assetUrl" alt="" @error="broken=true"/>
            <span>{{ asset?.title || query.id }}</span>
            <small v-if="!assetUrl || broken" role="alert">{{ t('shots.missing') }}</small>
          </div>
          <div v-if="!query" class="verification">
            <button type="button" class="check-images" :disabled="checking" @click="verify">{{ t('imageUse.verify') }}</button>
            <small role="status">{{ verification }}</small>
          </div>
          <p v-if="!uses.length">{{ t('imageUse.empty') }}</p>
          <template v-else>
            <div class="filters">
              <button v-for="key in filters" :key="key" type="button" :disabled="!counts[key]" :aria-pressed="filter===key"
                @click="filter=key">{{ t('imageUse.'+key) }} · {{ counts[key] }}</button>
            </div>
            <div class="workspace">
              <section class="results">
                <button v-for="(row,i) in filtered.slice(0,limit)" :key="i" type="button"
                  :aria-pressed="row===active" @click="selected=i">
                  <small>{{ row.item.hit.display_path }} · {{ row.item.hit.line }} · v{{ row.version.version }}</small>
                  <strong>{{ row.quote }}</strong>
                  <span>{{ row.reference?t('stagePair.reference'):t('stagePair.current') }}
                    · {{ t('shots.'+row.track) }} · {{ t('imageUse.'+row.kind) }}
                    <template v-if="row.locked"> · {{ t('frameLock.fixed') }}</template>
                    <template v-if="row.missing"> · {{ t('shots.missing') }}</template>
                    <template v-else-if="failedFiles.has(row.url)"> · {{ t('imageUse.unreadable') }}</template>
                  </span>
                </button>
                <button v-if="filtered.length>limit" type="button" @click="limit+=30">{{ t('terms.show') }}</button>
              </section>
              <section v-if="active" class="preview">
                <b>{{ t('shots.'+active.track) }} · {{ active.id }}</b>
                <small v-if="active.kind==='orphan'">{{ t('imageUse.orphan') }} · {{ active.quote }}</small>
                <template v-else>
                  <small>{{ t(active.start===active.end?'frameBoard.single':'frameBoard.scope',{line:active.start+1,first:active.start+1,last:active.end+1}) }}
                    <template v-if="active.inherited"> · {{ t('imageUse.inherit') }}</template>
                  </small>
                  <div v-if="active.branches.length" class="branches">
                    <small>{{ t('imageUse.branches') }}</small>
                    <button type="button" :aria-pressed="branch===-1" @click="branch=-1">{{ t('excerpt.opening') }}</button>
                    <button v-for="(label,i) in active.branches" type="button" :key="i" :aria-pressed="branch===i" @click="branch=i">{{ label }}</button>
                  </div>
                  <div class="steps" v-if="length>1">
                    <button type="button" :disabled="step===0" @click="step--" :aria-label="t('excerpt.previousLine')"><ChevronLeft :size="16"/></button>
                    {{ position+1 }} / {{ end+1 }}
                    <button type="button" :disabled="position>=end" @click="step++" :aria-label="t('excerpt.next')"><ChevronRight :size="16"/></button>
                  </div>
                  <ExcerptStage :scenes="scenes" :payload="payload" :still="{route:branch,index:position}"/>
                </template>
                <FrameCrop v-if="!query && active.track!=='sprite' && active.url && !failedFiles.has(active.url)"
                  compact :focus="activeAsset?.focus" :key="active.url" :src="active.url" :name="active.id"/>
                <button v-if="!query && !active.reference" type="button" class="locate" @click="locate">
                  <ScanEye :size="16"/>{{ t('imageUse.locate') }}
                </button>
              </section>
            </div>
          </template>
        </template>
        <small class="scope">{{ t('imageUse.scope') }}</small>
      </div>
    </dialog>
  </Teleport>
</template>

<script setup lang="ts">
import FrameCrop from './FrameCrop.vue';
import {computed,nextTick,ref,shallowRef,watch,onBeforeUnmount,onDeactivated} from 'vue';
import {useI18n} from 'vue-i18n';
import {ChevronLeft,ChevronRight,ScanEye,X} from '@lucide/vue';
import {imageIssues,imageUses,type ImageQuery,type ImageUse} from '@/services/imageUse';
import {compileExcerpt,excerptForks,shotTracks} from '@/services/excerptScene';
import type {SavedExcerpt} from '@/services/excerptDrafts';
import type {PresentationPayload} from '@/services/presentationService';
import {indexPresentationAssets,presentationAssetUrl} from '@/utils/playerPresentation';
import ScriptImageReferences from './ScriptImageReferences.vue';
import ExcerptStage from './ExcerptStage.vue';

const props=defineProps<{project:string;query?:ImageQuery}>();
const emit=defineEmits<{locate:[item:SavedExcerpt,index:number,detached:number]}>();
const {t}=useI18n();
const room=ref<HTMLDialogElement>();
const mounted=ref(false);
const pending=ref(false);
const error=ref(false);
const broken=ref(false);
const inventory=shallowRef<ImageUse[]>([]);
const failedFiles=shallowRef(new Set<string>());
const checking=ref(false);
const report=ref<{completed:number;total:number;failed?:number;skipped?:number}>();
const verification=computed(()=>!report.value ? t('imageUse.optional') :
  t(checking.value?'imageUse.checking':'imageUse.checked',{...report.value}));
const uses=shallowRef<ImageUse[]>([]);
const payload=shallowRef<PresentationPayload>();
const asset=computed(()=>props.query && indexPresentationAssets(payload.value?.manifest?.assets ?? {})
  (props.query.id,shotTracks[props.query.track]));
const assetUrl=computed(()=>presentationAssetUrl(asset.value,payload.value?.assetBaseUrl));
const filters=['all','locked','pinned'] as const;
const filter=ref<typeof filters[number]>('all');
const groups=computed(()=>({all:uses.value,locked:uses.value.filter(r=>r.locked),pinned:uses.value.filter(r=>r.reference)}));
const counts=computed(()=>({all:groups.value.all.length,locked:groups.value.locked.length,pinned:groups.value.pinned.length}));
const filtered=computed(()=>groups.value[filter.value]);
const limit=ref(30);
const selected=ref(0);
const step=ref(0);
const branch=ref(-1);
const active=computed(()=>filtered.value[selected.value]);
const activeAsset=computed(()=>active.value && indexPresentationAssets(payload.value?.manifest?.assets ?? {})
  (active.value.id, shotTracks[active.value.track]));
const scenes=computed(()=>{
  const version=active.value?.version;
  if (version) return compileExcerpt(t('excerpt.scene'),version.speaker,version.text,version.fork?version.branches:[],undefined,version.shots)?.scenes;
});
const position=computed(()=>branch.value<0 ? (active.value?.start ?? 0)+step.value : step.value);
const end=computed(()=>branch.value<0 ? active.value?.end ?? 0
  : (excerptForks(scenes.value ?? [])[branch.value]?.dia.length ?? 1)-1);
const length=computed(()=>end.value+1-(branch.value<0 ? active.value?.start ?? 0 : 0));
watch(branch,()=>{step.value=0;});
function locate() {
  const row=active.value;
  if (!row || row.reference || props.query) return;
  // 分支继承最后一句的画面。回到编辑处时定位可编辑的开场轨道。
  const at=branch.value<0 ? position.value : row.end;
  const detached=row.detached ?? -1;
  room.value?.close();
  emit('locate',row.item,at,detached);
}
watch(filter,()=>{selected.value=0;limit.value=30;});
watch(active,()=>{step.value=0;branch.value=-1;});
let controller:AbortController|undefined;
function reset() {
  controller?.abort();
  inventory.value=[];
  failedFiles.value=new Set();
  checking.value=false;
  report.value=undefined;
  uses.value=[];
  payload.value=undefined;
  broken.value=false;
  filter.value='all';
  selected.value=step.value=0;
  limit.value=30;
}
function close() {
  if (room.value?.open) room.value.close();
  mounted.value=false;
  reset();
}
watch([()=>props.project,()=>props.query?.id,()=>props.query?.track],close);
onBeforeUnmount(reset);
onDeactivated(close);
async function open() {
  mounted.value=true;
  await nextTick();
  if (!room.value || room.value.open) return;
  room.value.showModal();
  void refresh();
}
function issues() {
  return imageIssues(inventory.value,failedFiles.value);
}
async function verify() {
  const signal=controller?.signal;
  if (!signal || signal.aborted || checking.value) return;
  checking.value=true;
  try {
    const {checkStageImages}=await import('@/services/checkStageImages');
    if (signal.aborted) return;
    const result=await checkStageImages(inventory.value,props.project,signal,
      (completed,total)=>{report.value={completed,total};});
    if (signal.aborted) return;
    failedFiles.value=result.failed;
    report.value={completed:result.total,total:result.total,failed:result.failed.size,skipped:result.skipped};
    filter.value='all';
    selected.value=0;
    uses.value=issues();
  } catch {
    if (!signal.aborted) error.value=true;
  } finally {
    if (!signal.aborted) checking.value=false;
  }
}
async function refresh() {
  reset();
  pending.value=true;
  error.value=false;
  controller=new AbortController();
  const {signal}=controller;
  try {
    const [{listExcerpts},{fetchPresentationManifest}]=await Promise.all([
      import('@/services/excerptDrafts'),import('@/services/presentationService'),
    ]);
    if (signal.aborted) return;
    const [items,data]=await Promise.all([listExcerpts(props.project,signal),fetchPresentationManifest(props.project)]);
    if (signal.aborted) return;
    inventory.value=imageUses(items,data,props.query);
    uses.value=props.query ? inventory.value : issues();
    payload.value=data;
  } catch {
    if (!signal.aborted) error.value=true;
  } finally {
    if (!signal.aborted) pending.value=false;
  }
}
</script>

<style scoped>
button {display:inline-flex;align-items:center;gap:6px;color:var(--spark-revision-mark);cursor:pointer;
  background:none;border:0;padding:7px 8px;font:inherit;border-radius:6px;overflow-wrap:anywhere}
button[aria-pressed=true],button:enabled:hover {background:linear-gradient(105deg,var(--spark-revision-wash),transparent)}
button:disabled {opacity:.45;cursor:default}
dialog {margin:auto;inset:0;padding:0;width:min(94vw,940px);max-height:90dvh;overflow:auto;
  border:1px solid var(--spark-revision-rule);border-radius:14px;background:var(--spark-revision-paper);color:var(--spark-text);
  line-height:1.65;overflow-wrap:anywhere;overscroll-behavior:contain}
dialog::backdrop {background:color-mix(in srgb,var(--spark-text) 25%,transparent)}
header,.filters,.steps,.picture,.branches {display:flex;flex-wrap:wrap;align-items:center;gap:10px}
header {position:sticky;top:0;z-index:2;padding:10px 18px;background:var(--spark-revision-paper);justify-content:space-between}
.sheet {padding:0 18px 18px}
.picture img {width:65px;height:48px;object-fit:contain}
.filters,.picture {margin-block:8px}
.workspace {display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.3fr);gap:16px}
.results {max-height:52dvh;overflow:auto}
.results button {display:grid;text-align:start;width:100%;gap:2px;padding:10px;border-bottom:1px solid var(--spark-revision-rule)}
strong {color:var(--spark-text);font-weight:500;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
small,.results span {display:block;color:var(--spark-text-muted);font-size:14px}
.preview {min-width:0}
.locate,.check-images {margin-top:10px;border:1px solid var(--spark-revision-rule)}
.verification {display:flex;align-items:baseline;flex-wrap:wrap;gap:8px;margin-bottom:12px}
.scope {margin-top:14px;padding-top:10px;border-top:1px solid var(--spark-revision-rule)}
.steps {justify-content:center}
@media(max-width:710px){
  .workspace {grid-template-columns:minmax(0,1fr)}
  .results {max-height:18dvh}
  .preview :deep(.stage) {min-height:0;padding-block:6px}
  .preview :deep(.art) {height:clamp(104px,16dvh,160px);margin-block:4px}
  .preview :deep(.dialogue) {padding-block:6px}
  .branches {gap:2px}
  .picture img {height:34px;width:48px}
  .filters {gap:2px;font-size:14px}
}
</style>
