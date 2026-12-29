<template>
  <section class="study" ref="root">
    <header>
      <button type="button" :disabled="busy" @click="leave"><ChevronLeft :size="16" />{{ t('revealStudy.back') }}</button>
      <button type="button" v-if="marks.length && !thread" @click="download"><Download :size="15" />{{ t('revealStudy.download') }}</button>
    </header>
    <p>{{ scope }}</p>
    <template v-if="identity">
      <small>{{ t('identityStudy.limits') }}</small>
      <details v-if="identity.skipped.length">
        <summary>{{ t('identityStudy.review',{n:identity.skipped.length}) }}</summary>
        <p v-for="note in identity.skipped" :key="note.id">{{ note.hit.display_path }} · {{ note.hit.matched }} · {{ note.text }}</p>
      </details>
    </template>
    <p v-if="skipped.length" role="alert">{{ t('revealStudy.skipped') }} · {{ skipped.join(' · ') }}</p>
    <p v-if="pages.at(-1)?.next_cursor">
      {{ t('revealStudy.more') }}
      <button type="button" @click="loadMore" :disabled="busy">{{ t('novelSearch.more') }}</button>
    </p>
    <p v-if="loadError" role="alert">{{ t('novelSearch.error') }}</p>
    <p v-if="marks.length < 2 || lostAnchor">{{ t(lostAnchor ? 'novelSearch.changed' : 'revealStudy.few') }}</p>
    <template v-else>
      <template v-if="!thread">
      <div class="dial">
        <p>{{ t('revealStudy.help') }}</p>
        <input v-model="intent" maxlength="160" :aria-label="t('revealStudy.kind')" :placeholder="t('revealStudy.kind')" />
        <label>{{ t('revealStudy.from') }}
          <select :value="from" @change="anchor = marks[Number(($event.target as HTMLSelectElement).value)].key">
            <option v-for="(item,i) of marks" :key="item.key" :value="i">{{ caption(i) }}</option>
          </select>
        </label>
        <div class="ink" :style="{ '--start': pos(from), '--finish': pos(to) }">
          <div class="guide" aria-hidden="true"><i></i><b></b></div>
          <input type="range" min="0" :max="marks.length - 1" :value="to" :aria-label="t('revealStudy.to')"
            :aria-valuetext="caption(to)" @input="target = marks[Number(($event.target as HTMLInputElement).value)].key" />
        </div>
        <div class="arrival" :key="marks[to].key">
          <small>{{ t('revealStudy.to') }} · {{ marks[to].hit.display_path }} · {{ t('reviewDesk.location', marks[to].hit) }}</small>
          <div>{{ tail(marks[to].hit.before) }}<mark>{{ marks[to].hit.matched }}</mark>{{ head(marks[to].hit.after) }}</div>
        </div>
        <button v-if="!identity && marks[to].hit.matched===word && marks.filter(m=>m.hit.matched===word).length>1"
          type="button" :disabled="busy || disabled"
          @click="emit('terms',termsAtReveal(word,pages,marks,marks[to].key,choices))">
          {{ t('turningName.start') }}
        </button>
      </div>
      <details v-if="identity" class="names">
        <summary>{{ t('identityStudy.names',{name:identity.subject}) }}</summary>
        <small>{{ t('identityStudy.bounds') }}</small>
        <label><input v-model="laterOnly" type="checkbox" />{{ t('identityStudy.later') }}</label>
        <p v-if="!names.size">{{ t('identityStudy.empty') }}</p>
        <div v-else class="tools">
          <button v-for="[word,rows] of names" :key="word" type="button" :disabled="busy || disabled"
            @click="emit('terms',termsForAlias(identity.subject,rows))">
            <PenLine :size="14" />{{ word }} · {{ rows.length }}
          </button>
        </div>
      </details>
      <RevealWitnesses :project="project" :marks="marks" :from="from" :to="to" :disabled="busy || disabled" :caption="caption"
        :session="session" @open="emit('open',$event)">
        <template #after="{index}">
          <button v-if="!identity && index<lastExact" type="button" :disabled="busy || disabled"
            @click="emit('terms',termsAtReveal(word,pages,marks,marks[index].key,choices,'after'))">
            <PenLine :size="14"/>{{ t('witness.rename') }}
          </button>
        </template>
      </RevealWitnesses>
      <header>
        <strong aria-live="polite">{{ t('revealStudy.count', { count: Math.abs(from - to) + 1 }) }}</strong>
        <button @click="all = !all">{{ t(all ? 'revealStudy.affected' : 'revealStudy.full') }}</button>
      </header>
      </template>
      <details v-else class="thread-brief" @toggle="sharing=($event.target as HTMLDetailsElement).open">
        <summary>{{ t('threads.selectForReview') }}</summary>
        <small>{{ t('threads.private') }}</small>
        <ThreadLetter :local="sharing" :marks="marks" :choices="choices" :selected="selected"
          :anchor="anchor" :disabled="busy || disabled" @draft="choices=$event" @locate="locateReply" />
      </details>
      <p v-if="!thread">{{ t('revealStudy.note') }}</p>
      <article v-for="{hit, key, index, effect} in shown" :key="key" :class="{ fixed: choices[key]?.locked }"
        :data-reading-position="thread ? index : undefined" :tabindex="thread ? -1 : undefined">
        <header>
          <small>{{ index + 1 }} · {{ hit.display_path }} · {{ t('reviewDesk.location', hit) }}</small>
          <button :disabled="busy || disabled" @click="emit('open', hit)"><BookOpen :size="14" />{{ t('novelSearch.open') }}</button>
        </header>
        <strong v-if="!thread">{{ t('revealStudy.' + effect) }}</strong>
        <template v-else>
          <button v-if="replyKey===key" @click="backToReply">{{ t('threads.back') }}</button>
          <strong>{{ t(key===anchor ? 'notes.clue' : 'storyTime.payoff') }}</strong>
          <label v-if="sharing && !choices[key]?.locked" class="include">
            <input type="checkbox" v-model="selected" :value="key" />
            {{ t('threads.choose',{n:index+1}) }}
          </label>
        </template>
        <div class="perspectives" v-if="comparing && observers.length">
          <span>{{ t('witness.reader') }} · {{ t('witness.'+knowledgeAt(index,to)) }}</span>
          <span v-for="{witness,at} of observers" :key="witness.id">
            {{ witness.name.trim() || t('witness.who') }} · {{ t('witness.'+knowledgeAt(index,at)) }}
          </span>
        </div>
        <template v-if="identity">
          <p v-for="note in identity.points[key].notes" :key="note.id">
            {{ t('storyTime.'+note.moment?.aspect) }} · {{ note.text }}
          </p>
        </template>
        <div class="quote">{{ hit.before }}<mark>{{ hit.matched }}</mark>{{ hit.after }}</div>
        <small v-if="identity?.points[key]?.overlap">{{ t('identityStudy.overlap') }}</small>
        <details v-else :open="!!choices[key]?.locked || choices[key]?.replacement !== undefined">
          <summary>{{ t('studioTask.tools') }}</summary>
          <div class="tools">
          <button :aria-pressed="!!choices[key]?.locked" :disabled="busy" @click="toggleLock(key)">
            <LockKeyhole :size="14" />{{ t('revealStudy.protect') }}
          </button>
          <button v-if="!choices[key]?.locked" :disabled="busy" @click="toggleEdit(key, hit)">
            <PenLine :size="14" />{{ t(choices[key]?.replacement === undefined ? 'revealStudy.try' : 'revealStudy.reset') }}
          </button>
        </div>
        <template v-if="choices[key]?.replacement !== undefined && !choices[key]?.locked">
          <input v-model="choices[key].replacement" :disabled="busy" maxlength="4096" :aria-label="t('revealStudy.try')" />
          <template v-if="identity">
          <p v-for="note in identity.points[key].notes" :key="note.id">
            {{ t('storyTime.'+note.moment?.aspect) }} · {{ note.text }}
          </p>
        </template>
        <div class="quote">{{ hit.before }}<ins>{{ choices[key].replacement }}</ins>{{ hit.after }}</div>
        <AdaptationImpact v-if="choices[key].replacement !== hit.matched" :project="project" :hit="hit" />
        </template>
        </details>
      </article>
      <footer v-if="groups.length">
        <div v-for="group in groups" :key="group.path">
          <span>{{ group.label }}</span>
          <button v-if="receipts[fingerprint(group)]" :disabled="busy"
            @click="emit('review', receipts[fingerprint(group)].request_id)">
            {{ t('reviewDesk.title') }} · {{ t('reviewDesk.' + receipts[fingerprint(group)].status) }}
          </button>
          <small v-else-if="group.edits.length > 32">{{ t('revealStudy.limit') }}</small>
          <button v-else :disabled="busy || disabled" @click="submit(group)">
            <Send :size="15" />{{ t('revealStudy.send', {count:group.edits.length}) }}
          </button>
        </div>
        <p v-if="error" role="alert">{{ t(error) }}</p>
      </footer>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, toRefs } from 'vue';
