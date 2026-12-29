<template>
  <button type="button" class="launch" :aria-label="t('seriesWorld.title')" :title="t('seriesWorld.title')" @click="open">
    <LibraryBig :size="17" aria-hidden="true"/><span>{{ t('seriesWorld.short') }}</span>
  </button>
  <dialog ref="dialog" :aria-label="t('seriesWorld.title')" @close="reset">
    <div v-if="visible" class="sheet">
      <header>
        <strong>{{ t('seriesWorld.title') }}</strong>
        <button type="button" :aria-label="t('seriesWorld.close')" @click="dialog?.close()"><X :size="18" /></button>
      </header>
      <section v-if="plan" ref="preview" class="preview" tabindex="-1">
        <h3>{{ t('seriesWorld.preview') }}</h3>
        <p>{{ t('seriesWorld.reviewHint') }}</p>
        <article v-for="change in plan.changes" :key="change.title">
          <b>{{ change.title }}</b>
          <template v-if="change.replaced.length">
            <small>{{ t('seriesWorld.replaced',{n:change.replaced.length}) }}</small>
            <pre><del>{{ change.replaced.join('\n') }}</del></pre>
          </template>
          <small>{{ t(change.added?'seriesWorld.new':'seriesWorld.result') }}</small>
          <pre>{{ change.body }}</pre>
          <RelatedPassages v-if="project && change.lookups.length" :project="project"
            :lookup="{name:change.title, edits:change.lookups}"/>
        </article>
      </section>
      <div v-show="!plan">
      <button v-if="undo && undo.result===source" type="button" :disabled="busy" @click="restore">
        <Undo2 :size="16"/>{{ t('seriesWorld.restore') }}
      </button>
      <nav>
        <button type="button" :aria-pressed="!incoming" @click="chooseLocal">{{ t('seriesWorld.take') }}</button>
        <button type="button" :aria-pressed="!!incoming" @click="picker?.click()">{{ t('seriesWorld.read') }}</button>
        <input ref="picker" hidden type="file" accept=".json" @change="readFile"/>
      </nav>
      <h3 v-if="incoming">{{ incoming.series }} · {{ incoming.edition }}</h3>
      <div v-else class="names">
        <input v-model="series" :placeholder="t('seriesWorld.name')" :aria-label="t('seriesWorld.name')" maxlength="160"/>
        <input v-model="edition" :placeholder="t('seriesWorld.edition')" :aria-label="t('seriesWorld.edition')" maxlength="160"/>
      </div>
      <p>{{ t(incoming?'seriesWorld.importHint':'seriesWorld.exportHint') }}</p>
      <SeriesShelf :project="project" :epoch="ticket" :snapshot="snapshot" :count="selection.length" :incoming="incoming" @read="fromShelf"/>
      <section v-if="incoming" class="baseline">
        <input ref="basePicker" hidden type="file" accept=".json" @change="readBase"/>
        <button type="button" :disabled="readingBase" @click="basePicker?.click()">
          <LibraryBig :size="16"/> {{ t('seriesWorld.compare') }}
        </button>
        <small v-if="badBase" role="alert">{{ t('seriesWorld.wrongBase') }}</small>
        <template v-if="base">
          <b>{{ base.edition }} → {{ incoming.edition }}</b>
          <small>{{ t('seriesWorld.basis') }}</small>
          <button type="button" :disabled="!safeCount || !!selection.length || readingBase" @click="pickSafe">
            {{ t('seriesWorld.pickSafe',{n:safeCount}) }}
          </button>
        </template>
        <button v-if="base || badBase" type="button" @click="setBase()">{{ t('seriesWorld.clearBase') }}</button>
      </section>
      <details class="propose">
        <summary>{{ t('seriesSuggest.title') }}</summary>
        <p>{{ t('seriesSuggest.hint') }}</p>
        <template v-if="!incoming">
          <textarea readonly :value="brief" :aria-label="t('seriesSuggest.brief')" rows="4" />
          <button type="button" :disabled="!brief" @click="copyBrief">{{ t('seriesSuggest.'+copyState) }}</button>
        </template>
        <textarea v-model="reply" :placeholder="t('seriesSuggest.paste')" :aria-label="t('seriesSuggest.paste')" rows="3" />
        <button type="button" :disabled="!reply.trim()" @click="readReply">{{ t('seriesSuggest.review') }}</button>
      </details>
      <p v-if="!rows.length">{{ t('seriesWorld.empty') }}</p>
      <article v-for="(row,i) of rows" :key="i">
        <input v-model="indices" type="checkbox" :value="i" :aria-label="row.entry.title"
          :disabled="!!partial[i]?.length || row.status==='ambiguous' || (!!incoming && row.status==='same')"/>
        <details>
          <summary>{{ row.entry.title }}
            <small v-if="row.origin"><span v-if="!row.local">{{ t('seriesWorld.new') }} · </span>{{ t('seriesWorld.'+row.origin) }}</small>
            <small v-else-if="incoming || row.status==='ambiguous'">{{ t('seriesWorld.'+row.status) }}</small>
          </summary>
          <details v-if="row.prior && row.origin" class="old">
            <summary>{{ t('seriesWorld.prior') }} · {{ base?.edition }}</summary>
            <pre>{{ row.prior.body }}</pre>
          </details>
          <div :class="{pair:incoming && row.status==='changed'}">
            <div v-if="incoming && row.status==='changed'">
              <small>{{ t('seriesWorld.local') }}</small><pre>{{ row.local?.body }}</pre>
            </div>
            <div>
              <small v-if="incoming && row.status==='changed'">{{ t('seriesWorld.other') }}</small>
              <pre>{{ row.entry.body }}</pre>
            </div>
          </div>
          <div v-if="row.fields.length && !indices.includes(i)" class="fields">
            <small>{{ t('seriesSuggest.select') }}</small>
            <label v-for="field in row.fields" :key="field.label">
              <input v-model="partial[i]" type="checkbox" :value="field.label"/>
              <span><small v-if="field.origin">{{ t('seriesWorld.'+field.origin) }} · {{ t('seriesWorld.prior') }} {{ field.baseline ?? '—' }}</small>{{ field.label }} · {{ field.previous?.value || '—' }} → {{ field.value || '—' }}</span>
            </label>
          </div>
        </details>
      </article>
      </div>
      <aside v-if="missing.length">{{ t('seriesWorld.missing') }} · {{ missing.join('、') }}</aside>

      <footer>
        <p v-if="error" role="alert">{{ t('seriesWorld.bad') }}</p>
        <span>{{ t('seriesWorld.count',{n:selection.length}) }}</span>
        <button v-if="plan" type="button" @click="cancelPlan">{{ t('seriesWorld.reselect') }}</button>
        <button ref="primary" type="button" :disabled="!ready" @click="finish">
          <Download v-if="!incoming" :size="16"/><Check v-else :size="16"/>
          {{ t(!incoming?'seriesWorld.download':needsReview && !plan?'seriesWorld.preview':'seriesWorld.apply') }}
        </button>
      </footer>
    </div>
  </dialog>
