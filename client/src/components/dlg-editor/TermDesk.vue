<template>
  <section class="terms" :aria-busy="busy">
    <header>
      <button :disabled="busy" @click="back"><ChevronLeft :size="15" />{{ t('revealStudy.back') }}</button>
      <button v-if="saved" :disabled="busy" @click="reload">{{ t('terms.sync') }}</button>
    </header>
    <p v-if="error" role="alert">{{ t(error) }}
      <button v-if="!scope || (!review && saved)" :disabled="busy" @click="reload">{{ t('terms.sync') }}</button>
    </p>
    <template v-if="review">
      <h3>{{ review.sheet.word }} → {{ review.sheet.replacement }}</h3>
      <div v-if="review.sheet.variants" class="variants">
        <span v-for="(value,role) in review.sheet.variants" :key="role">{{ t('terms.'+role) }} · {{ value }}</span>
      </div>
      <p>{{ t('terms.saved',{n:review.receipts.filter(Boolean).length,total:chapters.length}) }}</p>
      <details v-if="kept.length">
        <summary>{{ t('terms.preserved',{n:kept.length}) }}</summary>
        <p v-for="(row,i) in kept" :key="i">{{ row.path }} · {{ t('terms.'+row.role) }} · {{ row.matched }}</p>
      </details>
      <TermRecheck :sheet="review.sheet" :pages="recheckPages" :paths="flatOptions.map(x=>x.value)"
        :disabled="disabled || busy" @scan="scanTerms" @open="emit('open',$event)" @follow="follow"/>
      <div v-for="(chapter,i) in chapters" :key="chapter.path" class="chapter">
        <span>{{ chapter.path }} · {{ chapter.edits.length }}</span>
        <button v-if="review.receipts[i]" :disabled="busy" @click="emit('review',review.receipts[i]!.request_id)">
          {{ t('reviewDesk.'+review.receipts[i]!.status) }}
          <small v-if="review.receipts[i]!.status === 'committed'">{{ review.receipts[i]!.selected?.length ?? chapter.edits.length }}/{{ chapter.edits.length }}</small>
          <ChevronRight :size="15" />
        </button>
        <button v-else :disabled="busy" @click="send([i])">{{ t('revealStudy.send',{count:chapter.edits.length}) }}</button>
        <p v-if="failed[i]" role="alert">{{ t(failed[i]) }}</p>
      </div>
      <button v-if="remaining.length > 1" class="action" :disabled="busy" @click="send(remaining)">
        {{ t('terms.continue',{n:remaining.length}) }}
      </button>
    </template>
    <template v-else-if="!word">
      <p>{{ t('terms.guide') }}</p>
      <TermBatch v-if="library.length>1" :library="library" :busy="busy" :reviewing="reviewing"
        @run="run" @review="emit('review',$event)" v-model:selecting="selecting" />
      <p v-if="!busy && !saved && !library.length && !error">{{ t('terms.empty') }}</p>
      <button v-for="sheet in selecting ? [] : library" :key="sheet.id" class="chapter" :disabled="busy" @click="saved=sheet.id; reload()">
        <span>{{ sheet.word }} → {{ sheet.replacement }}</span><small>{{ sheet.count }}</small><ChevronRight :size="15" />
      </button>
    </template>
    <template v-else-if="!saved">
      <p v-if="session.origin">{{ t('termAudit.fresh',{n:matches.length}) }}</p>
      <div class="rename">
        <b>{{ word }}</b><ArrowRight :size="16" />
        <input v-model="replacement" maxlength="128" :disabled="busy" :aria-label="t('terms.to')" :placeholder="t('terms.to')" />
      </div>
      <details>
        <summary>{{ t('addressForms.title') }} <small v-if="Object.keys(forms).length"> · {{ Object.keys(forms).length }}</small></summary>
        <p>{{ t('addressForms.hint') }}</p>
        <label class="form" v-for="role in addressRoles" :key="role">
          {{ t('terms.'+role) }}
          <input v-model="variants[role]" maxlength="128" :disabled="busy" :placeholder="replacement || t('terms.to')" />
        </label>
      </details>
      <p v-if="badForm" role="alert">{{ t('addressForms.invalid') }}</p>
      <p>{{ t('terms.hint') }}</p>
      <p v-if="pages.at(-1)?.next_cursor">{{ t('revealStudy.more') }}
        <button :disabled="busy" @click="more">{{ t('novelSearch.more') }}</button>
      </p>
      <p v-if="found.skipped.length">{{ t('revealStudy.skipped') }} {{ found.skipped.join(' · ') }}</p>
      <p v-if="range.different">{{ t('terms.case') }}</p>
      <p v-if="lost" role="alert">{{ t('terms.lost') }}</p>
      <p v-if="range.expired" role="alert">{{ t('novelSearch.changed') }}</p>
      <p v-else-if="session.after">{{ t('witness.scope') }}</p>
      <p v-if="session.subject">{{ t('identityStudy.only',{name:session.subject,n:matches.length}) }}</p>
      <p v-if="session.boundary">{{ t('turningName.hint') }}</p>
      <TermRange v-if="matches.length>1" :boundary="session.boundary" v-model="choices" :matches="matches" :replacement="replacement"
        :variants="forms" :disabled="busy || !!lost" :partial="!!pages.at(-1)?.next_cursor || !!found.skipped.length" />
      <details v-if="matches.length > 1" class="audit">
        <summary>{{ t('termLook.title', { n: byChapter.size, left: matches.length - marks.length }) }}</summary>
        <p>{{ t('termLook.scope') }}</p>
        <div class="index">
          <button v-for="row in progress" :key="row.path" type="button" :aria-pressed="filter === row.path"
            @click="filter = filter === row.path ? '' : row.path">
            <span>{{ row.name }}</span>
            <small>{{ t('termLook.count',row) }}</small>
          </button>
        </div>
      </details>
      <select v-if="byChapter.size > 1" v-model="filter" class="filter" :aria-label="t('terms.chapter')">
        <option value="">{{ t('terms.chapter') }}</option>
        <option v-for="[path,entries] in byChapter" :key="path" :value="path">{{ entries[0].hit.display_path }} · {{ entries.length }}</option>
      </select>
      <div v-if="matches.length > 1" class="look">
        <select v-model="lens" :aria-label="t('termLook.all')">
          <option v-for="mode in modes" :key="mode" :value="mode">
            {{ t(mode === 'other' || addressRoles.some(role=>role===mode) ? 'terms.'+mode : 'termLook.'+mode) }} · {{ counts[mode] }}
          </option>
        </select>
        <button type="button" :aria-pressed="reading" @click="reading=!reading">
          <BookOpen :size="15" />{{ t('termLook.read') }}
        </button>
      </div>
      <p v-if="reading">{{ t('termLook.single') }}</p>
      <p v-if="lens !== 'all' || filter" role="status">
        {{ t('termLook.filtered',{ n:counts[lens] }) }}
        <button type="button" @click="filter='';lens='all'">{{ t('termLook.reset') }}</button>
      </p>
      <div v-for="[path,entries] in shown" :key="path">
        <header class="chapter">
          <b>{{ entries[0].hit.display_path }}</b>
          <button v-if="lens === 'all'" :disabled="busy || entries.length !== byChapter.get(path)?.length" @click="selectChapter(entries)">{{ t('terms.choose') }}</button>
        </header>
        <article v-for="{hit,key} in entries" :key="key">
          <button class="quote" :disabled="busy || disabled" @click="emit('open',hit)">
            {{ hit.before }}<mark v-if="!reading || !proposed(key)">{{ hit.matched }}</mark><ins v-if="proposed(key)" :class="{ flow:reading }">{{ proposed(key) }}</ins>{{ hit.after }}
          </button>
          <div class="tools">
            <button :disabled="busy || choices[key]?.role === 'other'" :aria-pressed="!!choices[key] && !choices[key].keep" @click="decide(key,false)">
              <Check :size="14" />{{ t('terms.change') }}
            </button>
            <button :disabled="busy" :aria-pressed="!!choices[key]?.keep" @click="decide(key,true)">
              <LockKeyhole :size="14" />{{ t('terms.keep') }}
            </button>
            <select v-if="choices[key]" :aria-label="t('terms.plain')" :value="choices[key].role" :disabled="busy"
              @change="classify(key,($event.target as HTMLSelectElement).value as Usage)">
              <option v-for="role in usages" :key="role" :value="role">{{ t('terms.'+role) }}</option>
            </select>
          </div>
        </article>
      </div>
      <button v-if="hasMore" @click="visibleCount+=60">{{ t('terms.show') }}</button>
      <footer v-if="marks.length">
        <span>{{ t('terms.total',{n:marks.length-preserved,k:preserved}) }}</span>
        <span v-if="limit">{{ t('terms.limit') }}</span>
        <button class="action" :disabled="busy || range.expired || limit || badForm || !!lost || !scope || !replacement.trim() || replacement === word" @click="save">
          {{ t('terms.save') }}
        </button>
      </footer>
    </template>
  </section>