import { useI18n } from 'vue-i18n';
import { BookOpen, ChevronLeft, Download, LockKeyhole, PenLine, Send } from '@lucide/vue';
import { searchNovel, type NovelHit } from '@/services/novelSearch';
import { aliasCandidates, termsForAlias, termsAtReveal, type newTerms } from '@/services/termSheet';
import AdaptationImpact from './AdaptationImpact.vue';
import ThreadLetter from './ThreadLetter.vue';
import RevealWitnesses from './RevealWitnesses.vue';
import { knowledgeAt, knowledgeShifts, readingMarks, revealEffect, revisionGroups, witnessPositions } from '@/services/revealStudy';
import { proposeNovelEdits } from '@/services/changes';
import { useStoryFileOptions } from '@/composables/useStoryFileOptions';
import { downloadBlob } from '@/utils/downloadBlob';

const props = defineProps<{ project: string; session: ReturnType<typeof import('@/services/revealStudy').newStudy>; word: string; disabled: boolean }>();
const emit = defineEmits<{ terms:[value:ReturnType<typeof newTerms>]; back: []; open: [hit: NovelHit]; review: [id: string] }>();
const { t } = useI18n();
const { flatOptions } = useStoryFileOptions(() => '');
const { thread, identity, comparing, witnesses, pages, choices, intent, all, anchor, target, receipts } = toRefs(props.session);
const summary = computed(() => readingMarks(pages.value, flatOptions.value.map(x => x.value)));
const marks = computed(() => summary.value.marks);
const laterOnly=ref(false);
const names=computed(()=>identity.value
  ? aliasCandidates(identity.value,laterOnly.value ? marks.value.slice(to.value+1) : marks.value,choices.value)
  : new Map<string, typeof marks.value>());
