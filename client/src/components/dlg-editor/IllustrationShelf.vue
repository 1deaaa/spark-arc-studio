<template>
  <div class="shelf">
    <input v-if="pictures.length > 6 || query" v-model="query" type="search" maxlength="100" :disabled="disabled"
      :aria-label="t('plates.filter')" :placeholder="t('plates.filter')" @keydown.enter.prevent/>
    <div v-if="matches.length" class="tiles">
      <button v-for="picture in matches.slice(0,limit)" :key="picture.id" type="button"
        :aria-pressed="chosen===picture.id" :disabled="disabled" @click="chosen=picture.id">
        <img loading="lazy" :src="picture.url" alt=""/>
        <span>{{ picture.name }}</span>
      </button>
    </div>
    <small v-else>{{ t(query ? 'plates.noImages' : 'plates.empty') }}</small>
    <button v-if="limit < matches.length" type="button" @click="limit+=12">{{ t('novelSearch.more') }}</button>
    <figure v-if="selected" :key="selected.url">
      <img :src="selected.url" :alt="selected.name" @load="status='ready'" @error="status='failed'"/>
      <figcaption>{{ selected.name }}<template v-if="selected.scene"> · {{ selected.scene }}</template></figcaption>
      <small v-if="status==='failed'" role="alert">{{ t('plates.missing') }}</small>
      <slot v-if="status==='ready'" :picture="selected"/>
    </figure>
  </div>
</template>
<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { isHiddenImage } from '@/services/dialogueCues';
import type { PresentationAsset } from '@/services/presentationService';
import { indexPresentationAssets, presentationAssetUrl } from '@/utils/playerPresentation';

const props = defineProps<{
  assets:Record<string,PresentationAsset>; base?:string; includeBackground?:boolean; disabled?:boolean;
}>();
const chosen = defineModel<string>({required:true});
const {t}=useI18n();
const query=ref('');
const limit=ref(12);
const status=ref<'loading'|'ready'|'failed'>('loading');
const pictures=computed(()=>{
  const resolve=indexPresentationAssets(props.assets);
  return Object.entries(props.assets).flatMap(([key,asset])=>{
    if (!asset?.path || asset.path.split(/[\\/]/).some(part=>part==='..' || part==='.') ||
        !(asset.targets ?? ['web']).includes('web') ||
        (asset.type!=='scene_illustration' && !(props.includeBackground && asset.type==='background'))) return [];
    const id=key;
    if (!props.includeBackground && (/[,\s]/.test(id) || isHiddenImage(id))) return [];
    if (resolve(id,asset.type)!==asset) return [];
    // 只展示项目库中的图片，不自动访问素材记录中的外部 URL。
    const url=presentationAssetUrl({...asset,url:undefined},props.base);
    return url ? [{id,url,name:asset.title || id,scene:asset.sceneName || '',created:asset.createdAt || ''}] : [];
  }).sort((a,b)=>b.created.localeCompare(a.created));
});
const matches=computed(()=>{
  const search=query.value.trim().toLowerCase();
  return pictures.value.filter(p=>[p.name,p.scene,p.id].some(value=>value.toLowerCase().includes(search)));
});
const selected=computed(()=>matches.value.find(p=>p.id===chosen.value));
watch(query,()=>{limit.value=12;});
watch(()=>selected.value?.url,()=>{status.value='loading';},{flush:'sync'});
watch(matches,()=>{if (!selected.value) chosen.value='';});
</script>
<style scoped>
.shelf { display:grid; grid-template-columns:minmax(0,1fr); gap:8px; padding-block:.55em; color:var(--spark-text); }
input,button { font:inherit; color:inherit; background:transparent; padding:.45em; border-radius:7px; }
input { width:100%; min-width:0; border:1px solid var(--spark-revision-rule); }
.tiles { display:grid; gap:6px; grid-template-columns:repeat(auto-fill,minmax(min(88px,100%),1fr)); max-height:15rem; overflow:auto; padding:3px; }
button { cursor:pointer; min-width:0; border:0; color:var(--spark-revision-mark); }
.tiles button { padding:3px; text-align:start; }
button:hover,button[aria-pressed=true] { background:var(--spark-revision-wash); }
button[aria-pressed=true] { outline:1px solid currentColor; }
button:disabled { cursor:default; opacity:.55; }
img { display:block; width:100%; object-fit:cover; border-radius:5px; aspect-ratio:16/10; }
span { display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; font-size:.85em; }
figure { margin:0; overflow-wrap:anywhere; }
figure img { object-fit:contain; max-height:28dvh; background:var(--spark-revision-wash); }
figcaption,small { display:block; margin-block:.45em; color:var(--spark-text-muted); font-size:.9em; }
@media(prefers-reduced-motion:no-preference){
  figure { animation:develop .22s ease-out; }
  @keyframes develop { from { opacity:.35; transform:translateY(3px); } }
}
</style>
