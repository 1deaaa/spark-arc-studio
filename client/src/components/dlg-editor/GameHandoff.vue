<template>
  <section class="handoff">
    <strong>{{ t('gameExport.handoff') }}</strong>
    <label>{{ t('gameExport.intent') }}
      <textarea v-model="intent" :placeholder="t('gameExport.example')" rows="2" maxlength="2048" />
    </label>
    <label v-if="idea || novel" class="context">
      <input v-model="includeContext" type="checkbox" />{{ t('gameExport.include') }}
    </label>
    <small>{{ t(original?.retestOnly ? 'three.repeat' : 'gameExport.scopeFile') }}</small>
    <details v-if="routes?.length && !report" class="expectations" :open="previewOpen"
      @toggle="previewOpen=($event.currentTarget as HTMLDetailsElement).open">
      <summary>{{ t('gameExport.expected',{n:routes.length}) }}</summary>
      <template v-if="previewOpen">
      <small>{{ t('gameExport.previewHint') }}</small>
      <small v-if="hasEvents">{{ t('gameExport.eventBoundary') }}</small>
      <ol class="outcomes">
        <li v-for="row in outcomes" :key="row.index">
          <span>{{ row.index+1 }}</span>
          <div>
            <strong>{{ row.choice || t('gameExport.routeNumber',{n:row.index+1}) }}</strong>
            <div v-if="row.ending">{{ row.ending }}</div>
            <div v-if="row.stop">{{ describeStop(row) }}</div>
          </div>
        </li>
      </ol>
      <small v-if="routes.length>outcomes.length">{{ t('gameExport.notChecked',{n:routes.length-outcomes.length}) }}</small>
      <small>{{ t('gameExport.filesIncluded') }} · {{ Object.keys(attachments).join(' · ') }}</small>
      </template>
    </details>
    <div class="actions">
      <button type="button" :disabled="!arc || (!!decision && !intent.trim())" @click="deliver">
        <Send :size="16" aria-hidden="true" /> {{ t(retest ? 'three.send' : 'gameExport.sendFile') }}
      </button>
      <button type="button" :disabled="!arc || !routes?.length" @click="picker?.click()">
        <FileCheck2 :size="16" aria-hidden="true" /> {{ t(branches ? 'gameExport.reviewFile' : 'gameExport.openReport') }}
      </button>
      <input ref="picker" type="file" accept="application/json,.json" hidden @change="readReport" />
    </div>
    <BranchLetter v-if="compileCandidate && branches?.length && routes?.length && arc && !retest"
      :arc="arc" :branches="branches" :routes="routes" :intent="intent" @review="readLetter" />
    <div v-if="prepared" class="delivery">
      <small role="status">{{ t('gameExport.sentSteps') }}</small>
      <div class="actions">
        <button type="button" @click="copyDelivery"><Copy :size="15"/>
          {{ t(deliveryCopied?'components.mcpConnectCard.copied':'gameExport.delegate') }}
        </button>
        <select v-model="engine" :aria-label="t('gameExport.receiver')">
          <option value="">{{ t('gameExport.detect') }}</option>
          <option v-for="name in engines" :key="name">{{ name }}</option>
          <option>Unity + Godot</option>
        </select>
      </div>
      <details :open="deliveryExpanded" @toggle="deliveryExpanded=($event.target as HTMLDetailsElement).open">
        <summary>{{ t('handoffDesk.preview') }}</summary>
        <textarea readonly rows="6" :value="delivery" @focus="selectDelivery" :aria-label="t('gameExport.delegate')"/>
        <small v-if="deliveryManual">{{ t('handoffDesk.manual') }}</small>
      </details>
    </div>
    <small role="alert" v-if="prepared && unbased">{{ t('gameTrial.unbased') }}</small>
    <section v-if="branches && proposals.length" class="review">
      <article v-for="item in proposals" :key="item.index">
        <label class="context">
          <input v-model="selected" type="checkbox" :value="item.index" />
          <strong>{{ branches[item.index].label }}</strong>
        </label>
        <p>{{ item.reason }}</p>
        <label v-if="changesGameplay(branches[item.index],item.next)" class="context rules">
          <input type="checkbox" v-model="rules" :value="item.index" :disabled="!selected.includes(item.index)" />
          {{ t('proposalTrial.allow') }}
        </label>
        <div class="diff" v-for="row in differences(branches[item.index], item.next)" :key="row.key">
          <small>{{ t(row.key) }} <em v-if="!rules.includes(item.index) && row.rule">{{ t('proposalTrial.keep') }}</em></small>
          <del>{{ row.before || '—' }}</del>
          <ins>{{ row.after || '—' }}</ins>
        </div>
        <ProposalTiming v-if="selected.includes(item.index)" :branch="effective(item)" :draft="playable" :index="item.index"
          v-model="timings[timingKey(item.index)]" />
      </article>
      <small v-if="selected.length && !candidate" role="alert">{{ t(noChange?'proposalTrial.noChange':'gameExport.invalidSelection') }}</small>
      <template v-if="candidate && playable">
        <small>{{ t('proposalTrial.hint') }}</small>
        <slot name="trial" :branches="candidate" :draft="playable">
          <PlayOpening preview-only :key="playable.arc" :draft="playable" :branches="candidate" />
        </slot>
      </template>
      <button type="button" :disabled="!candidate" @click="adopt">{{ t('gameExport.adopt', { count: selected.length }) }}</button>
      <button type="button" @click="proposals = []">{{ t('gameExport.dismiss') }}</button>
    </section>
    <small v-if="retest && !report">{{ t('three.web') }}</small>
    <aside v-if="report || warning" role="status">
      <span v-if="warning">{{ t(warning) }}</span>
      <small v-if="warning && report">{{ t('gameHost.retained') }}</small>
      <template v-if="report && evidence">
        <strong>{{ t('gameExport.replayed', { count: report.routes }) }}</strong>
        <div v-if="reports.length===1 && report.engines.length===1" class="actions">
          <button type="button" @click="additional?.click()">
            <FileCheck2 :size="16" />{{ t('gameHost.add',{engine:report.engines[0]==='Unity'?'Godot':'Unity'}) }}
          </button>
          <input ref="additional" type="file" accept="application/json,.json" hidden @change="readReport($event,true)" />
        </div>
        <div class="verification">
          <div v-for="engine in reviewEngines" :key="engine">
            <b>{{ engine }}</b>
            <span>{{ t(evidence.engines.includes(engine) ? 'gameRecovery.'+(evidence.recovery?.[engine] ?? 'legacy') : 'three.pending') }}</span>
          </div>
          <details>
            <summary>{{ t('gameRecovery.title') }}</summary>
            <small>{{ t('gameRecovery.scope') }}</small>
          </details>
          <details v-if="missingChecks.length">
            <summary>{{ t('gameRecovery.delegate') }}</summary>
            <small>{{ t('gameRecovery.share') }}</small>
            <div class="targets">
              <label v-for="engine in engines" :key="engine">
                <input type="checkbox" v-model="targets" :value="engine"/>{{ engine }}
              </label>
            </div>
            <textarea v-if="brief" readonly :value="brief" rows="5" :aria-label="t('handoffDesk.preview')" @focus="selectText"/>
            <button type="button" :disabled="!brief" @click="copy">
              <Copy :size="15"/>{{ t(copied ? 'components.mcpConnectCard.copied':'handoffDesk.copy') }}
            </button>
            <small v-if="manual" role="alert">{{ t('handoffDesk.manual') }}</small>
          </details>
        </div>
        <HostReceipt v-if="arc" :report="evidence" v-slot="{ line }">
          <ReportLine :line="line" :lines="sourceLines"><slot name="locate" :line="line" /></ReportLine>
          <HostRoutes v-if="routes" :line="line" :host="evidence.host" :routes="routes"
            :can-jump="canJump" :labels="labels" @jump="emit('jump',$event)" />
        </HostReceipt>
        <div v-if="reports.length>1" class="sources">
          <small>{{ t('gameHost.independent') }}</small>
          <div class="actions">
            <button v-for="(entry,i) in reports" :key="entry.engines[0]" type="button"
              :aria-pressed="i===source" @click="source=i">{{ entry.engines[0] }}</button>
            <button type="button" @click="keepSelected">{{ t('gameHost.keep',{engine:report.engines[0]}) }}</button>
          </div>
        </div>
        <EventCoverage v-if="report.event_coverage && arc" :coverage="report.event_coverage"
          :lines="sourceLines" :baseline="report.baseline" v-slot="{ line }">
          <ReportLine :line="line" :lines="sourceLines"><slot name="locate" :line="line" /></ReportLine>
        </EventCoverage>
        <small v-if="report.changes" class="changes">
          <span v-if="report.changes.script">{{ t('gameExport.scriptChanged') }}</span>
          <span v-if="report.changes.intent">{{ t('gameExport.intentChanged') }}</span>
          <span v-if="report.changes.removed">{{ t('gameExport.removed', { count: report.changes.removed }) }}</span>
        </small>
        <p v-if="report.changes?.saves" class="save-review">
          {{ t('saveReview.' + report.changes.saves) }}
        </p>
        <ol class="outcomes" v-if="routes">
          <li v-for="item in displayed" :key="item.index">
            <Check :size="16" aria-hidden="true" />
            <div>
              <strong>{{ item.choice || t('gameExport.routeNumber', { n: item.index + 1 }) }}</strong>
              <small v-if="item.badge">{{ t(item.badge) }}</small>
              <div v-if="item.ending">{{ item.ending }}</div>
              <div v-if="item.stop">{{ describeStop(item) }}</div>
              <template v-if="item.point">
                <button v-if="canJump" type="button" @click="emit('jump', item.point)">
                  <Play :size="14" />{{ t('replayChange.jump', { kind: t('replayChange.' + item.point.kind) }) }}
                </button>
                <small v-else>{{ t('replayChange.' + item.point.kind) }}</small>
              </template>
            </div>
          </li>
        </ol>
        <button v-if="focusRows.length < outcomes.length" type="button" :aria-expanded="showAll" @click="showAll=!showAll">
          {{ showAll ? t('saveReview.focus') : t('saveReview.all', { n: outcomes.length }) }}
        </button>
        <p v-if="report.note">{{ report.note }}</p>
        <small>{{ t('gameExport.limit') }}</small>
      </template>
    </aside>
  </section>