const lastExact=computed(()=>marks.value.map(m=>m.hit.matched).lastIndexOf(props.word));
const observers=computed(()=>witnessPositions(marks.value,witnesses.value));
const root=ref<HTMLElement>();
const replyKey=ref('');
let returnFocus:HTMLElement|undefined;
function locateReply(key:string) {
  const index=shown.value.find(row=>row.key===key)?.index;
  if(index===undefined) return;
  const article=root.value?.querySelector<HTMLElement>('[data-reading-position="'+index+'"]');
  if(!article) return;
  replyKey.value=key;
  returnFocus=document.activeElement instanceof HTMLElement ? document.activeElement : undefined;
  article.focus({preventScroll:true});
  article.scrollIntoView({block:'center'});
}
function backToReply(){
  const target=returnFocus?.isConnected ? returnFocus : root.value?.querySelector<HTMLElement>('.thread-brief summary');
  target?.focus({preventScroll:true});
  target?.scrollIntoView({block:'center'});
  replyKey.value='';
}
const sharing=ref(false);
const selected=ref<string[]>([]);
const scope = computed(()=>thread.value ? t('threads.range',{n:marks.value.length}) : identity.value
  ? t('identityStudy.scope',{subject:identity.value.subject,n:marks.value.length})
  : t('revealStudy.scope',{count:marks.value.length,word:props.word}));
