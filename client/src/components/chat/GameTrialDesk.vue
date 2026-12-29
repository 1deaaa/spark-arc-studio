<template>
  <section class="trial" :class="{focused}">
    <div class="paper" ref="stage" :tabindex="focused ? 0 : -1" @keydown="turnPage" :aria-label="t('gameTrial.title')" :aria-busy="busy">
      <TrialLandscape class="distance" />
      <div class="top">
        <strong>{{ displayScene(scene) || t('gameTrial.title') }}</strong>
        <div v-if="trial" class="reading-actions">
          <template v-if="focused">
            <button type="button" :disabled="size<=16" :aria-label="t('trialFocus.smaller')" @click="size-=2"><AArrowDown :size="18"/></button>
            <button type="button" :disabled="size>=32" :aria-label="t('trialFocus.larger')" @click="size+=2"><AArrowUp :size="18"/></button>
          </template>
          <button type="button" :disabled="editing || busy" :aria-pressed="focused" @click="toggleFocus">
            <component :is="focused ? Minimize2 : Maximize2" :size="15"/>{{ t(focused?'trialFocus.exit':'trialFocus.enter') }}
          </button>
          <button v-if="!focused" :disabled="busy || editing" @click="start()"><RotateCcw :size="15" />{{ t('gameTrial.free') }}</button>
        </div>
      </div>
      <small v-if="focused && error" role="alert">{{ t(error) }}</small>
      <div v-if="!trial" class="invitation">
        <BookOpen :size="34" :stroke-width="1.3" />
        <p>{{ intent || t('gameTrial.intro') }}</p>
        <small>{{ t('gameTrial.privacy') }}</small>
        <button v-if="draft.readerFocus" class="primary" :disabled="busy" @click="jump(draft.readerFocus)">
          <Play :size="16"/>{{ t('routeReview.jump') }}
        </button>
        <button :class="{primary:!draft.readerFocus}" :disabled="busy" @click="start()"><Play :size="16" />{{ t('gameTrial.start') }}</button>
      </div>
      <div v-else-if="line && visit" :key="'visit-' + index" class="moment" :style="focused ? {fontSize:size+'px'} : undefined" aria-live="polite">
        <small class="speaker">{{ line.speaker }}</small>
        <small v-if="arrival" :title="arrival">{{ t('gameTrial.arrival', { event: nameOf('events', arrival) }) }}</small>
        <p>{{ line.text }}</p>
        <aside v-if="hostNotes.length && !focused" class="host-note">
          <strong>{{ t('gameHost.here') }}</strong>
          <small v-for="note in hostNotes" :key="note.engine">
            {{ note.engine }} · {{ note.entries.join(' / ') }}
          </small>
          <details v-if="afterLine">
            <summary>{{ t('gameHost.afterLine') }}</summary>
            <small v-if="line.choices.length && chosen!==undefined">{{ t('gameHost.follow',{choice:chosen}) }}</small>
            <span v-for="change in afterLine.changes" :key="change.key">
              {{ nameOf('counters',change.key) }} · {{ stock(moment.counters,change.key) }} → {{ stock(afterLine.counters,change.key) }}
            </span>
            <span v-if="afterLine.mark">{{ nameOf('marks',afterLine.mark) }}</span>
            <small v-if="!afterLine.changes.length && !afterLine.mark">{{ t('gameHost.noEffect') }}</small>
            <small>{{ t('gameHost.simulation') }}</small>
          </details>
        </aside>
        <small v-show="!focused" v-for="(action, i) in line.actions" :key="i" class="cue">
          {{ t('gameTrial.cue') }} · <span :title="action.name">{{ nameOf('actions', action.name) }}</span> {{ action.args.join(' · ') }}
        </small>
        <div v-if="line.choices.length" class="choices">
          <div class="option" v-for="(choice, i) in line.choices" :key="i">
            <button :disabled="busy || editing" :aria-pressed="chosen === i || chosen === choice.label" @click="choose(i)">
              <span>{{ i + 1 }}</span>{{ choice.label }}<ChevronRight :size="15" />
            </button>
            <button v-if="!opening && !focused" :disabled="busy || editing" :aria-label="t('gameTrial.rename') + ' ' + choice.label"
              @click="option = i; replacement = choice.label"><PenLine :size="15" /></button>
          </div>
        </div>
        <form v-if="option !== null" @submit.prevent="revise">
          <label>{{ t('gameTrial.rename') }} · {{ option + 1 }}
            <input v-model="replacement" :disabled="busy" required />
          </label>
          <button :disabled="busy || !replacement.trim()">{{ t('gameTrial.apply') }}</button>
          <button type="button" :disabled="busy" @click="option = null">{{ t('gameExport.dismiss') }}</button>
          <small v-if="error" role="alert">{{ t(error) }}</small>
        </form>
      </div>
      <div v-else class="moment" aria-live="polite" :style="focused ? {fontSize:size+'px'} : undefined">
        <p>{{ t('gameTrial.' + trial.status) }}</p>
        <details v-if="comparison && waiting && !focused" class="signal-review">
          <summary>{{ t('trialMark.pairTitle',{event:nameOf('events',waiting.trial.key)}) }}</summary>
          <div class="echoes">
            <button type="button" :disabled="busy" @click="returnToWait">
              <small><RotateCcw :size="14"/> {{ t('signalReview.wait') }}</small>
              <span>{{ comparison.before || t('signalReview.beforeFirst') }}</span>
            </button>
            <button type="button" :disabled="busy" @click="seekVisit(comparison.step)">
              <small><BookOpen :size="14"/> {{ t('signalReview.arrived') }}</small>
              <span>{{ comparison.after }}</span>
            </button>
          </div>
          <small>{{ t('signalReview.scope') }}</small>
          <div v-for="change in comparison.changes" :key="change.key" class="signal-delta">
            <span>{{ nameOf('counters',change.key) }}</span>
            <b>{{ stock(waiting.trial.counters,change.key) }} → {{ stock(trial.counters,change.key) }}</b>
          </div>
          <small v-if="!comparison.changes.length">{{ t('signalReview.same') }}</small>
          <small v-if="comparison.actions">{{ t('signalReview.actions',{n:comparison.actions}) }}</small>
        </details>
        <button v-if="trial.status === 'event'" class="primary" :disabled="busy" @click="signal">
          {{ t('consequence.simulate', { event: nameOf('events', trial.key) }) }}
        </button>
        <button v-if="opening && !linked && trial.status==='end' && Object.keys(trial.counters).length"
          class="primary" :disabled="busy" @click="emit('carry',trial.counters)">{{ t('walkIn.keep') }}</button>
        <form v-if="gate.length" class="gate" @submit.prevent="supply">
          <label :title="trial.key">{{ nameOf('counters', trial.key) }} {{ gateText }}
            <small>{{ t('gameTrial.stock', { start: stock(path.initial, trial.key), now: stock(trial.counters, trial.key) }) }}</small>
            <select v-if="isQuest(trial.key)" v-model.number="quantity" required>
              <option disabled value="">—</option>
              <option v-for="(state,i) in questStates" :value="i" :key="state">{{ t('quest.'+state) }}</option>
            </select>
            <input v-else type="number" step="1" min="-2147483648" max="2147483647" required v-model.number="quantity" />
          </label>
          <button :disabled="busy || quantity === path.initial[trial.key] || quantity === ''">{{ t('gameTrial.supply') }}</button>
        </form>
      </div>
      <div v-if="trial" class="foot">
        <div v-if="moment && (moment.changes.length || moment.mark)" class="settled" role="status">
          <small>{{ t('gameTrial.settled', { scene: displayScene(previousScene) }) }}</small>
          <span v-for="change in moment.changes" :key="change.key" :title="change.key">
            {{ nameOf('counters', change.key) }}
            <small v-if="change.from !== undefined">{{ displayStock(change.key,change.from) }} →</small>
            <small v-else>{{ t('gameTrial.newValue') }}</small> {{ change.to===undefined ? t('stateEditor.unset') : displayStock(change.key,change.to) }}
          </span>
          <span v-if="moment.mark" :title="moment.mark">✓ {{ nameOf('marks', moment.mark) }}</span>
        </div>
        <small v-for="[key, value] in unchanged" :key="key" :title="key">{{ nameOf('counters', key) }} · {{ displayStock(key,value) }}</small>
        <nav>
          <button :disabled="busy || editing || !index" :aria-label="t('excerpt.previousLine')" @click="index--">
            <ChevronLeft :size="18" />
          </button>
          <span>{{ Math.min(index + 1, trial.visits.length) }} / {{ trial.visits.length }}</span>
          <button :disabled="!canAdvance"
            @click="index++">{{ t('gameTrial.next') }} <ChevronRight :size="16" /></button>
        </nav>
      </div>
    </div>
    <div v-show="!focused" class="notes">
      <p v-if="error && option === null" role="alert">{{ t(error) }}</p>
      <small v-if="busy" role="status">{{ t('excerpt.loading') }}</small>
      <div v-if="!opening || trial?.visits.length" class="modes" role="group" :aria-label="t('gameTrial.title')">
        <button type="button" :aria-pressed="pane==='play'" :disabled="editing" @click="pane='play'">
          <Footprints :size="16"/>{{ t('trialTrail.play') }}
        </button>
        <button v-if="trial?.visits.length" type="button" :aria-pressed="pane==='read'" :disabled="editing" @click="pane='read'">
          <Mail :size="16"/>{{ t('trialTrail.read') }}
        </button>
        <button v-if="!opening" type="button" :aria-pressed="pane==='deliver'" :disabled="editing" @click="pane='deliver'">
          <PackageOpen :size="16"/>{{ t('trialTrail.deliver') }}
        </button>
      </div>
      <section v-show="pane==='play'" class="leaf">
        <template v-if="trial">
          <TrialTrail :trial="trial" :path="path" :index="index" :display-scene="displayScene"
            :disabled="busy || editing" @seek="seekVisit"/>
          <StoryReview v-if="draft.review" v-model:index="reviewIndex" :draft="draft" :review="draft.review" :busy="busy || editing"
            :stale="source !== draft.source || intent !== draft.intent" @jump="jump" />
          <TrialDialogue v-if="routes.length" :intent="intent" :trial="trial" :source="source" :routes="routes"
            :display-scene="displayScene" :disabled="busy || editing" @jump="jump"/>
          <details v-if="routes.length">
            <summary>{{ t('gameTrial.routes') }} · {{ routes.length }}</summary>
            <div class="routes">
              <button v-for="route in routes" :key="route.id" :disabled="busy || editing"
                :aria-pressed="selected === route.id" @click="start(route)">
                <b>{{ route.choices.join(' → ') || route.id }}</b>
                <small v-if="route.initial?.length">{{ route.initial.map(item => nameOf('counters', item.key) + ' · ' + displayStock(item.key,item.value)).join(' · ') }}</small>
                <small>{{ route.stop ? t('gameTrial.' + route.stop) : route.ending }}</small>
              </button>
            </div>
          </details>
          <section v-if="!opening && line?.text && visit && option === null" class="line-edit">
            <button v-if="!editing" :disabled="busy" @click="replacement = line.text; dialogue = true">
              <PenLine :size="15" />{{ t('gameTrial.edit') }} · {{ trial.package.source_map.locations[visit.at].line }}
            </button>
            <template v-else>
              <label>{{ line.speaker }}<input v-model="replacement" :disabled="busy" /></label>
              <button :disabled="busy || !replacement.trim()" @click="revise">{{ t('gameTrial.apply') }}</button>
              <button :disabled="busy" @click="dialogue = false">{{ t('gameExport.dismiss') }}</button>
            </template>
          </section>
        </template>
        <small v-if="source !== draft.source" role="status">{{ t('gameTrial.recheck') }}</small>
        <details v-if="changes.length" class="revisions" open>
          <summary>{{ t('gameTrial.revisions', { count: changes.length }) }}</summary>
          <article v-for="change in changes" :key="change.key">
            <div>
              <small>{{ change.caption }}</small>
              <button :disabled="busy || editing" @click="restore(change)">
                <RotateCcw :size="14" />{{ t('gameTrial.restore') }}
              </button>
            </div>
            <del v-if="change.before">{{ change.before }}</del>
            <ins v-if="change.after">{{ change.after }}</ins>
          </article>
        </details>
        <details class="bookmarks">
          <summary><Bookmark :size="15"/> {{ t('trialMark.title') }}</summary>
          <small>{{ t('trialMark.note') }}</small>
          <small v-if="source!==draft.source">{{ t('trialMark.changed') }}</small>
          <div class="actions">
            <button type="button" v-if="trial" :disabled="busy || editing" @click="saveBookmark()">
              <Download :size="15"/>{{ t('trialMark.save') }}
            </button>
            <button type="button" :disabled="busy || editing" @click="picker?.click()">
              <BookOpen :size="15"/>{{ t('trialMark.load') }}
            </button>
            <input ref="picker" type="file" hidden accept=".json,application/json" @change="resumeBookmark"/>
          </div>
          <details v-if="trial">
            <summary>{{ t('trialMark.caseTitle') }}</summary>
            <small>{{ t('trialMark.caseScope') }}</small>
            <small>{{ t(atSettlement
              ? 'trialMark.engineReady' : 'trialMark.pointOnly') }}</small>
            <button type="button" :disabled="busy || editing" @click="saveBookmark('case')">
              <Download :size="15"/>{{ t('trialMark.caseSave') }}
            </button>
            <section v-if="waiting && atSettlement" class="event-pair">
              <strong>{{ t('trialMark.pairTitle',{event:nameOf('events',waiting.trial.key)}) }}</strong>
              <small>{{ t('trialMark.pairHint') }}</small>
              <button type="button" :disabled="busy || editing" @click="saveBookmark('pair')">
                <Download :size="15"/>{{ t('trialMark.pairSave') }}
              </button>
            </section>
          </details>
          <small v-if="resumed" role="status">{{ t('trialMark.resumed') }}</small>
        </details>
        <small v-if="trial">{{ t('gameTrial.boundary') }}</small>
      </section>
      <section v-if="trial?.visits.length" v-show="pane==='read'" class="leaf">
        <p class="guide">{{ t('trialTrail.readerHint') }}</p>
        <DecisionReading :trial="trial" :index="index" :disabled="busy || editing" :play="choose" />
        <PlayedLetter :project="project" :trial="trial" :path="path"
          :index="index" :disabled="busy || editing" @seek="seekVisit"/>
      </section>
      <section v-if="!opening" v-show="pane==='deliver'" class="leaf">
        <YarnReport v-if="draft.yarn" :bridge="draft.yarn" :source="source" />
        <details>
          <summary>{{ t('gameTrial.source') }}</summary>
          <textarea :value="source" readonly rows="9" :aria-label="t('gameTrial.source')" />
        </details>
        <button @click="download"><Download :size="15" />{{ t('excerpt.download') }}</button>
        <GameHandoff v-if="routes.length" :arc="source" :routes="routes" :labels="draft.labels" v-model:intent="intent"
          :unit="draft.unit" :title="draft.title" :original="draft"
          :can-jump="!!trial && !busy && !editing" @jump="jump" @host="host=$event">
          <template #locate="{ line: sourceLine }">
            <template v-if="stepsByLine.has(sourceLine)">
              <button v-if="stepsByLine.get(sourceLine)?.length === 1" type="button"
                :disabled="busy || editing" @click="revisit(stepsByLine.get(sourceLine)![0], sourceLine)">
                <Footprints :size="15" />{{ t('gameHost.revisit', { n: stepsByLine.get(sourceLine)![0] + 1 }) }}
              </button>
              <select v-else :disabled="busy || editing" :aria-label="t('gameHost.choose')"
                @change="selectVisit($event, sourceLine)">
                <option value="" disabled selected>{{ t('gameHost.choose') }}</option>
                <option v-for="step in stepsByLine.get(sourceLine)" :key="step" :value="step">
                  {{ t('gameHost.revisit', { n: step + 1 }) }}
                </option>
              </select>
            </template>
          </template>
        </GameHandoff>
      </section>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { AArrowDown, AArrowUp, Minimize2, Maximize2, Footprints, Mail, PackageOpen, Bookmark, BookOpen, ChevronLeft, ChevronRight, Download, PenLine, Play, RotateCcw } from '@lucide/vue';