</template>
<script setup lang="ts">
import TermRecheck from './TermRecheck.vue';
import {continueTerms} from '@/services/termSheet';
import TermBatch from './TermBatch.vue';
import { computed, onBeforeUnmount, onMounted, ref, toRefs, watch } from 'vue';
import { ArrowRight, BookOpen, Check, ChevronLeft, ChevronRight, LockKeyhole } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import { workScope } from '@/services/workScope';
import TermRange from './TermRange.vue';
import { termScope, termLimit, addressFor, addressRoles, markedTerms, termChapters, termApi, usages, type newTerms, type TermReview, type TermSummary, type Usage } from '@/services/termSheet';
import { searchNovel, type NovelHit, type NovelPage } from '@/services/novelSearch';
import { readingMarks, type ReadingMark } from '@/services/revealStudy';
import { batchLimit } from '@/services/reviewSelection';
import { useStoryFileOptions } from '@/composables/useStoryFileOptions';

const props = defineProps<{project:string; session:ReturnType<typeof newTerms>; disabled:boolean; reviewing:boolean}>();
const emit = defineEmits<{back:[];review:[id:string];open:[hit:NovelHit];follow:[session:ReturnType<typeof newTerms>]}>();
const {t} = useI18n();
const { flatOptions } = useStoryFileOptions(() => '');
const {word,pages,choices,replacement,scope,saved,variants} = toRefs(props.session);
const forms = computed(() => Object.fromEntries(Object.entries(variants.value).filter(([,v]) => !!v)));
const badForm = computed(() => Object.values(forms.value).some(value => !value.trim() || value === word.value));
const found = computed(() => readingMarks(pages.value,flatOptions.value.map(x=>x.value)));
const range = computed(() => termScope(found.value.marks,word.value,props.session.after));
const matches = computed(() => range.value.matches);
const byChapter = computed(() => {
  const map = new Map<string,ReadingMark[]>();
  for (const m of matches.value) {
    if (!map.has(m.hit.path)) map.set(m.hit.path,[]);
    map.get(m.hit.path)!.push(m);
  }
  return map;
});
const filter = ref('');
const modes = ['all','pending','changing','kept',...usages] as const;
type Lens = typeof modes[number];
const lens = ref<Lens>('all');
const reading = ref(false);
const visibleCount = ref(60);
watch([filter,lens],()=>{visibleCount.value=60;});