const skipped = computed(() => summary.value.skipped);

const busy = ref(false);
const error = ref('');
const loadError = ref(false);
const controller = new AbortController();
onBeforeUnmount(() => controller.abort());

const from = computed(() => Math.max(0, anchor.value ? marks.value.findIndex(x => x.key === anchor.value) : marks.value.length - 1));
const to = computed(() => Math.max(0, marks.value.findIndex(x => x.key === target.value)));
const lostAnchor = computed(() => (thread.value && (from.value!==0 || marks.value.length!==pages.value[0].items.length)) ||
  [anchor.value, target.value].some(key => key && !marks.value.some(m => m.key === key)));
const pos = (n: number) => (n / (marks.value.length - 1) * 100) + '%';
const head = (s: string) => [...s].slice(0, 22).join('');
const tail = (s: string) => [...s].slice(-22).join('');
function caption(i: number) {
  const hit = marks.value[i].hit;
  return [i + 1, hit.display_path, tail(hit.before) + hit.matched + head(hit.after)].join(' · ');
}
const list = computed(() => marks.value.map((m,index) => ({ ...m, index, effect: revealEffect(index, from.value, to.value) })));
const shown = computed(() => list.value.filter(m => all.value || m.effect !== 'outside' || choices.value[m.key]));
const groups = computed(() => revisionGroups(marks.value, choices.value));
type Group = ReturnType<typeof revisionGroups>[number];