</template>

<script setup lang="ts">
import {computed, defineAsyncComponent, nextTick, ref, shallowRef, watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {Check, Undo2, Download, LibraryBig, X} from '@lucide/vue';
import {compareEditions, incomingChanges, selectWorldFields, previewSeriesWorld, exportSeriesWorld, parseSeriesWorld, worldDependencies,
  worldLimit, type SeriesWorld} from '@/services/seriesWorld';
import type {WorldviewSection} from '@/utils/worldviewMarkdown';
import SeriesShelf from './SeriesShelf.vue';
import {downloadBlob} from '@/utils/downloadBlob';

const RelatedPassages=defineAsyncComponent(()=>import('../dlg-editor/RelatedPassages.vue'));
const props = defineProps<{project?:string;source:string;sections:WorldviewSection[];active:number;busy:boolean}>();
const emit = defineEmits<{apply:[value:string]}>();
const {t} = useI18n();
const series = ref('');
const edition = ref('');
const visible = ref(false);
const error = ref(false);
const dialog = ref<HTMLDialogElement>();
const picker = ref<HTMLInputElement>();
const incoming = shallowRef<SeriesWorld>();
const base = shallowRef<SeriesWorld>();
const basePicker = ref<HTMLInputElement>();
const badBase = ref(false);
const readingBase = ref(false);
const indices = ref<number[]>([]);
const partial = ref<string[][]>([]);
const reply = ref('');
const copyState = ref('copy');
const ticket = ref(0);
const local = computed(()=>props.sections.filter(section=>!section.legacy));
const rows = computed(()=>visible.value ? compareEditions(local.value,incoming.value?.entries ?? local.value,base.value) : []);
const safe = computed(()=>incomingChanges(rows.value));
const safeCount = computed(()=>safe.value.filter(row=>row.whole || row.fields.length).length);
function pickSafe() {
  indices.value=safe.value.flatMap((row,i)=>row.whole ? [i] : []);
  partial.value=safe.value.map(row=>[...row.fields]);
}
function setBase(value?:SeriesWorld) {
  base.value=value;
  badBase.value=false;
  readingBase.value=false;
  indices.value=[];
  partial.value=rows.value.map(()=>[]);
}
watch(incoming,()=>setBase(),{flush:'sync'});
async function readBase() {
  const file=basePicker.value?.files?.[0];
  if (!file || !basePicker.value || !incoming.value) return;
  basePicker.value.value='';
  const id=++ticket.value;
  setBase();
  readingBase.value=true;
  try {
    if(file.size>worldLimit) throw new Error('world_size');
    const prior=parseSeriesWorld(await file.text());
    if(id!==ticket.value || !dialog.value?.open) return;
    if(prior.series!==incoming.value.series) throw new Error('wrong_series');
    setBase(prior);
  } catch {
    if(id===ticket.value) badBase.value=true;
  } finally {
    if(id===ticket.value) readingBase.value=false;
  }
}
const selection = computed(()=>rows.value.flatMap((row,i)=>{
  if (indices.value.includes(i)) return [row.entry];
  if (!row.local || !partial.value[i]?.length) return [];
  return [selectWorldFields(row.local,row.fields.filter(field=>partial.value[i].includes(field.label)))];
}));
const snapshot = computed(()=>{
  if(incoming.value || !series.value.trim() || !edition.value.trim() || !selection.value.length) return '';
  try { return exportSeriesWorld(series.value,edition.value,selection.value); }
  catch { return ''; }
});
const preview=ref<HTMLElement>();
const primary=ref<HTMLButtonElement>();
const plan=shallowRef<ReturnType<typeof previewSeriesWorld>>();
const undo=shallowRef<{source:string;result:string}>();
const needsReview=computed(()=>rows.value.some((row,i)=>row.status==='changed' &&
  (indices.value.includes(i) || partial.value[i]?.length)));
watch(selection,()=>{plan.value=undefined;},{flush:'sync'});
function cancelPlan(){
  plan.value=undefined;
  nextTick(()=>primary.value?.focus());
}
function restore(){
  if(!undo.value || undo.value.result!==props.source || props.busy) return;
  const original=undo.value.source;
  undo.value=undefined;
  emit('apply',original);
  dialog.value?.close();
}
const brief = computed(()=>{
  if (!selection.value.length || incoming.value || !visible.value) return '';
  try {
    return t('seriesSuggest.prompt') + '\n' + exportSeriesWorld(series.value.trim() || t('seriesWorld.short'),
      edition.value.trim() || '1',selection.value);
  } catch { return ''; }
});
watch(brief,()=>{copyState.value='copy';});
async function copyBrief() {
  try {
    await navigator.clipboard.writeText(brief.value);
    copyState.value='copied';
  } catch {copyState.value='manual';}
}
function fromShelf(world:SeriesWorld,asBase:boolean,previous?:SeriesWorld) {
  ticket.value++;
  error.value=false;
  if (asBase) {
    if (incoming.value?.series===world.series) setBase(world);
    return;
  }
  review(world);
  if (previous?.series===world.series) setBase(previous);
}
function review(world:SeriesWorld) {
  incoming.value=world;
  partial.value=rows.value.map(()=>[]);
  indices.value=rows.value.flatMap((row,i)=>row.status==='new' ? [i] : []);
  reply.value='';
}
function readReply() {
  ticket.value++;
  indices.value=[];
  partial.value=[];
  incoming.value=undefined;
  error.value=false;
  try { review(parseSeriesWorld(reply.value.trim())); }
  catch {error.value=true;}
}
const missing = computed(()=>worldDependencies(selection.value,[
  ...selection.value.map(entry=>entry.title),...(incoming.value ? local.value.map(entry=>entry.title) : []),
]));
const ready = computed(()=>!badBase.value && !readingBase.value && !!selection.value.length && (incoming.value ? !props.busy : !!(series.value.trim() && edition.value.trim())));

function chooseLocal() {
  ticket.value++;
  error.value=false;
  incoming.value=undefined;
  partial.value=[];
  indices.value=rows.value.flatMap((row,i)=>local.value[i].index===props.active && row.status!=='ambiguous' ? [i] : []);
}
function open() {
  visible.value=true;
  chooseLocal();
  dialog.value?.showModal();
}
function reset() {
  ticket.value++;
  visible.value=false;
  reply.value='';
  incoming.value=undefined;
  partial.value=[];
  indices.value=[];
}
watch(()=>props.project,()=>{undo.value=undefined;reset();dialog.value?.close();});
watch(()=>props.source,()=>{
  if(undo.value?.result!==props.source) undo.value=undefined;
  if (!visible.value) return;
  reset();
  dialog.value?.close();
});
async function readFile() {
  const file = picker.value?.files?.[0];
  if (!file || !picker.value) return;
  picker.value.value='';
  const id = ++ticket.value;
  reply.value='';
  incoming.value=undefined;
  partial.value=[];
  error.value=false;
  indices.value=[];
  try {
    if (file.size>worldLimit) throw new Error('world_size');
    const raw = await file.text();
    if (id!==ticket.value || !dialog.value?.open) return;
    review(parseSeriesWorld(raw));
  } catch {
    if (id===ticket.value) error.value=true;
  }
}
function finish() {
  if (!ready.value) return;
  try {
    if (incoming.value) {
      const next=plan.value ?? previewSeriesWorld(props.source,selection.value);
      if (!plan.value && needsReview.value) {
        plan.value=next;
        nextTick(()=>preview.value?.focus());
        return;
      }
      undo.value={source:props.source,result:next.result};
      emit('apply',next.result);
    } else {
      const data=exportSeriesWorld(series.value,edition.value,selection.value);
      downloadBlob(new Blob([data],{type:'application/json'}),'SparkArc.world.json');
    }
    dialog.value?.close();
  } catch { error.value=true; }
}
</script>

<style scoped>
button,nav,header,footer {display:flex;align-items:center;gap:7px}
button {background:none;color:inherit;font:inherit;border:none;cursor:pointer;padding:6px 9px;border-radius:7px}
button:hover,button[aria-pressed=true],footer button {color:var(--spark-revision-mark);background:linear-gradient(105deg,var(--spark-revision-wash),transparent)}
button:disabled {opacity:.45;cursor:default}
.launch {font-size:14px;color:var(--spark-revision-mark);flex:none}
dialog {color:var(--spark-text);background:var(--spark-revision-paper);padding:0;width:min(670px,94vw);border:1px solid var(--spark-revision-rule);border-radius:14px}
dialog::backdrop {background:color-mix(in srgb,var(--spark-text) 23%,transparent)}
.sheet {padding:0 clamp(14px,3vw,28px);max-height:84dvh;overflow:auto;overflow-wrap:anywhere;background:radial-gradient(ellipse at 95% 5%,var(--spark-revision-wash),transparent 50%)}
header,footer {justify-content:space-between;padding:15px 0;flex-wrap:wrap}
header strong {font-size:21px;font-weight:500}
nav {margin-bottom:16px;flex-wrap:wrap}
footer p {width:100%}
footer {position:sticky;bottom:0;background:var(--spark-revision-paper);border-top:1px solid var(--spark-revision-rule)}
.preview article {display:block}
.preview b,.preview small {display:block;margin:6px 0}
.preview del {text-decoration-color:var(--spark-revision-mark);color:var(--spark-text-muted)}
.preview pre {padding:6px 10px;border-inline-start:2px solid var(--spark-revision-rule)}
.preview pre:last-child {background:linear-gradient(105deg,var(--spark-revision-wash),transparent)}
.baseline {display:flex;align-items:center;flex-wrap:wrap;gap:6px;padding:8px;background:linear-gradient(100deg,var(--spark-revision-wash),transparent);margin-bottom:10px}
.baseline small {flex-basis:100%}
.old {margin-top:8px;border-inline-start:2px solid var(--spark-revision-rule);padding-inline-start:10px}
.fields small {display:block;margin:0}
.names,.pair {display:grid;grid-template-columns:2fr 1fr;gap:14px}
.names input {min-width:0;color:inherit;font:inherit;padding:8px 0;border:none;border-bottom:1px solid var(--spark-revision-rule);background:none}
article {display:grid;grid-template-columns:20px minmax(0,1fr);align-items:start;gap:8px;border-top:1px dashed var(--spark-revision-rule);padding:12px 0}
article input {margin-top:5px;accent-color:var(--spark-revision-mark)}
summary {cursor:pointer}
small {color:var(--spark-revision-mark);margin-inline:6px}
.pair {grid-template-columns:repeat(2,minmax(0,1fr));margin-top:10px}
pre {white-space:pre-wrap;font:inherit;line-height:1.75;margin:5px 0}
textarea {display:block;width:100%;box-sizing:border-box;resize:vertical;padding:10px;border-radius:8px;color:inherit;background:transparent;border:1px solid var(--spark-revision-rule);font:inherit}
.propose {margin-block:14px;color:var(--spark-revision-mark)}
.propose button {margin:4px 0 10px auto}
.fields label {display:flex;gap:8px;align-items:baseline;padding:5px;cursor:pointer}
.fields {margin-top:12px;background:linear-gradient(100deg,var(--spark-revision-wash),transparent);padding:10px}
p,footer span,aside {font-size:14px;line-height:1.65;color:var(--spark-text-muted)}
aside,[role=alert] {color:var(--spark-revision-mark);padding-block:10px}
@media(max-width:650px){.launch span{display:none}.pair {grid-template-columns:1fr}}
</style>