</template>

<script setup lang="ts">
import { computed, defineAsyncComponent, onBeforeUnmount, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import {useBriefCopy} from '@/composables/useBriefCopy';
import ProposalTiming, {type TimingEdit} from './ProposalTiming.vue';
import BranchLetter from './BranchLetter.vue';
import ReportLine from './ReportLine.vue';
import HostRoutes from './HostRoutes.vue';
import HostReceipt from './HostReceipt.vue';
import EventCoverage from './EventCoverage.vue';
import { Check, Copy, FileCheck2, Play, Send } from '@lucide/vue';
import { downloadBlob } from '@/utils/downloadBlob';
import { gameBaseline, handoffOrigin, parseGameReport, replayOutcomes, type GameReport, type HostPoint, type ReplayPoint } from '@/services/gameReport';

import type { ReadingDecision } from '@/services/readingDecision';
import { questBlock } from '@/services/questRules';
import type { StageBranch } from '@/services/excerptScene';
import { trialPath, type ReviewRoute, type ReviewDraft, type ReviewLabels } from '@/services/gameTrial';
import { changesGameplay, dialogueOnly, parseProposals, proposedBranches, type BranchCompiler, type BranchProposal } from '@/services/gameProposal';

const PlayOpening = defineAsyncComponent(() => import('./PlayOpening.vue'));
const props = defineProps<{
  compileCandidate?:BranchCompiler;
  arc?: string; idea?: string; novel?: string; routes?: readonly unknown[]; branches?: StageBranch[];
  stopReasons?: string[]; labels?: ReviewLabels; canJump?: boolean; unit?: string; title?: string;
  original?: ReviewDraft; decision?:ReadingDecision;
}>();
const emit = defineEmits<{ 'update:branches': [StageBranch[]]; jump: [ReplayPoint | HostPoint]; host: [GameReport['host']] }>();
const { t } = useI18n();
const intent = defineModel<string>('intent', { default: '' });
const retest = computed(() => !!props.decision || !!props.original?.retestOnly);
const includeContext = ref(false);
const previewOpen=ref(false);
watch([()=>props.unit,()=>props.idea,()=>props.novel,()=>props.title],()=>{
  includeContext.value=false;
},{flush:'sync'});
const attachments=computed(()=>({
  'story.arc':props.arc,
  ...(props.routes?{'routes.json':props.routes}:{}),
  ...(includeContext.value && props.idea?{'idea.txt':props.idea}:{}),
  ...(includeContext.value && props.novel?{'novel.md':props.novel}:{}),
}));
const prepared = ref<{baseline?:string}>();
const unbased = ref(false);
const picker = ref<HTMLInputElement>();
const additional = ref<HTMLInputElement>();
const reports = ref<GameReport[]>([]);
const source = ref(0);
const report = computed(() => reports.value[source.value]);
// 仅并读引擎实测字段。变化、覆盖率和附言可能基于不同的上版，仍按来源切换。
const evidence = computed(() => {
  const [first, second] = reports.value;
  if (!second) return first;
  return {
    baseline: first.baseline,
    engines: [...first.engines, ...second.engines],
    lost_ack: [...(first.lost_ack ?? []), ...(second.lost_ack ?? [])],
    host: { ...first.host, ...second.host },
    recovery: { ...first.recovery, ...second.recovery },
  };
});
function replaceReports(entries:GameReport[]) {
  source.value=0;
  reports.value=entries;
}
function keepSelected() {
  serial++;
  warning.value='';
  replaceReports([report.value]);
}
const sourceLines = computed(() => props.arc?.split(/\r\n?|\n/) ?? []);
const showAll = ref(false);
const engines=['Unity','Godot'] as const;
const engine=ref('');
const hasEvents=computed(()=>props.routes?.some(route=>route && typeof route==='object' &&
  (('events' in route && Array.isArray(route.events) && route.events.length) || ('stop' in route && route.stop==='event'))));
const delivery=computed(()=>{
  if (!prepared.value) return '';
  const id=prepared.value.baseline;
  return [t('handoffDesk.localOnly'),
    t('gameExport.receiver')+' · '+(engine.value||t('gameExport.detect')),
    id?t('gameExport.checkId',{id}):'',
    t(!id?'gameExport.sourceOnly':retest.value?'gameExport.retestTask':'gameExport.firstTask'),
    id && hasEvents.value && !retest.value ? t('gameExport.eventTask') : '',
  ].filter(Boolean).join('\n\n');
});
const {copy:copyDelivery,copied:deliveryCopied,expanded:deliveryExpanded,selectText:selectDelivery,manual:deliveryManual}=useBriefCopy(delivery);
const targets=ref<GameReport['engines']>([]);
// 只记住本次交接的目标。回执里的实际引擎始终单独保留。
const requested=ref<{baseline:string; names:GameReport['engines']}>();
const reviewEngines=computed(()=>{
  const result=evidence.value;
  if (!result) return [];
  const scope=requested.value;
  if (!scope || scope.baseline!==result.baseline) return retest.value ? engines : result.engines;
  return engines.filter(name=>scope.names.includes(name)||result.engines.includes(name));
});
const missingChecks=computed(()=>reviewEngines.value
  .filter(engine=>evidence.value?.recovery?.[engine]!=='restart'));
watch(report, () => { showAll.value=false; });
watch(evidence, result => {
  emit('host', result?.host);
  targets.value=result ? [...missingChecks.value] : [];
});
const brief=computed(()=>{
  if (!report.value || !targets.value.length) return '';
  return [t('handoffDesk.localOnly'),t('handoffDesk.gameTask'),t('gameRecovery.task',{
    engines:targets.value.join(' / '),baseline:report.value.baseline,
  })].join('\n\n');
});
const {copy,manual,copied,selectText}=useBriefCopy(brief);
const outcomes = computed(() => replayOutcomes(props.routes ?? [], report.value?.changes));
const focusRows = computed(() => {
  if (outcomes.value.length <= 4) return outcomes.value;
  const changed = outcomes.value.filter(row => row.badge || row.point);
  return changed.length ? changed : outcomes.value.slice(0, 4);
});
const displayed = computed(() => showAll.value ? outcomes.value : focusRows.value);
const warning = ref('');
const proposals = ref<BranchProposal[]>([]);
const selected = ref<number[]>([]);
const rules=ref<number[]>([]);
watch(selected, ids=>{rules.value=rules.value.filter(i=>ids.includes(i));},{flush:'sync'});
const timings=ref<Record<string,TimingEdit|undefined>>({});
watch(proposals,()=>{timings.value={};},{flush:'sync'});
// 两种试走可能有不同的后续结构，各自保留作者手调的文案。
function timingKey(index:number) {
  return index + (rules.value.includes(index)?'-rules':'-text');
}
function effective(item:BranchProposal) {
  return rules.value.includes(item.index) ? item.next : dialogueOnly(props.branches![item.index],item.next);
}
const edits=computed(()=>proposals.value.filter(item=>selected.value.includes(item.index)).map(item=>{
  const base=effective(item);
  const timing=timings.value[timingKey(item.index)];
  if (!timing || !base.consequence) return {...item,next:base};
  const next={...base,outcome:timing.outcome,consequence:{...base.consequence,text:timing.text}};
  return {...item,next};
}));
const noChange=computed(()=>edits.value.some(item=>!differences(props.branches![item.index],item.next).length));
const trialBranches=computed(()=>props.branches && edits.value.length && !noChange.value
  ? proposedBranches(props.branches,edits.value,selected.value) : null);
const playable=computed(()=>trialBranches.value && props.compileCandidate?.(trialBranches.value));
const candidate=computed(()=>props.compileCandidate && !playable.value ? null : trialBranches.value);

function describeStop(item: ReturnType<typeof replayOutcomes>[number]) {
  const reason = props.stopReasons?.[item.index];
  if (reason) return reason;
  const consequence = props.branches?.find(b => b.label.trim() === item.choice)?.consequence;
  if (item.stop === 'blocked' && consequence?.quest) {
    const inputs = trialPath(props.routes?.[item.index] as ReviewRoute).initial;
    const block = questBlock(consequence.quest,inputs);
    if (block) return t('quest.blocked',{name:block.name,state:t('quest.'+block.state)});
  }
  if (item.stop === 'blocked' && consequence?.cost) return t('inventoryTrial.before',{ item:consequence.cost });
  if (item.stop === 'event' && consequence?.event) return t('quest.waiting',{ event:consequence.event });
  return [item.scene,t('gameTrial.' + item.stop)].join(' ');
}

function differences(a: StageBranch, b: StageBranch) {
  return [
    { key: 'excerpt.choice', before: a.label, after: b.label },
    { key: 'excerpt.outcome', before: a.outcome, after: b.outcome },
    { key: 'inventoryTrial.source', before: a.consequence?.owned ? t('inventoryTrial.host') : '',
      after: b.consequence?.owned ? t('inventoryTrial.host') : '' },
    { key:'quest.step', before:a.consequence?.quest && t('quest.'+a.consequence.quest.step),
      after:b.consequence?.quest && t('quest.'+b.consequence.quest.step) },
    ...(['name','requires','excludes'] as const).map(key=>({
      key:'quest.'+key,before:a.consequence?.quest?.[key],after:b.consequence?.quest?.[key],
    })),
    ...(['event', 'text', 'cost', 'reward'] as const).map((name, i) => ({
      key: 'consequence.' + ['wait', 'after', 'cost', 'reward'][i],
      before: a.consequence?.[name], after: b.consequence?.[name],
    })),
  ].filter(row => (row.before || '') !== (row.after || '')).map(row=>({
    ...row, rule:row.key!=='excerpt.choice' && row.key!=='excerpt.outcome' &&
      (row.key!=='consequence.after' || !a.consequence || !b.consequence),
  }));
}

function adopt() {
  if (!candidate.value) return;
  const next = candidate.value;
  proposals.value = [];
  emit('update:branches', next);
  warning.value = 'gameExport.applied';
}

let serial = 0;
onBeforeUnmount(()=>{serial++;});
watch([intent, () => props.arc, () => props.routes, () => props.branches], () => {
  serial++;
  requested.value=undefined;
  previewOpen.value=false;
  if (report.value || proposals.value.length) warning.value = 'gameExport.outdated';
  proposals.value = [];
  replaceReports([]);
}, { flush: 'sync', deep: true });

async function readReport(event:Event,append=false) {
  const input=event.currentTarget as HTMLInputElement;
  const file = input.files?.[0];
  if (!file || !props.arc || !props.routes) return;
  input.value = '';
  await readDocument(file,append);
}

function readLetter(raw:string,index:number){
  const size=new TextEncoder().encode(raw).length;
  return readDocument({size,text:async()=>raw},false,index);
}

async function readDocument(file:Pick<File,'size'|'text'>,append:boolean,textOnlyIndex?:number){
  if(!props.arc || !props.routes) return;
  const token = ++serial;
  if (!append) {
    proposals.value=[];
    selected.value=[];
  }
  previewOpen.value=false;
  warning.value = '';
  if (!append && prepared.value) {
    const {baseline}=prepared.value;
    requested.value=baseline && engine.value
      ? {baseline,names:engines.filter(name=>engine.value.includes(name))}
      : undefined;
  }
  if (!append) prepared.value = undefined;
  if (!globalThis.crypto?.subtle) {
    warning.value = 'gameExport.secure';
    return;
  }
  try {
    // 双端宿主各至多 32 条，每条可附三个交接单路线位置。
    if (file.size > 131072) throw new Error('size');
    const [raw, digest] = await Promise.all([file.text(), gameBaseline(props.arc, props.routes, intent.value)]);
    if (serial !== token) return;
    const data = JSON.parse(raw);
    if (!append && data?.format === 'sparkarc.proposal.v1' && props.branches) {
      if (file.size > 32768) throw new Error('size');
      if (digest !== data.baseline) warning.value = 'gameExport.staleProposal';
      else {
        const changes = parseProposals(data, props.branches, textOnlyIndex);
        if (retest.value && changes.some(change=>!props.routes?.some(route=>
          (route as ReviewRoute)?.choices?.[0]===props.branches?.[change.index].label.trim()))) throw new Error('outside_route');
        if (changes.some(item => !differences(props.branches![item.index], item.next).length)) throw new Error('empty');
        replaceReports([]);
        selected.value = [];
        proposals.value = changes;
      }
      return;
    }
    if(textOnlyIndex!==undefined) throw new Error('not_proposal');
    const result = parseGameReport(raw, props.arc, props.routes);
    if (digest !== result.baseline || result.routes !== props.routes.length) warning.value = 'gameExport.outdated';
    else if (append) {
      const first = reports.value[0];
      if (reports.value.length !== 1 || first.engines.length !== 1 || result.engines.length !== 1 ||
          first.engines[0] === result.engines[0] || first.baseline !== result.baseline) {
        warning.value = 'gameHost.needOther';
        return;
      }
      replaceReports([first,result]);
    } else {
      proposals.value = [];
      selected.value = [];
      replaceReports([result]);
    }
  } catch {
    if (serial === token) warning.value = textOnlyIndex!==undefined ? 'proposalTrial.invalid'
      : props.branches ? 'gameExport.invalidFile' : 'gameExport.badReport';
  }
}
let deliveryId=0;
watch([intent, includeContext, () => props.arc, () => props.idea, () => props.novel, () => props.decision,
  ()=>props.routes,()=>props.labels,()=>props.original,()=>props.unit,()=>props.title], () => {
  deliveryId++;
  prepared.value=undefined;
},{deep:true,flush:'sync'});
async function deliver() {
  if (!props.arc || (props.decision && !intent.value.trim())) return;
  const attempt=++deliveryId;
  const token = serial;
  const decision=props.decision;
  let baseline: string | undefined;
  let origin: Awaited<ReturnType<typeof handoffOrigin>> | undefined;
  if (props.routes && globalThis.crypto?.subtle) {
    try {
      [baseline, origin] = await Promise.all([
        gameBaseline(props.arc, props.routes, intent.value),
        props.original && handoffOrigin(props.original),
      ]);
    } catch {
      // 仍允许带走稿件，旧版交接单在同步时须由作者确认取舍。
    }
  }
  if (token !== serial || attempt!==deliveryId || decision!==props.decision) return;
  unbased.value = !!props.original && !origin;
  const brief = {
    format: 'sparkarc.handoff.v1',
    unit: props.unit,
    title: props.title,
    baseline,
    origin,
    review_labels: props.labels,
    task: t(retest.value ? 'three.assignment' : 'gameExport.agentTask'),
    reader_review: props.decision ?? (props.original?.retestOnly ?
      { routes:props.original.routes.map(route => route.id), evidence:[] } : undefined),
    intent: intent.value.trim(),
    files:attachments.value,
  };
  downloadBlob(new Blob([JSON.stringify(brief, null, 2)], { type: 'application/json' }),
    retest.value ? 'SparkArc.trial.handoff.json' : props.unit ? `unit-${props.unit}.handoff.json` : 'SparkArc.handoff.json');
  prepared.value = {baseline:props.routes?.length?baseline:undefined};
}
</script>

<style scoped>
.handoff { display: grid; gap: 10px; padding-block: 14px; text-align: start; line-height: 1.55; }
.actions { display: flex; gap: 8px; flex-wrap: wrap; }
.delivery {display:grid;gap:9px;padding:12px;background:linear-gradient(115deg,var(--spark-revision-wash),transparent);border-radius:10px 3px}
.delivery select {max-width:100%;min-width:0;font:inherit;color:inherit;background:var(--spark-revision-paper);border:1px solid var(--action-edge);border-radius:7px;padding:5px}
.delivery summary,.expectations summary {cursor:pointer;color:var(--action-ink)}
.expectations {padding:8px 0;border-block:1px dashed var(--spark-revision-rule)}
.review { overflow-wrap: anywhere; min-width: 0; }
.review article { border-inline-start: 2px solid var(--action-edge, currentColor); padding: 8px 14px; margin-block: 10px; }
.review p { margin: 4px 0 10px; }
.diff { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 170px), 1fr)); gap: 5px 14px; margin-block: 6px; white-space: pre-wrap; }
.rules { color:var(--spark-revision-mark); }
.diff em { font-style:normal; margin-inline-start:6px; color:var(--spark-revision-mark); }
.diff small { grid-column: 1 / -1; }
.diff del { opacity: .72; }
.diff ins { text-decoration: none; background: linear-gradient(100deg, color-mix(in srgb, currentColor 10%, transparent), transparent); }
aside { padding: 12px 15px; border-inline-start: 2px solid currentColor;
  background: linear-gradient(96deg, color-mix(in srgb, currentColor 7%, transparent), transparent); }