const fingerprint = (group: Group) => JSON.stringify(group);
function toggleLock(key: string) {
  const choice = choices.value[key] ??= {};
  choice.locked = !choice.locked;
}
function toggleEdit(key: string, hit: NovelHit) {
  const choice = choices.value[key] ??= {};
  choice.replacement = choice.replacement === undefined ? hit.matched : undefined;
}
function mayLeave() {
  return !busy.value && ((!intent.value && !witnesses.value.length && !Object.entries(choices.value).some(([key,c]) => {
    const point=identity.value?.points[key];
    return !!c.locked!==!!(point?.protected || point?.overlap) || c.replacement!==undefined;
  }))
    || window.confirm(t('revealStudy.resetWarning')));
}
defineExpose({ busy });
function leave() { if (mayLeave()) emit('back'); }
async function loadMore() {
  const next = pages.value.at(-1)?.next_cursor;
  if (!next || busy.value) return;
  busy.value = true;
  loadError.value = false;
  try {
    const page = await searchNovel(props.project, props.word, next, controller.signal);
    if (!controller.signal.aborted) pages.value.push(page);
  } catch {
    if (!controller.signal.aborted) loadError.value = true;
  } finally { busy.value = false; }
}
async function submit(group: Group) {
  if (busy.value) return;
  busy.value = true;
  error.value = '';
  try {
    const {path, base, edits} = group;
    const result = await proposeNovelEdits(props.project, { path, base, edits, group: t(thread.value?'threads.rewrite':'revealStudy.title') });
    receipts.value[fingerprint(group)] = result;
  } catch (e) {
    error.value = e instanceof Error && e.message === '409' ? 'reviewDesk.stale' : 'revealStudy.failed';
  } finally { busy.value = false; }
}
function download() {
  const lines = [t('revealStudy.title'), intent.value, scope.value];
  if (identity.value) {
    lines.push(t('identityStudy.limits'));
    if (identity.value.skipped.length) lines.push(t('identityStudy.review',{n:identity.value.skipped.length}));
  }
  if (pages.value.at(-1)?.next_cursor) lines.push(t('revealStudy.more'));
  if (skipped.value.length) lines.push(t('revealStudy.skipped'), ...skipped.value);
  if (observers.value.length) lines.push(t('witness.guide'));
  if (!lostAnchor.value) {
    for (const {witness,at} of observers.value) {
      const changes=knowledgeShifts(from.value,to.value,at);
      if (!changes.length) continue;
      lines.push('', (witness.name.trim() || t('witness.who'))+' · '+t('witness.afterReading'));
      for (const {first,last,original,revised} of changes) {
        lines.push((first===last ? String(first+1) : (first+1)+'–'+(last+1))+' · '+
          t('witness.'+original)+' → '+t('witness.'+revised));
      }
    }
  }
  for (const {index, hit, key, effect} of list.value) {
    const choice = choices.value[key];
    lines.push('', (index + 1) + ' · ' + hit.display_path + ' · ' + t('reviewDesk.location', hit),
      lostAnchor.value ? t('novelSearch.changed') : t('revealStudy.' + effect), hit.before + '【' + hit.matched + '】' + hit.after);
    for (const note of identity.value?.points[key].notes ?? []) lines.push(t('storyTime.'+note.moment?.aspect)+' · '+note.text);
    if (observers.value.length) {
      if (!lostAnchor.value) lines.push(t('witness.reader')+' · '+t('witness.'+knowledgeAt(index,from.value))+' → '+t('witness.'+knowledgeAt(index,to.value)));
      for (const {witness,at} of observers.value) {
        lines.push((witness.name.trim() || t('witness.who'))+' · '+t('witness.'+knowledgeAt(index,at)));
      }
    }
    if (choice?.locked) lines.push(t('revealStudy.protect'));
    else if (choice?.replacement?.trim() && choice.replacement !== hit.matched) lines.push('→ ' + choice.replacement);
  }
  downloadBlob(new Blob([lines.join('\n')], { type: 'text/plain;charset=utf-8' }), 'reveal.txt');
}
</script>

