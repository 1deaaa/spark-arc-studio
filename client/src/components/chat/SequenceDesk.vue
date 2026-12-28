<template>
  <section ref="panel" class="sequence">
    <SequenceImpact v-if="proposal" :plan="proposal" :before="arranged" @cancel="proposal=undefined" @apply="applyPlan"/>
    <nav>
      <button v-if="undo && !playing" type="button" @click="restore"><Undo2 :size="15"/>{{ t('sequenceChange.undo') }}</button>
      <button type="button" @click="back">
        <ArrowLeft :size="16"/>{{ t(playing ? 'walkIn.back' : 'sequence.single') }}
      </button>
      <button class="action" v-if="compiled && !playing" type="button" @click="play()">
        <Play :size="16"/>{{ t('sequence.play') }}
      </button>
    </nav>
    <GameTrialDesk :project="project" v-if="playing && compiled" :focus-route="focusRoute" :focus-visit="focusVisit" :draft="{source:compiled.arc,intent,routes:compiled.routes}"
      :opening="{initial:compiled.initial,quests:[...compiled.quests],titles:compiled.titles}" linked />
    <div v-show="!playing" class="binding">
      <section class="pages">
        <p>{{ t('sequence.intro') }}</p>
        <div class="tools">
          <button v-if="origin>=0" type="button" class="action" :disabled="!copy" @click="replace(origin)">
            <Feather :size="15"/>{{ t('sequenceChange.returnTo',{n:origin+1,name:acts[origin].idea.scene}) }}
          </button>
          <button v-if="origin<0 || arranging" type="button" :disabled="!copy || acts.length>=maxActs" @click="add">
            <Plus :size="15"/>{{ t('sequence.add') }} · {{ current.scene }}
          </button>
          <button type="button" v-if="acts.length && acts.length<maxActs" @click="emit('edit',null,acts.length+1)">
            <Feather :size="15"/>{{ t('sequence.write') }}
          </button>
          <button v-if="acts.length" type="button" :aria-pressed="arranging" @click="arranging=!arranging">
            <GitBranch :size="15"/>{{ t(arranging?'sequenceChange.fold':'sequenceChange.arrange') }}
          </button>
        </div>
        <small v-if="!copy">{{ t('sequence.invalid') }}</small>
        <small v-if="acts.length">{{ t('sequence.scope') }}</small>
        <ol>
          <li v-for="(act,i) in acts" :key="i" :class="{source:i===origin}">
            <span class="number">{{ String(i+1).padStart(2,'0') }}</span>
            <div class="tools">
              <strong>{{ act.idea.scene }}</strong>
              <button type="button" @click="emit('edit',act.idea,i+1)">{{ t('sequence.edit') }}</button>
            </div>
            <p class="line">{{ act.idea.dialogue ?? act.idea.novel }}</p>
            <div v-if="arranging" class="tools">
              <button v-if="i!==origin" type="button" :disabled="!copy" @click="replace(i)">{{ t('sequence.update') }}</button>
              <button type="button" v-if="i" :aria-label="t('sequence.before')" @click="move(i,-1)"><ChevronUp :size="16"/></button>
              <button type="button" v-if="i+1<acts.length" :aria-label="t('sequence.later')" @click="move(i,1)"><ChevronDown :size="16"/></button>
              <button type="button" :aria-label="t('sequence.remove',{n:i+1})" @click="remove(i)"><X :size="15"/></button>
            </div>
            <small v-if="act.after && !arranging">{{ t('sequence.join') }} · {{ act.after }}</small>
            <label v-if="arranging && i+1<acts.length && act.idea.fork">
              {{ t('sequence.join') }}
              <select :value="act.after ?? ''" @change="join(i,$event)">
                <option value="">{{ t('sequence.all') }}</option>
                <option v-for="branch in act.idea.branches" :key="branch.label" :value="branch.label.trim()">{{ branch.label }}</option>
              </select>
              <small v-if="act.after">{{ t('sequence.other') }}</small>
            </label>
            <small class="warn" v-if="compiled && !compiled.reached.has(i)">{{ t('sequence.locked',{n:i+1}) }}</small>
          </li>
        </ol>
      </section>
      <aside v-if="!acts.length" class="demo">
        <svg viewBox="0 0 280 146" fill="none" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path fill="var(--spark-primary)" opacity=".12" d="M25 88Q4 55 48 46Q49 14 103 32T173 25Q224 5 229 51Q280 70 234 97L258 118L83 123L11 111Z"/>
          <path stroke="currentColor" opacity=".48" d="M12 110H85M68 116L177 115M149 109H264M43 107L88 105M95 119L143 121M185 113H234"/>
          <g stroke="currentColor" stroke-width="1.8" transform="rotate(-13 88 72)">
            <path fill="var(--spark-revision-paper)" d="M37 73Q43 28 88 28Q133 28 141 73Q129 63 117 73Q88 60 62 73Q49 62 37 73Z"/>
            <path fill="var(--spark-primary)" opacity=".46" d="M62 73Q64 34 88 28Q111 34 117 73Q88 60 62 73Z"/>
            <path d="M88 22V100Q88 114 76 108Q72 106 73 101M62 73Q64 34 88 28Q111 34 117 73"/>
          </g>
          <g stroke="currentColor" stroke-width="1.8">
            <path fill="var(--spark-revision-paper)" d="M178 108V36Q204 22 229 37V108M183 108V41Q204 29 224 41V108"/>
            <path fill="var(--spark-primary)" fill-opacity=".28" d="M184 108V41L214 31V114Z"/>
            <path d="M207 72L204 73M192 54L205 51M235 65V78H241V65Z"/>
          </g>
          <path class="rain" stroke="var(--spark-primary)" stroke-dasharray="4 12 8 9" opacity=".75" d="M30 17L6 96M57 7L48 35M115 5L107 30M156 23L129 98M168 27L145 101M251 19L226 99M268 25L245 99"/>
          <path class="trail" stroke="currentColor" stroke-dasharray="2 5" d="M89 95Q118 84 145 97T194 92"/>
        </svg>
        <button type="button" class="action" @click="demo"><BookOpen :size="16"/>{{ t('sequence.demo') }}</button>
      </aside>
      <aside v-else>
        <p v-if="failure" class="warn" role="alert">{{ t(failure) }}</p>
        <button v-if="!compiled && overrides.size" type="button" @click="overrides=new Map()">{{ t('sequence.reset') }}</button>
        <template v-if="compiled && start">
          <details v-if="start.initial.size">
            <summary>{{ t('sequence.start') }} · {{ start.initial.size }}</summary>
            <label class="count" v-for="[key] of start.initial" :key="key">
              <span>{{ display(key) }}<small v-if="start.carried.has(key)">{{ t('sequence.carry') }}</small></span>
              <select v-if="start.quests.has(key)" :value="compiled.initial[key]" @change="setCount(key,$event)">
                <option v-for="(state,i) in questStates" :value="i" :key="state">{{ t('quest.'+state) }}</option>
              </select>
              <input v-else type="number" :value="compiled.initial[key]" min="0" max="2147483647" step="1" @change="setCount(key,$event)"/>
            </label>
          </details>
          <details class="paths">
            <summary>{{ t('sequence.routes',{n:compiled.routes.length,ends:ends}) }}</summary>
            <div v-for="{route,alternate,reason} in paths" :key="route.id">
              <button type="button" class="route" @click="play(route)" :title="t('sequence.inspect')" :data-stop="route.stop">
                <Play :size="14" aria-hidden="true" />
                <strong>{{ route.choices.join(' → ') || t('sequence.title') }}</strong>
                <span>{{ reason || route.ending }}</span>
                <small>{{ t('sequence.inspect') }}</small>
              </button>
              <button v-if="alternate" class="alternate" @click="play(alternate.route)" type="button">
                <GitBranch :size="15" aria-hidden="true" />
                {{ t('sequence.alternate',{scene:alternate.scene,label:alternate.label}) }}
              </button>
            </div>
          </details>
          <SequenceMail :sequence="compiled" :active="active && !playing" :project="project" @seek="play"/>
          <small>{{ t('sequence.private') }}</small>
          <button type="button" @click="save"><Download :size="15"/>{{ t('sequence.save') }}</button>
          <details v-if="compiled.deliverable">
            <summary>{{ t('gameExport.handoff') }}</summary>
            <GameHandoff :stop-reasons="stopReasons" :arc="compiled.arc" :routes="compiled.routes" v-model:intent="intent"/>
          </details>
          <p v-else class="warn">{{ t('sequence.noDelivery') }}</p>
        </template>
        <p v-else-if="acts.length===1">{{ t('sequence.second') }}</p>
      </aside>
    </div>
  </section>
