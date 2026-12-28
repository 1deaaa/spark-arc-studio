<template>
  <dialog ref="paper" :aria-label="t('sequenceChange.title')" @cancel.prevent="preview ? finishTrial() : emit('cancel')">
    <header>
      <GitBranch :size="19"/><strong>{{ t('sequenceChange.title') }}</strong>
      <button type="button" autofocus :aria-label="t('sequenceChange.cancel')" @click="emit('cancel')"><X :size="17"/></button>
    </header>
    <main v-if="preview && rehearsal?.compiled" class="rehearsal">
      <button type="button" ref="returnButton" @click="finishTrial">← {{ t('sequenceChange.title') }}</button>
      <div class="editions">
        <button v-for="side in sides" :key="side" v-show="preview[side]" :aria-pressed="edition===side"
          type="button" @click="edition=side">{{ t('sequenceChange.'+side) }}</button>
      </div>
      <GameTrialDesk :key="edition" :draft="{source:rehearsal.compiled.arc,intent:'',routes:rehearsal.compiled.routes}"
        :focus-route="preview[edition]" linked
        :opening="{initial:rehearsal.compiled.initial,quests:[...rehearsal.compiled.quests],titles:rehearsal.compiled.titles}"/>
    </main>
    <main v-show="!preview">
      <p>{{ plan.description }}</p>
      <label v-if="revision" class="text-option">
        <input type="checkbox" v-model="wordsOnly"/> {{ t('sequenceChange.textOnly') }}
        <small v-if="wordsOnly">{{ t('sequenceChange.kept') }}</small>
      </label>
      <details v-if="novel">
        <summary>{{ t('three.page') }}</summary>
        <p class="rewrite"><del>{{ novel.old }}</del><ins>{{ novel.now }}</ins></p>
      </details>
      <label v-if="relink!==undefined">{{ t('sequenceChange.relink') }}
        <select v-model="link">
          <option disabled :value="undefined">{{ t('sequence.join') }}</option>
          <option value="">{{ t('sequence.all') }}</option>
          <option v-for="branch in plan.acts[relink].idea.branches" :key="branch.label" :value="branch.label.trim()">{{ branch.label }}</option>
        </select>
      </label>
      <ol v-if="next.length">
        <li v-for="(act,i) in next" :key="i">{{ act.idea.scene }}<small v-if="act.after"> · {{ act.after }}</small></li>
      </ol>
      <p v-if="after?.error" role="alert">{{ t(after.error) }}</p>
      <p v-else-if="next.length<2">{{ t('sequence.second') }}</p>
      <template v-if="impact">
        <div class="wash">
          <svg viewBox="0 0 118 56" width="110" height="52" aria-hidden="true" fill="none" stroke="currentColor" stroke-linecap="round">
            <path fill="currentColor" fill-opacity=".11" stroke="none" d="M3 36Q11 13 24 21T52 11Q76 0 92 9T110 26L100 39Q96 52 76 48T37 46Q12 51 3 36"/>
            <path d="M9 35Q36 30 50 18T91 12M27 30Q45 26 54 36T87 43M50 18Q67 25 98 26" opacity=".7"/>
            <path d="M9 37Q36 31 50 19T88 11M41 29Q50 31 58 40" opacity=".42"/>
            <path fill="currentColor" fill-opacity=".38" d="M92 12Q99 2 109 6Q103 15 92 12ZM96 26Q101 20 110 26Q105 33 96 26ZM85 43Q91 38 101 46Q90 50 85 43Z"/>
            <path d="M93 7l-2-3m20 14h3M81 48l1 3"/>
          </svg>
          <b>{{ t('sequenceChange.tally',{a:impact.before,b:impact.after}) }}</b>
          <p v-if="impact.blocked.length">{{ t('sequenceChange.blocked',{n:impact.blocked.length,
            scene:impact.blocked[0].path.steps.at(-1)?.scene,gate:name(impact.blocked[0].path.gate!)}) }}</p>
          <p v-if="impact.losses.length">{{ t('sequenceChange.loss') }} · {{ impact.losses.join('、') }}</p>
          <p v-if="impact.locked.length">{{ t('sequenceChange.locked') }} · {{ impact.locked.join('、') }}</p>
          <p v-if="!after?.compiled?.deliverable">{{ t('sequence.noDelivery') }}</p>
          <p v-for="item in impact.opening" :key="item.key">{{ t('sequence.start') }} · {{ difference(item) }}</p>
          <small v-if="!impact.changes.length && !impact.added.length && !impact.removed.length">{{ t('sequenceChange.same') }}</small>
        </div>
        <details v-if="impact.removed.length">
          <summary>{{ t('sequenceChange.lost',{n:impact.removed.length}) }}</summary>
          <button v-for="item in impact.removed" :key="item.route.id" type="button" @click="tryRoute({old:item.route})">
            <Play :size="14"/>{{ label(item) }} · {{ t('sequenceChange.tryOld') }}
          </button>
        </details>
        <label v-if="impact.changes.length>4 && impact.changes.some(c=>c.game) && impact.changes.some(c=>!c.game)">
          <input type="checkbox" v-model="gameOnly"/> {{ t('sequenceChange.filter') }}
        </label>
        <details v-for="change in impact.changes" v-show="!gameOnly || change.game" :key="change.path.route.id">
          <summary>
            {{ label(change.path) }}
            <small>{{ change.path.gate ? t('sequence.stop')+' · '+name(change.path.gate)
              : change.prior.gate ? t('sequenceChange.unlocked') : t(change.game?'sequenceChange.game':'sequenceChange.words') }}</small>
          </summary>
          <button type="button" @click="tryRoute({old:change.prior.route,now:change.path.route})"><Play :size="14"/>{{ t('sequenceChange.try') }}</button>
          <article v-for="step in change.steps" :key="step.index">
            <b>{{ step.index+1 }}　{{ step.from===step.to ? step.to : [step.from||'—',step.to||'—'].join(' → ') }}</b>
            <p v-if="step.rule">{{ rules(step.oldRule) }} → {{ rules(step.newRule) }}</p>
            <p v-if="step.options">{{ step.oldOptions?.join(' / ') || '—' }} → {{ step.newOptions?.join(' / ') || '—' }}</p>
            <p v-for="item in step.stock" :key="item.key">{{ difference(item) }}</p>
            <template v-if="step.dialogue">
              <p v-for="line in step.lines" :key="line.index" class="rewrite">
                <del v-if="line.old">{{ line.old }}</del><ins v-if="line.now">{{ line.now }}</ins>
              </p>
            </template>
          </article>
        </details>
        <details v-if="impact.added.length">
          <summary>{{ t('sequenceChange.new',{n:impact.added.length}) }}</summary>
          <button v-for="item in impact.added" :key="item.route.id" type="button" @click="tryRoute({now:item.route})">
            <Play :size="14"/>{{ label(item) }} · {{ item.gate ? t('sequence.stop')+' · '+name(item.gate) : item.route.ending }} · {{ t('sequenceChange.try') }}
          </button>
        </details>
      </template>
    </main>
    <footer v-if="!preview">
      <button type="button" @click="emit('cancel')">{{ t('sequenceChange.cancel') }}</button>
      <button class="action" type="button" :disabled="!!after?.error || pending" @click="apply()"><Check :size="16"/>{{ t('sequenceChange.apply') }}</button>
    </footer>
  </dialog>