<style scoped>
article[data-reading-position]:focus { outline:1px dashed var(--spark-revision-mark); outline-offset:3px; background:linear-gradient(110deg,var(--spark-revision-wash),transparent); }
.thread-brief { padding:.7rem; background:linear-gradient(105deg,var(--spark-revision-wash),transparent); }
.thread-brief summary { color:var(--spark-revision-mark); cursor:pointer; }
.study .include { display:flex; gap:.5em; align-items:center; cursor:pointer; }
.study .include input[type="checkbox"] { width:1.1rem; height:1.1rem; accent-color:var(--spark-revision-mark); }
.study { color: var(--spark-revision-ink); font: inherit; line-height: 1.6; overflow-wrap: anywhere; }
header, button, .tools, footer div { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
header, footer div { justify-content: space-between; }
p, small { font-size: .88em; margin: 6px 0; }
button, select, input { color: inherit; font: inherit; min-width: 0; border: 1px solid var(--spark-revision-rule);
  border-radius: 8px; background: var(--spark-revision-paper); padding: 7px 10px; }
button { cursor: pointer; font-size: .91em; gap: 5px; transition: background-color .2s; }
button:disabled { opacity: .6; cursor: wait; }
header button { border: 0; background: transparent; color: var(--spark-revision-mark); }
button:hover, button[aria-pressed=true], footer button { background: var(--action-paper); color: var(--action-ink); }
button[aria-pressed=true] { border-color: currentColor; }
button:focus-visible, input:focus-visible, select:focus-visible { outline: 2px solid var(--spark-revision-mark); outline-offset: 2px; }
select, input { box-sizing: border-box; width: 100%; }
label { display: grid; grid-template-columns: auto minmax(0,1fr); align-items: center; gap: 12px; margin-top: 10px; }
.dial { position: relative; isolation: isolate; padding: 10px 16px 14px; margin-block: 12px; border-block: 1px solid var(--spark-revision-rule);
  background: radial-gradient(ellipse at 87% 85%, color-mix(in srgb, var(--spark-stage-lilac) 15%, transparent), transparent 50%),
  linear-gradient(115deg,var(--spark-revision-wash),transparent); }
.ink { position: relative; margin: 2px 0; height: 46px; color: var(--spark-revision-mark); }
.guide { position: absolute; inset: 50% 11px auto; border-top: 1px dashed currentColor; }
.guide i { position: absolute; top: -5px; height: 10px; left: min(var(--start), var(--finish)); right: calc(100% - max(var(--start), var(--finish)));
  background: currentColor; opacity: .42; clip-path: polygon(0 45%,6% 16%,22% 13%,44% 25%,61% 20%,89% 36%,100% 24%,100% 69%,82% 58%,62% 76%,47% 60%,19% 91%,0 67%); }
.guide b { position: absolute; top: -10px; left: var(--start); height: 20px; border-inline-start: 2px solid currentColor; transform: skew(-9deg); }
.guide::after { content: ''; position: absolute; left: var(--finish); top: 0; width: 18px; height: 18px; transform: translate(-50%,-50%);
  border-radius: 57% 43% 47% 53% / 42% 67% 33% 58%; background: radial-gradient(ellipse at 31% 32%,var(--spark-revision-mark),var(--spark-stage-blue));
  box-shadow: 2px 2px 0 4px color-mix(in srgb,currentColor 14%,transparent),-2px -1px 0 5px color-mix(in srgb,currentColor 12%,transparent); }
.ink input { position: absolute; inset: 0; margin: 0; padding: 0; border: 0; height: 100%; opacity: 0; cursor: ew-resize; }
.ink input::-webkit-slider-thumb { appearance: none; width: 22px; height: 22px; }
.ink input::-moz-range-thumb { width: 22px; height: 22px; }
.ink:focus-within .guide::after { outline: 1px solid currentColor; outline-offset: 7px; }
.arrival { min-height: 4.9em; animation: breathe .22s ease-out; }
@keyframes breathe { from { opacity: .55; transform: translateY(2px); } }
@media (prefers-reduced-motion: reduce) { .arrival { animation: none; } }
article { padding: 10px 0 15px 17px; position: relative; }
article::before { content: ''; position: absolute; left: 3px; top: 0; bottom: 0; width: 1px; background: var(--spark-revision-rule); }
article::after { content: ''; position: absolute; left: 0; top: 25px; width: 7px; height: 7px; border-radius: 50%; background: var(--spark-revision-mark); }
.fixed::after { background: var(--spark-revision-paper); outline: 1px solid; }
.names {margin-block:10px}
.names small,.names label {display:block;margin-top:6px}
.names input {accent-color:var(--spark-revision-mark);vertical-align:middle}
.names button {overflow-wrap:anywhere;max-width:100%}
.perspectives {display:flex;flex-wrap:wrap;gap:2px 14px;color:var(--spark-text-muted);font-size:.86em;margin-block:4px}
.perspectives span:first-child {color:var(--spark-revision-mark)}
.quote { white-space: pre-wrap; margin: 6px 0 10px; line-height: 1.85; }
mark, ins { color: var(--spark-revision-mark); background: var(--spark-revision-wash); font-weight: 600; }
summary { cursor:pointer; font-size:.9em; color:var(--spark-revision-mark); }
.tools { margin-block:8px; }
footer { position: sticky; bottom: 0; padding: 8px; max-height: 24dvh; overflow: auto; background: var(--spark-revision-paper);
  border-top: 1px solid var(--spark-revision-rule); }
footer div { padding: 4px 0; }
[role=alert] { color: var(--spark-revision-cut); }
</style>
