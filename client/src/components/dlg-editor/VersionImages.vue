<template>
  <details class="image-check" @toggle="open">
    <summary>{{ t('imageCheck.title') }}
      <span v-if="report"> · {{ t('imageCheck.count',{n:pending,total:report.images.length}) }}</span>
    </summary>
    <p>{{ t('imageCheck.scope') }}</p>
    <small v-if="loading" role="status">{{ t('excerpt.loading') }}</small>
    <template v-if="report">
      <p v-if="!report.images.length">{{ t('imageCheck.empty') }}</p>
      <template v-else>
        <label class="filter"><input type="checkbox" v-model="onlyPending" />{{ t('imageCheck.only') }}</label>
        <div class="images">
          <label v-for="image in visible" :key="image.key">
            <input type="checkbox" :value="image.key" v-model="picked"
              :disabled="saving || loading || !image.digest || (!picked.includes(image.key) && picked.length>=128)" />
            <img v-if="image.digest && !broken.has(image.key)" loading="lazy" alt=""
              :src="picture(image)" @error="broken.add(image.key)" />
            <ImageOff v-else :size="24" />
            <span>{{ image.title }}
              <small>{{ t('imageCheck.'+image.source) }} · {{ t('imageCheck.'+image.status) }}</small>
              <small v-if="image.note">{{ image.note }}</small>
            </span>
          </label>
        </div>
        <small v-if="!visible.length">{{ t('imageCheck.none') }}</small>
        <fieldset v-if="picked.length" :disabled="saving || loading">
          <legend>{{ t('imageCheck.selected',{n:picked.length}) }}</legend>
          <select v-model="decision" :aria-label="t('imageCheck.title')">
            <option disabled value="">{{ t('imageCheck.choose') }}</option>
            <option v-for="key in options" :key="key" :value="key">{{ t('imageCheck.'+key) }}</option>
          </select>
          <textarea v-if="decision!=='unreviewed'" v-model="note" rows="2" maxlength="500"
            :aria-label="t('imageCheck.basis')" :placeholder="t('imageCheck.basis')"/>
          <button type="button" :disabled="!valid" @click="save">{{ t('imageCheck.save') }}</button>
          <button type="button" @click="clear">{{ t('common.cancel') }}</button>
        </fieldset>
      </template>
    </template>
    <p v-if="message" role="status">{{ t('imageCheck.'+message) }}</p>
    <button v-if="!loading && !saving && !picked.length" type="button" @click="load">{{ t('imageCheck.refresh') }}</button>
  </details>
</template>

<script setup lang="ts">
import {computed,ref,shallowRef,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {ImageOff} from '@lucide/vue';
import {fetchWithAuth} from '@/services/api';
import {presentationAssetUrl} from '@/utils/playerPresentation';

const props=defineProps<{version:string}>();
const {t}=useI18n();
const options=['confirmed','restricted','unreviewed'] as const;
type Decision=typeof options[number];
type Item={key:string;title:string;kind:string;path:string;source:'upload'|'ai'|'unknown';status:Decision|'missing'|'changed';note:string;digest:string|null};
type Report={revision:string;images:Item[]};
const report=shallowRef<Report>();
const loading=ref(false);
const saving=ref(false);
const broken=ref(new Set<string>());
const picked=ref<string[]>([]);
const note=ref('');
const decision=ref<Decision|''>('');
const onlyPending=ref(false);
const message=ref('');
const url=computed(()=>'/api/versions/'+encodeURIComponent(props.version)+'/images');
const pending=computed(()=>report.value?.images.filter(image=>image.status!=='confirmed').length??0);
const visible=computed(()=>report.value?.images.filter(image=>!onlyPending.value ||
  image.status!=='confirmed' || picked.value.includes(image.key))??[]);
const valid=computed(()=>decision.value && (decision.value==='unreviewed' || note.value.trim()) &&
  picked.value.length && message.value!=='conflict');

function picture(image:Item) {
  return presentationAssetUrl({id:image.key,type:image.kind,path:image.path},
    '/api/play/v/'+encodeURIComponent(props.version)+'/presentation/assets');
}

function clear() {
  note.value='';
  decision.value='';
  picked.value=[];
}
function open(event:Event) {
  if ((event.currentTarget as HTMLDetailsElement).open && !report.value) void load();
}
watch(picked,()=>{
  if (message.value==='saved') message.value='';
  if (!picked.value.length) {note.value='';decision.value='';}
},{flush:'sync'});
async function load() {
  if (loading.value || saving.value) return;
  loading.value=true;
  message.value='';
  try {
    const res=await fetchWithAuth(url.value,{cache:'no-store'});
    if (!res.ok) throw Error();
    const result:Report=await res.json();
    clear();
    broken.value.clear();
    report.value=result;
  } catch {
    report.value=undefined;
    message.value='failed';
  } finally { loading.value=false; }
}
async function save() {
  if (!valid.value || !report.value || saving.value || loading.value) return;
  const {revision,images}=report.value;
  const selected=images.filter(image=>picked.value.includes(image.key));
  saving.value=true;
  message.value='';
  try {
    const res=await fetchWithAuth(url.value,{
      method:'PUT',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({revision,images:Object.fromEntries(selected.map(image=>[image.key,image.digest])),
        state:decision.value,note:decision.value==='unreviewed'?'':note.value.trim()}),
    });
    if (res.status===409) {message.value='conflict';return;}
    if (!res.ok) throw Error();
    const result:Report=await res.json();
    const updated=new Map(result.images.map(row=>[row.key,row]));
    report.value={revision:result.revision,images:images.map(row=>updated.get(row.key)??row)};
    clear();
    message.value='saved';
  } catch {
    message.value='failed';
  } finally {saving.value=false;}
}
</script>

<style scoped>
.image-check { line-height:1.6; min-width:0; border-block:1px dashed var(--spark-revision-rule); padding:.5em 0; }
summary,button { cursor:pointer; color:var(--spark-revision-mark); }
label { display:flex; align-items:center; gap:.6em; padding:.4em; cursor:pointer; }
.images { max-height:28dvh; overflow:auto; }
.images label { border-bottom:1px solid var(--spark-revision-rule); }
.images label:has(:checked) { background:linear-gradient(95deg,var(--spark-revision-wash),transparent); }
.images img { width:4em; height:3em; object-fit:contain; }
small { display:block; overflow-wrap:anywhere; }
span { overflow-wrap:anywhere; min-width:0; }
fieldset { min-width:0; margin:.5em 0; border:1px dashed var(--spark-revision-rule); }
textarea,select { display:block; width:100%; box-sizing:border-box; background:transparent; font:inherit; color:inherit; margin:.4em 0; }
option { background:Canvas; color:CanvasText; }
button { background:none; border:0; font:inherit; padding:.4em .7em; }
button:disabled { opacity:.6; cursor:default; }
</style>