</template>
<script setup lang="ts">
import {computed,nextTick,onBeforeUnmount,onMounted,ref,shallowRef,watch} from 'vue';
import GameTrialDesk from './GameTrialDesk.vue';
import {Check,GitBranch,Play,X} from '@lucide/vue';
import {useI18n} from 'vue-i18n';
import {arrangeSequence,reviseSequenceText,sequenceImpact,type SequencePlan} from '@/services/sequenceImpact';
import type {SequenceAct} from '@/services/ideaSequence';
import type {ReviewRoute} from '@/services/gameTrial';
import {questName,questStates,type QuestStep} from '@/services/questRules';

const props=defineProps<{plan:SequencePlan;before:ReturnType<typeof arrangeSequence>}>();
const emit=defineEmits<{cancel:[];apply:[acts:SequenceAct[],stock:Map<string,number>]}>();
const {t}=useI18n();
const paper=ref<HTMLDialogElement>();
const link=ref<string>();
const wordsOnly=ref(false);
const revision=computed(()=>{
  const replacement=props.plan.replacement;
  if (replacement) return reviseSequenceText(replacement.original,props.plan.acts[replacement.index]);
});
const novel=computed(()=>{
  const replacement=props.plan.replacement;
  if (!replacement) return;
  const old=replacement.original.idea.novel,now=props.plan.acts[replacement.index].idea.novel;
  if (old!==now) return {old,now};
});
const relink=computed(()=>{
  const replacement=props.plan.replacement;
  if (!replacement?.original.after || wordsOnly.value) return;
  const candidate=props.plan.acts[replacement.index];
  if (!candidate.after && candidate.idea.fork) return replacement.index;
});
const pending=computed(()=>relink.value!==undefined && link.value===undefined);
const next=computed(()=>props.plan.acts.map((item,i)=>{
  if (wordsOnly.value && revision.value && i===props.plan.replacement?.index) return revision.value;
  return i===relink.value?{...item,after:link.value||null}:item;
}));
const after=computed(()=>pending.value?undefined:arrangeSequence(next.value,props.plan.stock));
const impact=computed(()=>props.before?.compiled && after.value?.compiled ? sequenceImpact(props.before,after.value) : null);
const gameOnly=ref(false);
watch(impact,()=>{gameOnly.value=false;});
const sides=['old','now'] as const;
type Edition=typeof sides[number];
type Preview=Partial<Record<Edition,ReviewRoute>>;
const preview=shallowRef<Preview>();
const edition=ref<Edition>('now');
const rehearsal=computed(()=>edition.value==='old' ? props.before : after.value);
const returnButton=ref<HTMLButtonElement>();
let trigger:HTMLElement|null=null;
async function tryRoute(routes:Preview) {
  trigger=document.activeElement instanceof HTMLElement ? document.activeElement : null;
  edition.value=routes.now?'now':'old';
  preview.value=routes;
  await nextTick();
  returnButton.value?.focus();
}
async function finishTrial() {
  preview.value=undefined;
  await nextTick();
  trigger?.focus();
}
function rules(rule?:{cost?:string;reward?:string;owned:boolean;event?:string;light:boolean;quest?:QuestStep}) {
  if (!rule) return '—';
  const q=rule.quest;
  return [rule.cost && t('consequence.cost')+' '+rule.cost+(rule.owned?' ('+t('sequenceChange.own')+')':''),
    rule.event && t('consequence.when',{event:rule.event}),rule.reward && t('consequence.reward')+' '+rule.reward,
    q && t('quest.'+q.step)+' '+q.name,q?.requires && t('quest.requires')+' '+q.requires,
    q?.excludes && t('quest.excludes')+' '+q.excludes,rule.light && t('consequence.light')].filter(Boolean).join(' · ') || '—';
}
function label(item:{route:ReviewRoute}) {return item.route.choices.join(' → ') || t('sequence.title');}
function name(key:string) {
  return after.value?.start?.quests.has(key)||props.before?.start?.quests.has(key) ? questName(key) : key;
}
function difference(item:{key:string;old?:number;now?:number}) {
  const show=(n:number|undefined,quest?:boolean)=>n===undefined?'—':quest?t('quest.'+questStates[n]):String(n);
  return name(item.key)+'　'+show(item.old,props.before?.start?.quests.has(item.key))+' → '+show(item.now,after.value?.start?.quests.has(item.key));
}
function apply() {
  if (!pending.value && !after.value?.error) emit('apply',next.value,props.plan.stock);
}
onMounted(()=>paper.value?.showModal());
onBeforeUnmount(()=>paper.value?.close());
</script>
<style scoped>
dialog {margin:auto;padding:0;width:min(610px,94vw);max-height:86dvh;border:1px solid var(--spark-revision-rule);border-radius:13px;
  color:var(--spark-revision-ink);background:var(--spark-revision-paper);overflow-wrap:anywhere;line-height:1.65;overscroll-behavior:contain}