</template>

<script setup lang="ts">
import {computed,nextTick,ref,shallowRef,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {ArrowLeft,BookOpen,ChevronDown,ChevronUp,Download,Feather,GitBranch,Play,Plus,Undo2,X} from '@lucide/vue';
import {ideaFormat,ideaMaxBytes} from '@/services/ideaFile';
import type {ReviewRoute} from '@/services/gameTrial';
import type {IdeaContent} from '@/services/ideaDrafts';
import SequenceImpact from './SequenceImpact.vue';
import {arrangeSequence,type SequencePlan} from '@/services/sequenceImpact';
import {compileSequence,maxActs,parseSequence,snapshot,
  type ActIdea,type SequenceAct} from '@/services/ideaSequence';
import {questName,questStates} from '@/services/questRules';
import {downloadBlob} from '@/utils/downloadBlob';
import GameHandoff from '../dlg-editor/GameHandoff.vue';
import SequenceMail from './SequenceMail.vue';
import GameTrialDesk from './GameTrialDesk.vue';

const props=defineProps<{project?:string;current:IdeaContent;active:boolean;editing?:ActIdea}>();
const emit=defineEmits<{back:[];edit:[source:ActIdea|null,n:number]}>();
const {t,locale}=useI18n();
const acts=shallowRef<SequenceAct[]>([]);
const arranging=ref(false);
// 不按标题或原位置猜测。作者移动同名幕时跟随原副本，删除或换稿后解除关联。
const origin=computed(()=>acts.value.findIndex(act=>act.idea===props.editing));
const overrides=shallowRef(new Map<string,number>());
const intent=ref('');
const playing=ref(false);
const panel=ref<HTMLElement>();
const focusVisit=ref<number>();
const focusRoute=shallowRef<ReviewRoute>();
let readingPosition=0;
let trigger:HTMLButtonElement|null=null;
const notice=ref('');
const samples=import.meta.glob('../../examples/linked-scenes/*.sequence.json',{eager:true,import:'default'});
const copy=computed(()=>{
  if (!props.active) return null;
  try {return snapshot({format:ideaFormat,...props.current});}
  catch {return null;}
});

const arranged=computed(()=>arrangeSequence(acts.value,overrides.value));
const proposal=shallowRef<SequencePlan>();
const undo=shallowRef<{acts:SequenceAct[];overrides:Map<string,number>;intent:string}>();
watch([()=>props.active,()=>props.project],()=>{proposal.value=undefined;});
function restore() {
  if (!undo.value) return;
  acts.value=undo.value.acts;
  overrides.value=undo.value.overrides;
  if (!intent.value) intent.value=undo.value.intent;
  notice.value='';
  undo.value=undefined;
}
const start=computed(()=>arranged.value?.start);
const compiled=computed(()=>arranged.value?.compiled);
const failure=computed(()=>arranged.value?.error || notice.value);
const ends=computed(()=>compiled.value?.routes.filter(route=>route.ending).length ?? 0);
function display(key:string) { return start.value?.quests.has(key) ? questName(key) : key; }

const paths=computed(()=>{
  const run=compiled.value;
  if (!run) return [];
  return run.routes.map(route=>{
    const key=run.stops.get(route.id);
    const reason=key && route.stop_scene
      ? [run.titles[route.stop_scene],route.stop==='event' ? t('quest.waiting',{event:key}) : t('sequence.stop')+' · '+display(key)].join(' · ')
      : '';
    return {route,reason,alternate:run.alternatives.get(route.id)};
  });
});
const stopReasons=computed(()=>paths.value.map(item=>item.reason));

function applyPlan(next:SequenceAct[],stock:Map<string,number>) {
  undo.value={acts:acts.value,overrides:overrides.value,intent:intent.value};
  proposal.value=undefined;
  if (!next.length) intent.value='';
  if (!next.length) arranging.value=false;
  acts.value=next;
  overrides.value=stock;
  notice.value='';
  if (next.length<2) overrides.value=new Map();
  else if (start.value) overrides.value=new Map([...stock].filter(([key])=>start.value!.initial.has(key)));
}
function propose(next:SequenceAct[],description:string,stock=overrides.value,replacement?:SequencePlan['replacement']) {
  if (next.length) next[next.length-1]={...next[next.length-1],after:null};
  if (!acts.value.length || next.length>acts.value.length && acts.value.length<2) return applyPlan(next,stock);
  proposal.value={acts:next,description,stock,replacement};
}
function add() {
  if (copy.value && acts.value.length<maxActs)
    propose([...acts.value,{idea:copy.value,after:null}],t('sequence.add')+' · '+copy.value.scene);
}
function replace(i:number) {
  const idea=copy.value;
  if (!idea) return;
  const after=acts.value[i].after;
  const keep=idea.fork && idea.branches.some(b=>b.label.trim()===after);
  propose(acts.value.map((old,j)=>i===j ? {idea,after:keep?after:null} : old),
    t('sequence.confirm',{n:i+1,name:idea.scene}),overrides.value,{index:i,original:acts.value[i]});
}
function move(i:number,delta:number) {
  const next=acts.value.slice();
  const [item]=next.splice(i,1);
  next.splice(i+delta,0,item);
  propose(next,t(delta<0?'sequence.before':'sequence.later')+' · '+item.idea.scene);
}
function remove(i:number) {
  propose(acts.value.filter((_,j)=>i!==j),t('sequence.drop',{name:acts.value[i].idea.scene}));
}
function join(i:number,event:Event) {
  const input=event.target as HTMLSelectElement;
  const label=input.value;
  input.value=acts.value[i].after??'';
  propose(acts.value.map((item,j)=>i===j ? {...item,after:label || null} : item),
    acts.value[i].idea.scene+' · '+(label || t('sequence.all')));
}
function setCount(key:string,event:Event) {
  const input=event.target as HTMLInputElement;
  const value=input.value && input.validity.valid ? Number(input.value) : undefined;
  input.value=String(compiled.value?.initial[key]);
  if (value===undefined || value===compiled.value?.initial[key]) return;
  propose(acts.value.slice(),t('sequence.start')+' · '+display(key),new Map(overrides.value).set(key,value));
}
function play(route?:ReviewRoute,visit?:number) {
  if (!compiled.value) return;
  const dialog=panel.value?.closest('dialog');
  trigger=document.activeElement instanceof HTMLButtonElement ? document.activeElement : null;
  readingPosition=dialog?.scrollTop ?? 0;
  focusRoute.value=route;
  focusVisit.value=visit;
  playing.value=true;
  if (dialog) dialog.scrollTop=0;
}

async function back() {
  if (!playing.value) return emit('back');
  playing.value=false;
  await nextTick();
  const dialog=panel.value?.closest('dialog');
  if (dialog) dialog.scrollTop=readingPosition;
  trigger?.focus({preventScroll:true});
  trigger=null;
}
function load(value:unknown) {
  const file=parseSequence(value);
  compileSequence(file);
  if (acts.value.length && !window.confirm(t('sequence.load'))) return false;
  undo.value=undefined;
  proposal.value=undefined;
  arranging.value=false;
  acts.value=file.acts;
  overrides.value=new Map(file.initial.map(item=>[item.key,item.value]));
  intent.value=file.intent;
  notice.value='';
  playing.value=false;
  return true;
}
function demo() {
  const lang=locale?.value ?? 'zh-CN';
  load(samples['../../examples/linked-scenes/'+lang+'.sequence.json']);
}
function save() {
  if (!arranged.value?.file) return;
  const blob=new Blob([JSON.stringify({...arranged.value.file,intent:intent.value})],{type:'application/json'});
  if (blob.size>ideaMaxBytes) {notice.value='sequence.large';return;}
  downloadBlob(blob,'SparkArc.sequence.json');
  notice.value='';
}
watch(intent,()=>{notice.value='';});
defineExpose({load});
</script>

<style scoped>
.sequence {line-height:1.65;overflow-wrap:anywhere;min-width:0;color:var(--spark-revision-ink)}
.binding {display:grid;grid-template-columns:minmax(0,1.22fr) minmax(0,1fr)}
nav, .tools {display:flex;align-items:center;gap:6px;flex-wrap:wrap}
nav {padding:9px 18px;border-block-end:1px solid var(--spark-revision-rule);justify-content:space-between}
button,input,select {font:inherit;border:1px solid var(--spark-revision-rule);border-radius:7px;background:var(--spark-revision-paper);
  color:var(--spark-revision-mark);padding:6px 10px;min-width:0;max-width:100%}
button {display:inline-flex;align-items:center;gap:6px;cursor:pointer;background:transparent;border-color:transparent;text-align:start}
button svg {flex:none}
button:disabled {opacity:.48;cursor:default}
button:enabled:hover,button.action {border-color:var(--action-edge);background:var(--action-paper);color:var(--action-ink)}
.pages,aside {padding:16px clamp(14px,2vw,26px);min-width:0}
aside {background:linear-gradient(128deg,var(--spark-revision-wash),transparent 55%)}
.demo {display:grid;justify-items:center;align-content:center;gap:12px}
.demo svg {width:min(92%,320px);color:var(--spark-revision-mark)}
strong {font-size:17px;margin-inline-end:auto}
p {margin:6px 0;font-size:16px}
small {display:block;color:var(--spark-text-muted);line-height:1.6;margin-block:4px}
ol {list-style:none;margin:18px 0 0;padding:0}
li {position:relative;margin-inline-start:14px;padding:0 0 24px 26px}
li:not(:last-child) {border-inline-start:1px dashed var(--spark-revision-rule)}
li .number {position:absolute;left:-18px;top:0;width:36px;line-height:34px;text-align:center;font-size:17px;
  background:var(--spark-revision-paper);isolation:isolate;color:var(--spark-revision-mark)}
.number::before,.number::after {content:'';position:absolute;inset:0;z-index:-1;
  background:var(--spark-primary);opacity:.13;border-radius:58% 42% 48% 52%/43% 59% 41% 57%;transform:rotate(-14deg)}
.number::after {inset:3px -2px 5px 5px;transform:rotate(36deg)}
.line {white-space:pre-line;max-height:6.6em;overflow:auto}
li.source {background:linear-gradient(112deg,var(--spark-revision-wash),transparent 88%)}
.tools button[aria-pressed=true] {color:var(--action-ink);background:var(--action-paper);border-color:var(--action-edge)}
li label {display:grid;gap:6px;padding:8px 0}
li .tools button {padding:4px 6px}
details {padding-block:9px;border-bottom:1px solid var(--spark-revision-rule)}
summary {cursor:pointer;color:var(--spark-revision-mark);font-size:16px}
.count {display:grid;grid-template-columns:minmax(0,1fr) minmax(86px,37%);gap:8px;align-items:center;margin-top:7px}
.route {display:grid;width:100%;grid-template-columns:20px minmax(0,1fr);gap:3px;
  padding:9px;margin-top:7px;color:inherit;line-height:1.6}
.alternate {margin:0 0 6px 12px;max-width:calc(100% - 12px);font-size:14px;
  border-inline-start:1px dashed var(--action-edge);border-radius:0}
.route svg {color:var(--spark-revision-mark);transition:transform .2s ease}
.route:is(:hover,:focus-visible) svg {transform:translateX(3px)}
.route span,.route small {grid-column:2}
.route small {margin:0;color:var(--spark-revision-mark)}
.route[data-stop] {background:linear-gradient(98deg,var(--spark-revision-wash),transparent)}
.paths[open] {max-height:54dvh;overflow:auto}
.paths[open] summary {position:sticky;top:0;z-index:1;background:var(--spark-revision-paper);padding-block:6px}
.paths strong {font-size:15px}
.warn {color:var(--spark-revision-cut)}
@media(prefers-reduced-motion:no-preference) {
  .rain {animation:rain 2s linear infinite}
  .trail {animation:step 2s linear infinite}
  li {animation:reveal .24s ease-out}
}
@keyframes rain {to{stroke-dashoffset:-33}}
@keyframes step {to{stroke-dashoffset:-14}}
@keyframes reveal {from{opacity:.25;transform:translateY(4px)}}
@media(max-width:740px) {
  .binding {grid-template-columns:minmax(0,1fr)}
  nav {padding-inline:8px}
  .demo svg {max-width:220px}
  .paths[open] {max-height:none;overflow:visible}
  .paths[open] summary {position:static}
  li .tools button {min-height:36px;padding-inline:8px}
  li {padding-bottom:12px}
}
</style>