import { bookmarkFile, createBookmark, matchesBookmark, readBookmark } from '@/services/trialBookmark';
import { counterChanges, playTrial, trialPrefix, reviewName, trialMoments, trialPath, type ReviewLabels, type TrialEdit, type GameTrial,
  type ReviewDraft, type ReviewRoute, type TrialPath } from '@/services/gameTrial';
import {questStates,questName} from '@/services/questRules';
import type {OpeningSession,Stock} from '@/services/playOpening';
import TrialLandscape from './TrialLandscape.vue';
import TrialDialogue from './TrialDialogue.vue';
import TrialTrail from './TrialTrail.vue';
import PlayedLetter from './PlayedLetter.vue';
import DecisionReading from './DecisionReading.vue';
import YarnReport from './YarnReport.vue';
import { downloadBlob } from '@/utils/downloadBlob';
import GameHandoff from '../dlg-editor/GameHandoff.vue';
import StoryReview from './StoryReview.vue';
import type {ReaderFocus} from '@/services/gameTrial';
import type { ReviewNote } from '@/services/storyReview';
import type { GameReport, HostPoint, ReplayPoint } from '@/services/gameReport';

const props = defineProps<{ project?:string|null; draft: ReviewDraft; opening?:OpeningSession; linked?:boolean; focusRoute?:ReviewRoute; focusVisit?:number }>();
const emit=defineEmits<{carry:[values:Stock]}>();
onMounted(async()=>{
  if (!props.opening) return;
  const route=props.focusRoute;
  await start(route);
  if (!route || !trial.value) return;
  // 先实跑到终点，停在门槛时保留现场，已完结时显示最后一句。
  const length=trial.value.visits.length;
  const at=props.focusVisit;
  index.value=at!==undefined && trial.value.visits[at] ? at : trial.value.status==='end' ? Math.max(0,length-1) : length;
});
const { t } = useI18n();
const source = ref(props.draft.source);
const stage = ref<HTMLElement>();
const pane=ref<'play'|'read'|'deliver'>('play');
const reviewIndex = ref(0);
const intent = ref(props.draft.intent);
const path = shallowRef(trialPath());
const trial = shallowRef<GameTrial>();
const originalLines = shallowRef<GameTrial['package']['lines']>();
const index = ref(0);
const selected = ref('');
const error = ref('');
const busy = ref(false);
const routes = shallowRef(props.draft.routes);
const dialogue = ref(false);
const option = ref<number | null>(null);
const editing = computed(() => dialogue.value || option.value !== null);
const replacement = ref('');
const quantity = ref<number | string>(1);
const controller = new AbortController();
onBeforeUnmount(() => controller.abort());