dialog[open] {display:grid;grid-template-rows:auto minmax(0,1fr) auto}
dialog::backdrop {background:color-mix(in srgb,var(--spark-text) 29%,transparent)}
main {padding:0 clamp(14px,4vw,26px) 18px;overflow:auto}
.rehearsal {padding-inline:8px}
.editions {display:flex;justify-content:center;gap:12px}
.editions [aria-pressed=true] {background:var(--action-paper);border-color:var(--action-edge)}
header,footer,ol {display:flex;gap:8px;align-items:center;flex-wrap:wrap}
header,footer {padding:12px 18px;color:var(--spark-revision-mark)}
header button {margin-inline-start:auto}
header {border-bottom:1px solid var(--spark-revision-rule)}
footer {justify-content:flex-end;border-top:1px solid var(--spark-revision-rule)}
ol {list-style:none;margin:10px 0;padding:0;font-size:14px}
li+li::before {content:'→';margin-right:8px}
.wash svg {float:inline-end;color:var(--spark-revision-mark);width:clamp(54px,22%,110px);height:auto}
.wash {display:flow-root;padding:12px;border-inline-start:2px solid var(--spark-revision-mark);background:linear-gradient(116deg,var(--spark-revision-wash),transparent)}
button,select {cursor:pointer;color:var(--spark-revision-mark);font:inherit;padding:7px 10px;border-radius:7px;border:1px solid transparent;background:none;max-width:100%}
button {display:flex;align-items:center;gap:6px;text-align:start;white-space:normal}
select {display:block;border-color:var(--spark-revision-rule);background:var(--spark-revision-paper)}
button.action,button:enabled:hover {background:var(--action-paper);border-color:var(--action-edge);color:var(--action-ink)}
button:disabled {opacity:.45;cursor:default}
button svg {flex:none}
details {border-bottom:1px solid var(--spark-revision-rule);padding-block:10px}
summary {cursor:pointer;color:var(--spark-revision-mark)}
.text-option {display:block;cursor:pointer;padding:6px 0;color:var(--spark-revision-mark)}
.text-option small {display:block;padding-inline-start:20px}
input {accent-color:var(--spark-revision-mark)}
small {font-size:14px;color:var(--spark-text-muted)}
summary small {display:block;padding-inline-start:18px}
article {border-inline-start:1px solid var(--spark-revision-rule);padding-inline-start:12px;margin:10px}
p {margin:5px 0}
.rewrite {white-space:pre-wrap}
del,ins {display:block;text-decoration:none}
del {color:var(--spark-text-muted)}
del::before {content:'−　'}
ins::before {content:'+　';color:var(--spark-revision-mark)}
@media(prefers-reduced-motion:no-preference) {
  dialog[open] header strong,details[open] article {animation:unfold .22s ease-out}
  .wash svg {animation:sprout .55s ease-out}
  @keyframes sprout {from {opacity:0;transform:translateX(-5px) rotate(3deg)}}
  @keyframes unfold {from {opacity:0;transform:translateY(4px)}}
}
</style>