function proposed(key:string) {
  const item = choices.value[key];
  return item && !item.keep && item.role !== 'other' ? addressFor(item.role,replacement.value,forms.value) : '';
}
function status(key:string) {
  const item = choices.value[key];
  if (!item) return 'pending';
  return item.keep || item.role === 'other' ? 'kept' : 'changing';
}
const progress = computed(() => Array.from(byChapter.value, ([path, entries]) => {
  const row = {path, name: entries[0].hit.display_path, pending:0, kept:0, changing:0};
  for (const {key} of entries) row[status(key)]++;
  return row;
}));
const counts = computed(() => {
  const totals = Object.fromEntries(modes.map(mode => [mode,0])) as Record<Lens,number>;
  for (const {hit,key} of matches.value) {
    if (filter.value && filter.value !== hit.path) continue;
    totals.all++;
    totals[status(key)]++;
    const role = choices.value[key]?.role;
    if (role) totals[role]++;
  }
  return totals;
});
const shown = computed(() => {
  const groups = new Map<string,ReadingMark[]>();
  let left = visibleCount.value;
  for (const [path,entries] of byChapter.value) {
    if (filter.value && filter.value !== path) continue;
    const rows = lens.value === 'all' ? entries : entries.filter(({key}) =>
      status(key) === lens.value || choices.value[key]?.role === lens.value);
    if (!rows.length) continue;
    groups.set(path,rows.slice(0,left));
    left -= rows.length;
    if (left <= 0) break;
  }
  return groups;
});
const hasMore = computed(() => counts.value[lens.value] > visibleCount.value);
const marks = computed(() => markedTerms(matches.value,choices.value));
const lost = computed(() => Object.keys(choices.value).length - marks.value.length);
const preserved = computed(() => marks.value.filter(m=>m.keep).length);
const limit = computed(() => termLimit(marks.value));
const review = ref<TermReview>();
const kept = computed(() => review.value?.sheet.marks.filter(m=>m.keep) ?? []);
const chapters = computed(() => termChapters(review.value?.sheet.marks ?? []));
const remaining = computed(() => (review.value?.receipts ?? []).flatMap((item,i)=>item?[]:[i]).slice(0,batchLimit));
const library = ref<TermSummary[]>([]);
const selecting = ref(false);
const error = ref('');
const failed = ref<Record<number,string>>({});
const busy = ref(false);
defineExpose({busy});
const controller = new AbortController();
const {signal} = controller;
onBeforeUnmount(()=>controller.abort());
onMounted(reload);
watch(()=>props.reviewing,(shown,was)=>{if (!shown && was && saved.value) void reload();});