const focused=ref(false);
const size=ref(24);
function toggleFocus() {
  focused.value=!focused.value;
  void focusStage();
}
function turnPage(event:KeyboardEvent) {
  if (!focused.value || event.isComposing || event.altKey || event.ctrlKey || event.metaKey ||
      event.shiftKey || (event.target as HTMLElement).closest('input,textarea,select,[contenteditable]')) return;
  if (!['Escape','ArrowLeft','ArrowRight'].includes(event.key)) return;
  event.stopPropagation();
  event.preventDefault();
  if (event.repeat) return;
  if (event.key==='Escape') return toggleFocus();
  if (busy.value || editing.value) return;
  if (event.key==='ArrowLeft' && index.value) index.value--;
  else if (event.key==='ArrowRight' && canAdvance.value) index.value++;
}
const visit = computed(() => trial.value?.visits[index.value]);
const line = computed(() => visit.value && trial.value?.package.lines[visit.value.at]);
const canAdvance=computed(()=>!busy.value && !editing.value && !!trial.value && !!visit.value &&
  !(index.value===trial.value.visits.length-1 && trial.value.status==='choice'));
const chosen = computed(() => visit.value && path.value.choices[visit.value.choices]);
const arrival = computed(() => {
  const count = visit.value?.events ?? 0;
  return count > (trial.value?.visits[index.value - 1]?.events ?? 0) ? path.value.events[count - 1] : '';
});
const scene = computed(() => line.value?.scene ?? trial.value?.package.lines[trial.value.pending ?? -1]?.scene);
const gate = computed(() => {
  const run = trial.value;
  if (!run || !['blocked', 'missing'].includes(run.status)) return [];
  return run.package.rules?.find(rule => rule.entry === run.pending)?.tests.filter(test => test.key === run.key) ?? [];
});
function isQuest(key:string) {
  return props.opening?.quests.includes(key);
}
function displayScene(name:string|undefined) {
  return name && props.opening && Object.hasOwn(props.opening.titles,name) ? props.opening.titles[name] : name;
}
function displayStock(key:string,value:number) {
  return isQuest(key) && questStates[value] ? t('quest.'+questStates[value]) : value;
}
const gateText=computed(()=>{
  const key=trial.value?.key;
  if (!key || !isQuest(key)) return gate.value.map(test=>test.op+' '+test.value).join(' · ');
  const exact=gate.value.find(test=>test.op==='==');
  if (exact) return t('walkIn.required',{state:displayStock(key,exact.value)});
  const excluded=gate.value.find(test=>test.op==='!=');
  return excluded ? t('walkIn.excluded',{state:displayStock(key,excluded.value)}) : '';
});
function nameOf(group: keyof ReviewLabels, key: string) {
  if (group==='counters' && isQuest(key)) return questName(key);
  return reviewName(props.draft.labels, group, key);
}
function stock(values: Record<string, number>, key: string) {
  return Object.hasOwn(values, key) ? displayStock(key,values[key]) : t('sandbox.unset');
}
const moments = computed(() => trial.value ? trialMoments(trial.value) : []);
const moment = computed(() => moments.value[index.value]);
const afterLine = computed(() => moments.value[index.value+1]);
const host=shallowRef<GameReport['host']>();
const hostLine=ref<number>();
watch([trial,index,editing,host,source,intent],()=>{ hostLine.value=undefined; },{flush:'sync'});
const hostNotes=computed(()=>{
  if (!hostLine.value || !host.value) return [];
  return Object.entries(host.value).flatMap(([engine,records])=>{
    const entries=records.filter(row=>row.line===hostLine.value)
      .map(row=>t('gameHost.'+row.kind,{n:row.count}));
    return entries.length ? [{engine,entries}] : [];
  });
});
const previousScene = computed(() => {
  const prev = trial.value?.visits[index.value - 1];
  return prev && trial.value?.package.lines[prev.at].scene;
});
const unchanged = computed(() => {
  const changed = new Set(moment.value?.changes.map(item => item.key));
  return Object.entries(moment.value?.counters ?? {}).filter(([key]) => !changed.has(key));
});

