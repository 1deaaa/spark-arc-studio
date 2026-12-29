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
        <details class="credits">
          <summary>{{ t('imageCheck.credits',{n:credits.count,total:report.images.length}) }}</summary>
          <small>{{ t('imageCheck.creditScope') }}</small>
          <template v-if="credits.text">
            <pre>{{ credits.text }}</pre>
            <button type="button" :disabled="saving || loading || !!picked.length" @click="exportCredits">
              <Download :size="16" /> {{ t('imageCheck.download') }}
            </button>
          </template>
          <template v-if="credits.text || report.published">
            <small>{{ t(report.published?'imageCheck.visible':'imageCheck.publishHint') }}</small>
            <button type="button" :disabled="saving || loading || !!picked.length || (!report.published && [...credits.text].length>16000)"
              @click="setPublication(!report.published)">
              {{ t(report.published?'imageCheck.withdraw':'imageCheck.publish') }}
            </button>
            <small v-if="!report.published && [...credits.text].length>16000">{{ t('imageCheck.tooLong') }}</small>
          </template>
        </details>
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
              <small v-if="image.credit">{{ t('imageCheck.credit') }} · {{ image.credit }}</small>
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
          <template v-if="decision==='confirmed'">
            <label><input type="checkbox" v-model="editCredit" />{{ t('imageCheck.editCredit') }}</label>
            <textarea v-if="editCredit" v-model="credit" rows="2" maxlength="500"
              :aria-label="t('imageCheck.credit')" :placeholder="t('imageCheck.example')"/>
          </template>
          <small v-else-if="decision && report.images.some(row=>row.credit && picked.includes(row.key))">{{ t('imageCheck.clearCredit') }}</small>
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
import {downloadBlob} from '@/utils/downloadBlob';
import {Download,ImageOff} from '@lucide/vue';
import {fetchWithAuth} from '@/services/api';
import {presentationAssetUrl} from '@/utils/playerPresentation';

const props=defineProps<{version:string}>();
const {t}=useI18n();
const options=['confirmed','restricted','unreviewed'] as const;
type Decision=typeof options[number];
type Item={key:string;title:string;kind:string;path:string;source:'upload'|'ai'|'unknown';status:Decision|'missing'|'changed';credit?:string;note:string;digest:string|null};
type Report={revision:string;images:Item[];published?:boolean};
const report=shallowRef<Report>();
const loading=ref(false);
const saving=ref(false);
const broken=ref(new Set<string>());
const picked=ref<string[]>([]);
const note=ref('');
const editCredit=ref(false);
const credit=ref('');
function creditSheet(images:Item[]) {
  const lines=images.flatMap(image=>image.status==='confirmed' && image.digest && image.credit?.trim()
    ? [image.credit.trim()] : []);
  return {count:lines.length,text:[...new Set(lines)].join('\n\n')};
}
const credits=computed(()=>creditSheet(report.value?.images??[]));
async function setPublication(show:boolean) {
  if(saving.value || loading.value || picked.value.length || !report.value) return;
  const text=show ? credits.value.text : '';
  if(show && (!text || !window.confirm(t('imageCheck.confirm')+'\n\n'+text))) return;
  saving.value=true;
  message.value='';
  try {
    const res=await fetchWithAuth(url.value+'/credits',{
      method:'PUT',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({revision:report.value.revision,text}),
    });
    if(res.status===409) {message.value='conflict';return;}
    if(res.status===403) {message.value='denied';return;}
    if(!res.ok) throw Error();
    report.value=await res.json();
    message.value=show?'visible':'withdrawn';
  } catch {
    message.value='failed';
  } finally {saving.value=false;}
}
async function exportCredits() {
  if(saving.value || loading.value || picked.value.length || !credits.value.text) return;
  const preview=credits.value;
  const revision=report.value?.revision;
  await load();
  if(!report.value) return;
  if(report.value.revision!==revision || credits.value.text!==preview.text || credits.value.count!==preview.count) {
    message.value='creditChanged';
    return;
  }
  downloadBlob(new Blob([preview.text],{type:'text/plain;charset=utf-8'}),'SparkArc.credits.txt');
}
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
watch(picked,(_,previous)=>{
  if (message.value==='saved') message.value='';
  editCredit.value=false;
  const single=picked.value.length===1 ? report.value?.images.find(row=>row.key===picked.value[0]) : undefined;
  credit.value=single?.credit??'';
  if(single?.status==='confirmed' && !previous.length) {
    decision.value='confirmed';
    note.value=single.note;
  } else if(previous.length===1 && picked.value.length>1) {
    const prior=report.value?.images.find(row=>row.key===previous[0]);
    if(prior?.status==='confirmed' && note.value===prior.note) note.value='';
  }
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
        ...(decision.value==='confirmed' && editCredit.value ? {credit:credit.value.trim()} : {}),
        state:decision.value,note:decision.value==='unreviewed'?'':note.value.trim()}),
    });
    if (res.status===409) {message.value='conflict';return;}
    if (!res.ok) throw Error();
    const result:Report=await res.json();
    const updated=new Map(result.images.map(row=>[row.key,row]));
    report.value={revision:result.revision,published:result.published,images:images.map(row=>updated.get(row.key)??row)};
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
.credits { background:linear-gradient(115deg,var(--spark-revision-wash),transparent); padding:.5em .8em; }
.credits pre { font:inherit; white-space:pre-wrap; overflow-wrap:anywhere; max-height:24dvh; overflow:auto; }
.credits button { display:inline-flex; align-items:center; gap:.4em; }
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
