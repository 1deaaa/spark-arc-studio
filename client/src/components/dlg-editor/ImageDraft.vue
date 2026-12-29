<template>
  <div v-if="groups.length" class="draft">
    <button type="button" :aria-expanded="open" @click="toggle">
      <Images :size="16"/> {{ t('imageUse.pickDraft') }}
    </button>
    <template v-if="open">
      <small v-if="loading" role="status">{{ t('excerpt.loading') }}</small>
      <button v-else-if="failed" type="button" @click="load">{{ t('common.retry') }}</button>
      <small v-else-if="!options.length">{{ t('imageUse.noSwap') }}</small>
      <template v-else>
        <input v-if="options.length>6" v-model="query" type="search" :placeholder="t('imageUse.searchSwap')" :aria-label="t('imageUse.searchSwap')" :disabled="sending" />
        <div class="shelf">
          <button v-for="image in filtered" :key="image.id" type="button" :aria-pressed="chosen===image.id"
            :disabled="sending || broken.has(image.id)" :title="image.title" @click="chosen=image.id">
            <img :src="presentationAssetUrl(image,base)" loading="lazy" alt="" @error="unavailable(image.id)" />
            <span>{{ image.title }}</span>
            <Check v-if="chosen===image.id" :size="16" />
          </button>
          <small v-if="!filtered.length">{{ t('imageUse.noMatch') }}</small>
        </div>
        <template v-if="chosen">
          <small>{{ t('imageUse.draftOnly') }}</small>
          <div v-for="group in groups" :key="group.path" class="file">
            <span>{{ group.title }} · {{ t('imageUse.sources',{lines:group.lines.join(' · ')}) }}</span>
            <small v-if="group.uncertain || group.unseen || group.lines.length>32">
              {{ t(group.uncertain ? 'imageUse.incomplete' : group.unseen ? 'imageUse.neverShown' : 'imageUse.tooMany') }}
            </small>
            <button v-else type="button" :disabled="sending" @click="submit(group)">
              {{ t(receipts.has(key(group)) ? 'imageUse.reopen' : 'imageUse.sendDraft') }}
            </button>
            <small v-if="error?.id===key(group)" role="alert">{{ t(error.message) }}</small>
          </div>
        </template>
      </template>
    </template>
  </div>
  <ChangeReview v-if="request" ref="desk" dialog-only :project="project"/>
</template>

<script setup lang="ts">
import { computed, defineAsyncComponent, onBeforeUnmount, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Check, Images } from '@lucide/vue';
import { getImageOptions, proposeImageDraft, type ImageDraftGroup } from '@/services/changes';
import type { PresentationAsset } from '@/services/presentationService';
import { presentationAssetUrl } from '@/utils/playerPresentation';
import { newRequestId } from '@/utils/requestId';

const props=defineProps<{project:string;asset:string;groups:ImageDraftGroup[]}>();
const { t }=useI18n();
const ChangeReview=defineAsyncComponent(()=>import('./ChangeReview.vue'));
const desk=ref<InstanceType<typeof ChangeReview>>();
const request=ref('');
const open=ref(false);
const loading=ref(false);
const failed=ref(false);
const options=ref<PresentationAsset[]>([]);
const base=computed(()=>'/api/presentation/'+encodeURIComponent(props.project)+'/assets');
const chosen=ref('');
const query=ref('');
const filtered=computed(()=>options.value.filter(image=>image.title?.toLowerCase().includes(query.value.trim().toLowerCase())));
const controller=new AbortController();
onBeforeUnmount(()=>controller.abort());
watch(query,()=>{ if (!filtered.value.some(image=>image.id===chosen.value)) chosen.value=''; });
const broken=ref(new Set<string>());
function unavailable(id:string){
  broken.value.add(id);
  if (chosen.value===id) chosen.value='';
}
function toggle(){
  open.value=!open.value;
  if (open.value && !loading.value && !options.value.length) void load();
}
async function load(){
  loading.value=true;
  failed.value=false;
  try {
    options.value=await getImageOptions(props.project,props.asset,controller.signal);
  } catch {
    failed.value=true;
  } finally {
    loading.value=false;
  }
}

const key=(group:ImageDraftGroup)=>JSON.stringify([group.path,group.base,group.lines,chosen.value]);
const sending=ref(false);
const error=ref<{id:string;message:string}>();
const intents=new Map<string,string>();
const receipts=ref(new Map<string,string>());
watch(desk,review=>{ if (request.value) review?.openProposal(request.value,'author'); });
function review(id:string){
  request.value=id;
  desk.value?.openProposal(id,'author');
}
async function submit(group:ImageDraftGroup){
  if (sending.value || !chosen.value) return;
  const id=key(group);
  const saved=receipts.value.get(id);
  if (saved) return review(saved);
  const request_id=intents.get(id) ?? newRequestId();
  intents.set(id,request_id);
  sending.value=true;
  error.value=undefined;
  try {
    const {path,base,lines}=group;
    const item=await proposeImageDraft(props.project,{path,base,lines,before:props.asset,after:chosen.value,request_id});
    if (controller.signal.aborted) return;
    receipts.value.set(id,item.request_id);
    review(item.request_id);
  } catch (e) {
    error.value={id,message:e instanceof Error && e.message==='409' ? 'imageUse.staleDraft' : 'imageUse.draftError'};
  } finally {
    sending.value=false;
  }
}
</script>

<style scoped>
.draft { margin-block:.5em; }
button { display:inline-flex; align-items:center; gap:.4em; color:var(--spark-revision-mark); padding-block:.5em; cursor:pointer; }
button:disabled { opacity:.55; cursor:default; }
.shelf { display:grid; grid-template-columns:repeat(auto-fill,minmax(min(7.5rem,100%),1fr)); gap:.6rem; max-height:17rem; overflow:auto; padding:.4em; }
.shelf button { position:relative; display:grid; padding:.3em; text-align:left; border-radius:.55em; background:linear-gradient(145deg,var(--spark-revision-wash),transparent); }
.shelf button[aria-pressed=true] { outline:1px solid currentColor; }
.shelf img { width:100%; height:5rem; object-fit:contain; }
.shelf svg { position:absolute; right:.2em; top:.2em; background:var(--background); border-radius:50%; }
.shelf span { white-space:nowrap; text-overflow:ellipsis; overflow:hidden; }
small { display:block; color:var(--spark-text-muted); }
input { width:100%; padding:.45em; background:transparent; border-bottom:1px solid var(--spark-revision-rule); }
.file { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:.4em; border-top:1px dashed var(--spark-revision-rule); padding-block:.35em; }
</style>