interface Revision {
  key: string; caption: string; before: string; after: string; at?: number; option?: number;
}
// 试演编辑只允许改写单句或选项名，编译器保证节点与选项顺序不变。
const changes = computed(() => {
  const rows: Revision[] = [];
  const current = trial.value?.package;
  if (current && source.value !== props.draft.source) {
    originalLines.value?.forEach((old, at) => {
      const now = current.lines[at];
      const loc = current.source_map.locations[at];
      const compare = (before: string, after: string, option?: number) => {
        if (before === after) return;
        const number = option === undefined ? loc.line : loc.choices?.[option] ?? loc.line;
        rows.push({ key: `${at}-${option}`, caption: `${old.scene} · ${old.speaker} · ${number}`, before, after, at, option });
      };
      compare(old.text, now.text);
      old.choices.forEach(({ label }, i) => compare(label, now.choices[i].label, i));
    });
  }
  if (intent.value !== props.draft.intent) {
    rows.push({ key: 'intent', caption: t('gameTrial.design'), before: props.draft.intent, after: intent.value });
  }
  return rows;
});

function restore({ at, option, before, after }: Revision) {
  if (at === undefined) {
    intent.value = before;
    return;
  }
  return editText(at, option, after, before);
}

function editText(at: number, option: number | undefined, original: string, text: string) {
  const edit = { at, original, text };
  return run(path.value, index.value, selected.value, option === undefined
    ? edit : { ...edit, option, routes: routes.value.map(trialPath) });
}