aside p { margin: 6px 0; white-space: pre-wrap; overflow-wrap: anywhere; }
.verification { margin-block: 8px; font-size: .94em; }
.verification > div { display:grid;grid-template-columns:4em minmax(0,1fr);gap:8px;align-items:baseline;
  padding-block:5px;border-bottom:1px dashed var(--spark-revision-rule);overflow-wrap:anywhere; }
.sources {border-block-start:1px solid var(--spark-revision-rule);margin-block:1em;padding-top:.7em}
.sources [aria-pressed=true] {background:var(--spark-revision-wash);box-shadow:inset 0 -2px var(--spark-revision-mark)}
.targets,.targets label {display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.targets {gap:18px;padding-block:8px}
.targets input {accent-color:var(--spark-revision-mark)}
.verification b { font-weight:500;color:var(--spark-revision-mark); }
.verification summary { cursor:pointer;padding-block:6px;color:var(--spark-text-muted); }
.verification small { display:block;line-height:1.75; }
.changes { display: flex; flex-wrap: wrap; gap: 0 1em; }
.outcomes { margin: 8px 0; padding: 0; list-style: none; max-height: 16rem; overflow: auto; }
.outcomes li { display: grid; grid-template-columns: 18px minmax(0, 1fr); align-items: baseline; gap: 6px;
  border-top: 1px solid color-mix(in srgb, currentColor 14%, transparent); padding-block: 7px; overflow-wrap: anywhere; }
.outcomes svg { align-self: start; margin-top: .25em; color: var(--action-ink, inherit); }
.outcomes small { margin-inline-start: .7em; color: var(--action-ink, inherit);
  background: linear-gradient(transparent 64%, color-mix(in srgb, currentColor 15%, transparent) 64%); }
label { display: grid; gap: 6px; font-size: 14px; }
textarea { width: 100%; box-sizing: border-box; resize: vertical; padding: 10px 12px; font: inherit;
  color: inherit; background: transparent; border: 1px solid currentColor;
  border-color: color-mix(in srgb, currentColor 24%, transparent); border-radius: 8px; }
textarea::placeholder { color: inherit; opacity: .65; }
.context, button { display: inline-flex; align-items: center; gap: 8px; cursor: pointer; }
small { opacity: .82; }
button { justify-self: start; font: inherit; border-radius: 8px; padding: 8px 15px;
  border: 1px solid var(--action-edge, currentColor); color: var(--action-ink, inherit);
  background: var(--action-paper, transparent); }
button:disabled { cursor: default; opacity: .5; }
button:enabled:hover { background: color-mix(in srgb, currentColor 9%, transparent); }
.save-review { padding:8px 12px; line-height:1.65; border-inline-start:2px solid var(--spark-revision-mark); background:linear-gradient(105deg,var(--spark-revision-wash),transparent); }
</style>