function decide(key:string,keep:boolean) {
  if (choices.value[key]?.keep === keep) delete choices.value[key];
  else choices.value[key] = {keep,role:choices.value[key]?.role ?? 'plain'};
}
function classify(key:string,role:Usage) {
  choices.value[key].role = role;
  if (role === 'other') choices.value[key].keep = true;
}
function selectChapter(entries:ReadingMark[]) {
  for (const {key} of entries) choices.value[key] ??= {keep:false,role:'plain'};
}
function back() {
  if (!word.value && saved.value) { saved.value = ''; review.value = undefined; void reload(); }
  else if (saved.value || !Object.keys(choices.value).length || window.confirm(t('revealStudy.resetWarning'))) emit('back');
}

async function run(task:(api:ReturnType<typeof termApi>)=>Promise<void>) {
  if (busy.value) return;
  busy.value = true;
  error.value = '';
  try {
    scope.value ||= await workScope(props.project,signal);
    if (!signal.aborted) await task(termApi(props.project,scope.value,signal));
  } catch (e) {
    if (!signal.aborted) error.value = e instanceof Error && ['409','412'].includes(e.message) ? 'terms.lost' : 'terms.failed';
  } finally { busy.value = false; }
}
const recheckPages=ref<NovelPage[]>([]);
function follow(hits:NovelHit[]) {
  if (!review.value || busy.value || props.disabled || !hits.length || !scope.value) return;
  emit('follow',continueTerms(review.value.sheet,hits,scope.value));
}
watch(saved,()=>{recheckPages.value=[];});
function scanTerms(more:boolean) {
  const sheet=review.value?.sheet;
  const cursor=more ? recheckPages.value.at(-1)?.next_cursor : '0:0';
  if (!sheet || !cursor || busy.value || props.disabled) return;
  return run(async(api)=>{
    if (!more) recheckPages.value=[];
    const result=await api.recheck(sheet.id,cursor);
    if (!signal.aborted && saved.value===sheet.id) recheckPages.value.push(result);
  });
}
function reload() {
  recheckPages.value=[];
  return run(async api => {
    failed.value = {};
    if (saved.value) review.value = await api.open(saved.value);
    else if (!word.value) library.value = (await api.list()).items;
  });
}
function more() {
  const cursor = pages.value.at(-1)?.next_cursor;
  if (cursor) return run(async () => {
    const result = await searchNovel(props.project,word.value,cursor,signal);
    if (!signal.aborted) pages.value.push(result);
  });
}
function save() {
  return run(async api => {
    const sheet = await api.save(props.session.key,{word:word.value,replacement:replacement.value,marks:marks.value,variants:forms.value});
    saved.value = sheet.id;
    review.value = await api.open(sheet.id);
  });
}
function send(indices:number[]) {
  return run(async api => {
    for (const index of indices) {
      if (signal.aborted || !review.value || review.value.receipts[index]) break;
      delete failed.value[index];
      try { review.value.receipts[index] = await api.send(saved.value,index); }
      catch (e) {
        if (e instanceof Error && ['409','404'].includes(e.message)) failed.value[index] = 'reviewDesk.stale';
        else throw e;
      }
    }
  });
}
</script>
<style scoped>
.terms { color:var(--spark-revision-ink); overflow-wrap:anywhere; }
header,.chapter,.tools,footer,.rename { display:flex; gap:8px; align-items:center; }
header,.chapter,footer { justify-content:space-between; flex-wrap:wrap; }
.chapter { width:100%; padding:10px 0; border-bottom:1px solid var(--spark-revision-rule); }
.chapter > :first-child { flex:1; min-width:6em; text-align:start; }
.chapter p { width:100%; }
p,summary { font-size:.9em; line-height:1.65; margin:10px 0; }
button,select,input { font:inherit; color:inherit; border:0; border-radius:6px; background:none; min-width:0; }
button,summary,select { color:var(--spark-revision-mark); cursor:pointer; }
button { display:inline-flex; gap:5px; align-items:center; padding:7px 5px; }
button:disabled { opacity:.53; cursor:default; }
button:hover:not(:disabled),button[aria-pressed=true],mark { background:var(--spark-revision-wash); color:var(--spark-revision-mark); }
button[aria-pressed=true] { box-shadow:inset 0 -2px var(--spark-revision-mark); }
input,select { padding:7px; background:var(--spark-revision-paper); border:1px solid var(--spark-revision-rule); }
.rename { margin:12px 0; }
.variants { display:flex; flex-wrap:wrap; gap:6px 14px; color:var(--spark-revision-mark); }
.form { display:grid; grid-template-columns:minmax(5em, 1fr) minmax(0, 2fr); align-items:center; gap:10px; margin-bottom:6px; }
.filter { width:100%; }
.audit { margin:.75rem 0; border-block:1px solid var(--spark-revision-rule); }
.index { max-height:29dvh; overflow:auto; overscroll-behavior:contain; }
.index button { display:flex; justify-content:space-between; flex-wrap:wrap; width:100%; text-align:start; }
.index small { color:var(--spark-text-muted); }
.look { display:flex; flex-wrap:wrap; gap:.5rem; align-items:center; margin-top:.5rem; }
.look select { flex:1; min-width:8rem; max-width:100%; }
ins.flow { margin:0; text-decoration:none; background:linear-gradient(transparent 70%,var(--spark-revision-wash)); }
.rename b { max-width:45%; }
.rename input { flex:1; }
.tools { flex-wrap:wrap; font-size:.9em; }
article { padding:8px 0; }
.quote { display:block; width:100%; line-height:1.75; text-align:start; color:inherit; white-space:pre-wrap; }
ins { margin-left:4px; text-underline-offset:4px; color:var(--spark-revision-mark); }
footer { position:sticky; bottom:0; padding:8px; border-top:1px solid var(--spark-revision-rule); background:var(--spark-revision-paper); }
.action { border:1px solid var(--action-edge); background:var(--action-paper); padding:8px 12px; }
</style>