const picker=ref<HTMLInputElement>();
const resumed=ref(false);
const waiting = shallowRef<{trial:GameTrial;path:TrialPath;route:string}>();
const atSettlement = computed(() => trial.value && index.value===trial.value.visits.length &&
  ['end','played','event','blocked','missing'].includes(trial.value.status));
// 只到结算时对照，提前翻页不泄露尚未读到的变化。
const comparison = computed(() => {
  if (!atSettlement.value || !waiting.value || !trial.value) return;
  const before = waiting.value.trial;
  const step = before.visits.length;
  const {visits, package: {lines}, counters} = trial.value;
  if (!visits[step] || visits[step].at !== before.pending) return;
  return {
    step,
    before: step ? lines[visits[step-1].at].text : undefined,
    after: lines[visits[step].at].text,
    changes: counterChanges(before.counters,counters),
    actions: visits.slice(step).reduce((sum,visit) => sum + lines[visit.at].actions.length, 0),
  };
});
async function returnToWait() {
  const prior = waiting.value;
  if (prior && !busy.value && !editing.value && await run(prior.path, prior.trial.visits.length, prior.route)) {
    await focusStage();
  }
}
async function saveBookmark(kind:'mark'|'case'|'pair'='mark') {
  if (busy.value || editing.value || !trial.value) return;
  error.value='';
  busy.value=true;
  try {
    const manuscript=source.value;
    const prior=waiting.value;
    if (kind==='pair' && (!prior || !atSettlement.value)) return;
    const data=await createBookmark(manuscript,trial.value,path.value,index.value);
    const before=kind==='pair' && prior
      ? await createBookmark(manuscript,prior.trial,prior.path,prior.trial.visits.length) : undefined;
    if (controller.signal.aborted) return;
    const file=before ? bookmarkFile(before,manuscript,data) : bookmarkFile(data,kind==='case' ? manuscript : undefined);
    const suffix={mark:'.bookmark.json',case:'.trial.json',pair:'.pair.json'}[kind];
    downloadBlob(file,'SparkArc-'+data.checkpoint.slice(0,8)+suffix);
  } catch (reason) {
    error.value=reason instanceof Error && reason.message==='bookmark_size' ? 'trialMark.tooLarge' : 'trialMark.saveFailed';
  } finally {busy.value=false;}
}
function resumeBookmark(event:Event) {
  const input=event.target as HTMLInputElement;
  const file=input.files?.[0];
  input.value='';
  if (file && !editing.value) return run(file);
}

