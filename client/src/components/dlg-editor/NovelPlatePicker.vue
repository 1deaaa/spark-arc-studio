<template>
  <details class="plates" @toggle="init">
    <summary>{{ t('plates.title') }}<span v-if="bindings.length"> · {{ bindings.length }} / 12</span></summary>
    <p>{{ t('plates.scope') }}</p>
    <article v-for="(item,index) in bindings" :key="item.paragraph">
      <img :src="image(item.asset)" alt="" />
      <div>{{ item.quote }}<small>{{ item.alt }}</small></div>
      <button type="button" :disabled="disabled" :aria-label="t('plates.remove')" @click="bindings.splice(index,1)"><X :size="16" /></button>
    </article>
    <template v-if="bindings.length < 12">
      <p v-if="catalog && !assets.length">{{ t('plates.empty') }}</p>
      <template v-if="assets.length">
        <img v-if="chosen" class="preview" :src="image(chosen)" alt="" />
        <div class="shelf">
          <button v-for="asset in assets" :key="asset.id" type="button" :aria-pressed="asset.id === chosen"
            :disabled="disabled || loading" @click="chosen = asset.id">
            <img :src="image(asset.id)" :alt="asset.title || asset.id" loading="lazy" />
          </button>
        </div>
        <template v-if="chosen">
          <div class="search">
            <input v-model="query" :disabled="loading || disabled" maxlength="128"
              :placeholder="t('plates.search')" :aria-label="t('plates.search')" @keydown.enter.stop.prevent="locate" />
            <button type="button" :disabled="!query.trim() || loading || disabled" @click="locate">{{ t('novelSearch.find') }}</button>
          </div>
          <p v-if="results && !results.matches.length">{{ t('plates.noMatch') }}</p>
          <template v-else-if="results">
            <input v-model.trim="alt" :disabled="disabled" maxlength="120" :placeholder="t('plates.alt')" :aria-label="t('plates.alt')" />
            <p v-if="results.more">{{ t('plates.more') }}</p>
            <button v-for="hit of results.matches" :key="hit.paragraph+'-'+hit.offset" type="button" class="passage"
              :disabled="disabled || bindings.some(row=>row.paragraph===hit.paragraph)" @click="attach(hit)">
              <small>{{ hit.title }} · {{ t('plates.attach') }}</small>
              <span>{{ hit.before }}<mark>{{ query.trim() }}</mark>{{ hit.after }}</span>
            </button>
          </template>
        </template>
      </template>
    </template>
    <p v-if="loading" role="status">{{ t('plates.loading') }}</p>
    <p v-if="failed" role="alert">{{ t('plates.stale') }}</p>
  </details>
</template>
<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue';
import { X } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import { fetchWithAuth } from '@/services/apiClient';
import { fetchPresentationManifest, type PresentationPayload } from '@/services/presentationService';
import { presentationAssetUrl } from '@/utils/playerPresentation';

type Location = {paragraph:number;offset:number;version:string};
type Match = Location & {title:string;before:string;after:string};
type Binding = Location & {quote:string;asset:string;alt:string};
const props = defineProps<{project:string;disabled:boolean}>();
const { t } = useI18n();
const catalog = ref<PresentationPayload>();
const assets = computed(() => Object.values(catalog.value?.manifest?.assets ?? {}).filter(item =>
  ['background','scene_illustration'].includes(item.type) && item.path && (item.targets ?? ['web']).includes('web')));
function image(id:string) {
  const asset = catalog.value?.manifest?.assets?.[id];
  return asset && presentationAssetUrl({...asset,url:undefined},catalog.value?.assetBaseUrl);
}
const chosen = ref('');
const query = ref('');
const alt = ref('');
const loading = ref(false);
const failed = ref(false);
const bindings = ref<Binding[]>([]);
const results = ref<{matches:Match[];more:boolean}>();
const controller = new AbortController();
onBeforeUnmount(()=>controller.abort());
watch([chosen,query],()=>{ results.value = undefined; failed.value = false; });
watch(chosen,()=>{ alt.value=''; });
defineExpose({bindings});

async function init(event:Event) {
  if (loading.value || catalog.value || !(event.target as HTMLDetailsElement).open) return;
  loading.value = true;
  failed.value = false;
  try { catalog.value = await fetchPresentationManifest(props.project); }
  catch { failed.value = true; }
  finally { loading.value = false; }
}
async function locate() {
  if (!query.value.trim() || !chosen.value || loading.value || props.disabled) return;
  loading.value = true;
  failed.value = false;
  results.value = undefined;
  try {
    const response = await fetchWithAuth('/api/versions/'+encodeURIComponent(props.project)+'/plate-locations',{
      method:'POST',headers:{'Content-Type':'application/json'},signal:controller.signal,
      body:JSON.stringify({quote:query.value.trim(),asset:chosen.value}),
    });
    if (!response.ok) throw new Error(String(response.status));
    results.value = await response.json();
  } catch { failed.value = true; }
  finally { loading.value = false; }
}
function attach({paragraph,offset,version}:Match) {
  bindings.value.push({paragraph,offset,version,quote:query.value.trim(),asset:chosen.value,alt:alt.value});
  query.value = chosen.value = '';
}
</script>
<style scoped>
.plates { border-block:1px solid var(--spark-revision-rule); margin-block:10px; padding:10px 0; min-width:0; overflow-wrap:anywhere; }
summary,button { color:var(--spark-revision-mark); cursor:pointer; }
p,small { display:block; font-size:.87em; line-height:1.6; margin:6px 0; }
button,input { font:inherit; background:none; border:0; min-width:0; padding:7px; }
input { border:1px solid var(--spark-revision-rule); width:100%; border-radius:6px; color:inherit; }
.search,article,.shelf { display:flex; align-items:center; gap:10px; margin:8px 0; }
.search input,article div { flex:1; min-width:0; }
.shelf { overflow:auto; padding:3px; }
img { display:block; height:66px; width:94px; object-fit:cover; border-radius:5px; }
.preview { width:100%; height:clamp(110px,20vh,200px); object-fit:contain; }
.shelf button { flex:none; padding:3px; border-radius:6px; }
button[aria-pressed=true] { outline:2px solid var(--spark-revision-mark); }
.passage { width:100%; text-align:start; line-height:1.7; }
.passage span { color:var(--spark-text); }
button:disabled { opacity:.55; cursor:default; }
mark,button:not(:disabled):hover { background:var(--spark-revision-wash); color:var(--spark-revision-mark); }
</style>