async function run(input: TrialPath|File, position=0, route = '', edit?: TrialEdit, target?: ReviewNote | ReplayPoint | ReaderFocus) {
  if (busy.value) return;
  busy.value = true;
  resumed.value=false;
  error.value = '';
  try {
    const request=input instanceof File ? await readBookmark(source.value,input) : {path:input};
    if (controller.signal.aborted) return;
    const bookmark='checkpoint' in request ? request : null;
    let next=request.path;
    const result = await playTrial(source.value, next, controller.signal, edit);
    if (bookmark) {
      if (!await matchesBookmark(result,bookmark)) throw new Error('bookmark_mismatch');
      position=bookmark.position;
    }
    if (controller.signal.aborted) return;
    if (target) {
      const at = result.visits[position]?.at;
      const line = position === result.visits.length ? 0 : result.package.source_map.locations[at]?.line;
      if (line !== target.line || ('scene' in target && result.package.lines[at]?.scene !== target.scene)
          || ('choices' in target && (result.visits[position]?.choices!==target.choices || result.visits[position]?.events!==target.events))) {
        error.value = 'scene' in target ? 'storyReview.mismatch' : 'gameExport.badReport';
        return;
      }
    }
    if (edit && 'option' in edit) {
      const positions = result.renamed;
      if (!result.edited_source || !positions || positions.length !== routes.value.length + 1) throw new Error('invalid_edit');
      const label = result.package.lines[edit.at].choices[edit.option].label;
      const replace = (choices: (string | number)[], indices: number[]) => {
        const updated = choices.slice();
        for (const i of indices) updated[i] = label;
        return updated;
      };
      next = { ...next, choices: replace(next.choices, positions[0]) };
      routes.value = routes.value.map((item, i) => ({
        ...item, choices: replace(item.choices, positions[i + 1]) as string[],
      }));
    }
    if (result.edited_source) {
      source.value = result.edited_source;
      const yarn=props.draft.yarn;
      if (yarn) {
        // 仅同步从 Yarn 推导的终句，手写验收预期仍由作者决定是否修改。
        const rows=source.value.split('\n');
        routes.value=routes.value.map((item,i)=>({...item,ending:rows[yarn.endings[i]-1].trim()}));
      }
    }
    originalLines.value ??= result.package.lines;
    if (bookmark || (pane.value==='read' && !result.visits.length)) pane.value='play';
    resumed.value=!!bookmark;
    waiting.value = undefined;
    trial.value = result;
    index.value = Math.min(position, result.visits.length);
    path.value = next;
    selected.value = route;
    dialogue.value = false;
    option.value = null;
    quantity.value = result.suggested_initial ?? '';
    if (target || bookmark || focused.value) {
      if (target && 'kind' in target && props.draft.review) {
        const match = props.draft.review.notes.findIndex(item => item.route === route && item.step === position);
        if (match >= 0) reviewIndex.value = match;
      }
      await focusStage();
    }
    return result;
  } catch (errorThrown) {
    if (!controller.signal.aborted) {
      if (input instanceof File) error.value=errorThrown instanceof Error && errorThrown.message==='bookmark_source'
        ? 'trialMark.wrongDraft' : 'trialMark.invalid';
      else error.value = !edit ? 'gameTrial.error' : 'option' in edit ? 'gameTrial.badOption' : 'gameTrial.badEdit';
    }
  } finally {
    busy.value = false;
  }
}

async function focusStage() {
  await nextTick();
  if (stage.value) {
    stage.value.scrollTop = 0;
    stage.value.focus({ preventScroll: true });
    // 窄屏是整个对话框滚动，直接定位到试演区会让吸顶栏遮住场景名。
    const dialog = stage.value.closest('dialog');
    if (dialog) dialog.scrollTop = 0;
  }
}

// 宿主记录只指向原稿。用当前试演的访问位置定位，不推测宿主当时选择的路线。
const stepsByLine = computed(() => {
  const steps = new Map<number, number[]>();
  const current = trial.value;
  current?.visits.forEach(({ at }, step) => {
    const row = current.package.source_map.locations[at]?.line;
    if (!row) return;
    if (!steps.has(row)) steps.set(row, []);
    steps.get(row)!.push(step);
  });
  return steps;
});

function selectVisit(event: Event, row: number) {
  const select = event.target as HTMLSelectElement;
  if (select.value) revisit(Number(select.value), row);
  select.value = '';
}

function revisit(step: number, row: number) {
  if (editing.value || busy.value || !stepsByLine.value.get(row)?.includes(step)) return;
  pane.value = 'play';
  seekVisit(step);
}

function seekVisit(at:number) {
  if (busy.value || editing.value || !trial.value || at<0 || at>trial.value.visits.length) return;
  index.value=at;
  void focusStage();
}

async function jump(note: ReviewNote | ReplayPoint | HostPoint | ReaderFocus) {
  const route = typeof note.route === 'number' ? routes.value[note.route] : routes.value.find(item => item.id === note.route);
  if (!route) return;
  const evidence=host.value;
  const result=await run(trialPath(route), note.step, route.id, undefined, note);
  if (result && evidence && host.value===evidence && 'kind' in note && 'choices' in note &&
      index.value===note.step && trial.value===result && !editing.value) hostLine.value=note.line;
  return result;
}

function start(route?: ReviewRoute) {
  const initial=trialPath(route);
  if (props.opening && !route) initial.initial={...props.opening.initial};
  return run(initial, 0, route?.id);
}

function choose(choice: number) {
  const here = visit.value;
  if (!here) return;
  const next=trialPrefix(path.value,here);
  next.choices.push(choice);
  return run(next,index.value+1);
}

async function signal() {
  if (trial.value?.status !== 'event' || busy.value) return;
  const before = {trial:trial.value, path:path.value, route:selected.value};
  const result = await run({ ...path.value, events: [...path.value.events, trial.value.key] }, index.value);
  // 只保留手动触发前的真实停留点。重新开局、改选和读档都会清除对照。
  if (result && result === trial.value && result.visits[before.trial.visits.length]?.at === before.trial.pending) {
    waiting.value = before;
  }
}

function supply() {
  if (gate.value.length && trial.value && typeof quantity.value === 'number') {
    const initial = { ...path.value.initial, [trial.value.key]: quantity.value };
    return run({ ...path.value, initial }, index.value);
  }
}

function revise() {
  if (line.value && visit.value) {
    const original = option.value === null ? line.value.text : line.value.choices[option.value].label;
    return editText(visit.value.at, option.value ?? undefined, original, replacement.value);
  }
}

function download() {
  downloadBlob(new Blob([source.value], { type: 'text/plain;charset=utf-8' }),
    props.draft.unit ? `unit-${props.draft.unit}.arc` : 'story.arc');
}
</script>

<style scoped>
.trial { display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr); line-height: 1.7; overflow-wrap: anywhere; }
.paper { position: relative; isolation: isolate; display: flex; flex-direction: column; justify-content: space-between; gap: 16px; min-height: 360px;
  background: radial-gradient(ellipse at 12% 0, var(--spark-revision-wash), transparent 64%),
    radial-gradient(ellipse at 93% 98%, var(--spark-revision-wash), transparent 55%);
  padding: clamp(16px, 2.2vw, 28px); border-inline-end: 1px solid var(--spark-revision-rule); }
.notes, .paper { max-height: 68dvh; overflow: auto; box-sizing: border-box; }
.notes { padding: 18px clamp(16px, 2vw, 28px); }
.top, nav, .foot, form { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
nav { width: 100%; }
.settled { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 18px; width: 100%; padding: 8px 12px;
  background: linear-gradient(105deg, var(--action-paper), transparent); border-inline-start: 2px solid var(--spark-revision-mark);
  font-variant-numeric: tabular-nums; }
.settled > small { width: 100%; color: var(--action-ink); }
.settled span { font-size: 16px; }
.settled span small { margin-inline-start: 4px; }
.gate small { display: block; }
.top strong { font-size: 20px; letter-spacing: .06em; }
.reading-actions {display:flex;gap:6px;flex-wrap:wrap;margin-inline-start:auto}
.reading-actions button {border-color:transparent;font-size:14px;padding:6px;min-height:38px}
.focused.trial {grid-template-columns:minmax(0,1fr)}
.focused .paper {min-height:min(65dvh,620px);border:none}
.focused .moment {width:min(100%,34em);align-self:center;box-sizing:border-box;gap:18px}
.focused .moment p {text-wrap:balance;font-size:inherit;letter-spacing:.035em;line-height:1.9}
.focused .option {grid-template-columns:minmax(0,1fr);font-size:max(17px,.85em)}
.focused .gate,.focused .moment > button {font-size:16px}
.focused .foot {margin-top:42px}
.focused nav button {background:color-mix(in srgb,var(--spark-revision-paper) 84%,transparent)}
.focused .paper:focus-visible {outline:1px dashed var(--spark-revision-mark);outline-offset:-4px}
.distance { position: absolute; z-index: -1; inset: auto 0 0; width: 100%; height:auto; min-height:min(38%,145px); pointer-events:none;
  color: var(--spark-revision-mark); mask-image: linear-gradient(transparent, #000a 26%, #000 54%, #0007 83%,transparent); }
.speaker { font-size: 16px; color: var(--spark-revision-mark); letter-spacing: .08em; }
.speaker::before { content: ''; display: inline-block; width: 22px; height: 4px; background: currentColor; margin: 0 9px 4px 0;
  clip-path: polygon(0 45%, 75% 0, 100% 50%, 30% 100%); }
.host-note { display:grid; gap:.25rem; padding:.65em .85em; border-inline-start:2px solid var(--spark-revision-rule); background:linear-gradient(105deg,var(--spark-revision-wash),transparent); font-size:.9rem; overflow-wrap:anywhere; }
.host-note summary { color:var(--spark-revision-mark); cursor:pointer; padding-block:.35rem; }
.host-note details :is(small,span) { display:block; line-height:1.75; }
.invitation, .moment { display: grid; gap: 14px; justify-items: start; min-width: 0; }
.invitation p, .moment p { font-size: clamp(19px, 2vw, 24px); line-height: 1.8; white-space: pre-wrap; margin: 0; }
.moment, .invitation { animation: page .26s ease-out; }
@keyframes page { from { opacity: .25; transform: translateY(4px); } }
@media (prefers-reduced-motion: reduce) { .moment, .invitation { animation: none; } }
button, textarea, input, select { border: 1px solid var(--spark-revision-rule); border-radius: var(--spark-radius-sm);
  color: inherit; font: inherit; padding: 7px 12px; background: transparent; }
button { display: inline-flex; align-items: center; gap: 6px; cursor: pointer; text-align: start; }
button:disabled { opacity: .48; cursor: default; }
button:enabled:hover, button[aria-pressed=true] { background: var(--spark-revision-wash); color: var(--action-ink); }
.primary { background: var(--action-paper); border-color: var(--action-edge); }
.choices { display: grid; width: 100%; gap: 4px; }
@media (min-width: 930px) {
  .choices:has(.option:nth-child(5)) { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px 16px; }
}
.option { display: grid; grid-template-columns: minmax(0, 1fr) 40px; border-bottom: 1px solid var(--spark-revision-rule); }
.option:has(button:only-child) {grid-template-columns:minmax(0,1fr)}
.option button { border: none; min-height: 40px; }
.option button:first-child { display: grid; grid-template-columns: 22px minmax(0, 1fr) 16px; }
.option button:last-child { color: var(--spark-revision-mark); }
.moment form, .moment label { width: 100%; min-width: 0; }
.choices span, .cue, nav span { color: var(--spark-revision-mark); font-size: 13px; }
.modes {display:flex;flex-wrap:wrap;gap:5px;margin-block-end:14px;border-bottom:1px solid var(--spark-revision-rule)}
.modes button {flex:1 0 auto;min-height:42px;justify-content:center;border:0;position:relative;padding:6px;
  color:var(--spark-text-muted);transition:color .18s}
.modes button[aria-pressed=true] {color:var(--spark-revision-mark);
  background:radial-gradient(ellipse at 50% 100%,var(--spark-revision-wash),transparent 75%)}
.modes button::after {content:'';position:absolute;bottom:-2px;left:12%;right:12%;height:4px;
  background:currentColor;clip-path:polygon(0 65%,23% 20%,68% 0,100% 47%,88% 62%,20% 100%);
  transform:scaleX(0);transition:transform .26s ease-out}
.modes button[aria-pressed=true]::after {transform:scaleX(1)}
.leaf {animation:page .2s ease-out}
.guide {font-size:15px;line-height:1.7;color:var(--spark-text-muted)}
@media (prefers-reduced-motion: reduce) {.leaf {animation:none}.modes button,.modes button::after {transition:none}}
.signal-review {width:100%;min-width:0;font-size:1rem;overflow-wrap:anywhere}
.signal-review summary {cursor:pointer;color:var(--action-ink);padding:6px 0}
.echoes {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,12em),1fr));gap:10px;margin:6px 0 10px}
.echoes button {display:grid;align-content:start;justify-items:start;gap:6px;min-width:0;text-align:start;padding:10px 12px;background:linear-gradient(120deg,var(--spark-revision-wash),transparent);border-inline-start:1px solid var(--spark-revision-rule)}
.echoes span {overflow-wrap:anywhere;white-space:pre-wrap;line-height:1.65;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.echoes small {display:flex;align-items:center;gap:5px;color:var(--action-ink)}
.signal-review>small {display:block;margin-block:6px}
.signal-delta {display:flex;gap:6px 12px;flex-wrap:wrap;justify-content:space-between;padding-block:5px;border-bottom:1px solid var(--spark-revision-rule)}
.event-pair {margin-top:10px;padding:10px 12px;overflow-wrap:anywhere;border-inline-start:2px solid var(--spark-revision-rule);background:linear-gradient(110deg,var(--spark-revision-wash),transparent)}
.bookmarks summary {color:var(--spark-revision-mark)}
.bookmarks summary svg {display:inline;vertical-align:-2px}
.bookmarks small {display:block;margin-block:6px}
.bookmarks .actions {display:flex;flex-wrap:wrap;gap:8px}
details { margin: 14px 0; border-block-start: 1px solid var(--spark-revision-rule); }
summary { padding-block: 9px; cursor: pointer; }
.revisions article { padding: 4px 0 12px; overflow-wrap: anywhere; }
.revisions article div { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
.revisions button { border: none; font-size: 14px; padding: 6px; flex-shrink: 0; color: var(--action-ink); }
.revisions del, .revisions ins { display: block; padding: 4px 10px; white-space: pre-wrap; }
.revisions del { opacity: .72; text-decoration-color: var(--spark-revision-mark); }
.revisions ins { text-decoration: none; border-inline-start: 2px solid var(--spark-revision-mark);
  background: linear-gradient(102deg, var(--spark-revision-wash), transparent); }
.routes { max-height: 23dvh; overflow: auto; }
.routes button { width: 100%; display: grid; gap: 1px; border: none; }
.routes small { overflow: hidden; white-space: nowrap; text-overflow: ellipsis; min-width: 0; }
small { font-size: 13px; opacity: .85; }
textarea, input { box-sizing: border-box; width: 100%; font-size: 16px; margin-block: 6px; }
textarea { resize: vertical; font: 13px/1.6 var(--spark-mono); }
@media (max-width: 740px) {
  .trial { grid-template-columns: minmax(0, 1fr); }
  .notes, .paper { max-height: none; overflow: visible; }
  .paper { min-height: 300px; }
}
</style>
