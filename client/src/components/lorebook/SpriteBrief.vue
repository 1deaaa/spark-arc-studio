<template>
  <details class="cast-art">
    <summary>{{ t('castArt.title', {count:missing.length}) }}</summary>
    <p>{{ t('castArt.help') }}</p>
    <div class="line">
      <input v-if="missing.length>6 || search" v-model="search" type="search" :placeholder="t('views.characters.searchPlaceholder')"
        :aria-label="t('views.characters.searchPlaceholder')" />
      <button type="button" :disabled="!shown.length" @click="toggleAll">
        {{ t(allShown ? 'castArt.none' : 'castArt.all') }}
      </button>
    </div>
    <div class="cast">
      <label v-for="role in shown" :key="role.id">
        <input type="checkbox" v-model="selection" :value="role.id" @change="regroup" />
        <span>{{ role.name }} <small>#{{ role.id }}</small></span>
      </label>
    </div>
    <label class="line">
      {{ t('castArt.perRole') }}
      <select v-model.number="copies"><option v-for="n in 4" :key="n" :value="n">{{ n }}</option></select>
      <strong aria-live="polite">{{ t('castArt.total',{count:chosen.length, limit}) }}</strong>
    </label>
    <details v-if="chosen.length" class="receipts">
      <summary>{{ t('castArt.gaps',{done:chosen.length*copies-limit,left:limit}) }}</summary>
      <p>{{ t('castArt.localMarks') }}</p>
      <div class="cast">
        <div v-for="person in chosen" :key="person.id" class="line">
          <span>{{ person.name }} · #{{ person.id }}</span>
          <button v-for="n in copies" :key="n" type="button" :aria-pressed="!!received.get(person.id)?.has(n)"
            :aria-label="person.name+' · '+t('castArt.slot',{n})" @click="mark(person.id,n)">
            {{ received.get(person.id)?.has(n)?'✓':'○' }} {{ n }}
          </button>
        </div>
      </div>
    </details>
    <details v-if="chosen.length" class="budget">
      <summary>{{ t('castArt.budget') }}<span v-if="problem"> · !</span>
        <span v-else-if="batchCost"> · {{ t('castArt.cost',{amount:batchCost}) }}</span>
        <span v-else-if="cap"> · {{ t('castArt.ceiling',{n:cap}) }}</span>
      </summary>
      <div class="numbers">
        <label>{{ t('castArt.ceilingLabel') }}<input v-model="cap" inputmode="numeric" maxlength="4" /></label>
        <label>{{ t('castArt.price') }}<input v-model="unit" inputmode="decimal" maxlength="14" /></label>
        <label>{{ t('castArt.spend') }}<input v-model="spend" inputmode="decimal" maxlength="14" /></label>
      </div>
      <p>{{ t('castArt.priceHint') }}</p>
      <button v-if="cap || unit || spend" type="button" @click="clearBudget">{{ t('castArt.resetBudget') }}</button>
    </details>
    <p v-if="chosen.length && problem" role="alert">{{ t('castArt.'+problem,{n:batchCount}) }}</p>
    <p v-else-if="active.length && (cap || unit || spend)" role="status">
      {{ t('castArt.estimate',{n:batchCount}) }}
      <span v-if="plan.price">{{ t('castArt.fullCost',{amount:estimateCost(plan.price,limit)}) }}</span>
    </p>
    <label v-if="batches.length>1" class="line">
      {{ t('castArt.scope') }}
      <select v-model.number="batch">
        <option v-for="(group,i) in batches" :key="i" :value="i" :disabled="!group.length">
          {{ t('castArt.batch',{ index:i+1, count:batches.length, limit:amount(group) }) }}
        </option>
        <option v-if="limit<=plan.allowance" :value="-1">{{ t('castArt.whole') }}</option>
      </select>
    </label>
    <p v-if="(search || batches.length>1) && active.length">{{ active.map(row=>row.name).join(' · ') }}</p>
    <label class="line" v-if="chosen.length || independent">
      <input type="checkbox" v-model="independent" />
      {{ t('castArt.independent') }}
    </label>
    <template v-if="independent">
      <p>{{ t('castArt.boundary') }}</p>
      <div class="studies">
        <label class="personal" v-for="person in studyRows" :key="person.id">
          <span>{{ person.name }} · {{ person.study.code }}</span>
          <textarea v-model="person.study.text"
            :placeholder="t('castArt.describe')" maxlength="1200" rows="2" />
        </label>
      </div>
      <small v-if="unfinished" role="status">{{ t('castArt.unfinished',{count:unfinished}) }}</small>
    </template>
    <textarea v-else v-model="note" :placeholder="t('castArt.note')" :aria-label="t('castArt.note')" maxlength="1200" rows="2" />
    <div class="line">
      <button type="button" :disabled="!brief" @click="copy">
        <Copy :size="15"/> {{ t(copied ? 'components.mcpConnectCard.copied' : 'handoffDesk.copy') }}
      </button>
      <button type="button" :aria-expanded="expanded" @click="expanded=!expanded">{{ t('handoffDesk.preview') }}</button>
    </div>
    <textarea v-if="expanded" readonly rows="7" :value="brief" @focus="selectText" :aria-label="t('handoffDesk.preview')" />
    <ArtProof v-if="!independent && jobs.length" v-model:text-only="textOnly" :project="project" :jobs="jobs" :roles="active" :outputs="outputs"
      v-slot="{ person }">
      <label class="personal" :key="person.id">
        {{ t('artProof.personal', { name:person.name, id:person.id }) }}
        <textarea v-model="notes[person.id]" maxlength="1200" rows="2" :placeholder="t('artProof.example')" />
      </label>
    </ArtProof>
    <small v-if="manual" role="alert">{{ t('handoffDesk.manual') }}</small>
    <slot :aliases="aliases" :received="received" :copies="copies" :mark="mark" />
  </details>
</template>
<script setup lang="ts">
import {computed,ref,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {estimateCost,spriteBudget} from '@/utils/spriteBudget';
import {Copy} from '@lucide/vue';
import {useBriefCopy} from '@/composables/useBriefCopy';
import ArtProof from '../share/ArtProof.vue';
import {artRequest, spriteIntakeLimit, useArtBrief} from '@/composables/useArtBrief';

const props=defineProps<{project:string; missing:{id:string;name:string}[]}>();
const {t}=useI18n();
const prepare=useArtBrief();
const search=ref('');
const selection=ref<string[]>([]);
const copies=ref(1);
const cap=ref('');
const unit=ref('');
const spend=ref('');
function clearBudget(){
  cap.value=unit.value=spend.value='';
}
const plan=computed(()=>spriteBudget(cap.value,unit.value,spend.value));
const note=ref('');
const shown=computed(()=>{
  const q=search.value.trim().toLowerCase();
  return props.missing.filter(row=>!q || row.name.toLowerCase().includes(q) || row.id.includes(q));
});
const chosen=computed(()=>props.missing.filter(row=>selection.value.includes(row.id)));
const allShown=computed(()=>shown.value.length>0 && shown.value.every(row=>selection.value.includes(row.id)));
const batch=ref(0);
const groups=ref<string[][]>([]);
const received=ref(new Map<string,Set<number>>());
function gaps(id:string){
  const checked=received.value.get(id);
  return Array.from({length:copies.value},(_,i)=>i+1).filter(n=>!checked?.has(n));
}
function amount(rows:readonly {id:string}[]){
  return rows.reduce((total,row)=>total+gaps(row.id).length,0);
}
function mark(id:string,n:number){
  if(!Number.isInteger(n) || n<1 || n>copies.value || !props.missing.some(row=>row.id===id)) return;
  const checked=received.value.get(id)??new Set<number>();
  if(checked.has(n)) checked.delete(n);
  else checked.add(n);
  if(checked.size) received.value.set(id,checked);
  else received.value.delete(id);
  if(selection.value.includes(id)) regroup();
}
// 逐人按缺口拆批。超出单批上限的角色单独提示，不能悄悄漏掉。
function regroup(){
  const size=Math.min(plan.value.allowance,spriteIntakeLimit);
  const next:string[][]=[];
  let used=0;
  for (const {id} of chosen.value) {
    const count=gaps(id).length;
    if (!count) continue;
    if (!next.length || used+count>size) {
      next.push([]);
      used=0;
    }
    next[next.length-1].push(id);
    used+=count;
  }
  groups.value=next;
  batch.value=0;
}
watch([copies,()=>plan.value.allowance],regroup);
const batches=computed(()=>{
  const roles=new Map(chosen.value.map(row=>[row.id,row]));
  return groups.value.map(ids=>ids.flatMap(id=>roles.get(id) ?? []));
});
const planned=computed(()=>batch.value<0 ? chosen.value.filter(row=>gaps(row.id).length) : batches.value[batch.value] ?? []);
const batchCount=computed(()=>amount(planned.value));
const problem=computed(()=>plan.value.error || (batchCount.value>plan.value.allowance?'tooSmall':null));
const active=computed(()=>problem.value ? [] : planned.value);
const batchCost=computed(()=>plan.value.price && active.value.length
  ? estimateCost(plan.value.price,batchCount.value) : '');
function toggleAll(){
  const next=new Set(selection.value);
  for(const {id} of shown.value) {
    if(allShown.value) next.delete(id);
    else next.add(id);
  }
  selection.value=[...next];
  regroup();
}
const limit=computed(()=>amount(chosen.value));
const textOnly = ref(false);
const notes = ref<Record<string, string>>({});
const independent = ref(false);
// 代号只在本面板有效。切批时保留，角色更名、补入或切换项目时失效。
const studies = ref(new Map<string, {code:string;text:string}>());
const aliases = computed(() => new Map(Array.from(studies.value, ([id, study]) => [study.code,id])));
watch([independent,active], ([enabled, people]) => {
  if (!enabled) return;
  for (const {id} of people) {
    if (studies.value.has(id)) continue;
    const bytes = crypto.getRandomValues(new Uint8Array(6));
    const code = 's'+Array.from(bytes, n=>n.toString(16).padStart(2,'0')).join('');
    studies.value.set(id, {code,text:''});
  }
});
const studyRows = computed(()=>active.value.flatMap(({id,name})=>{
  const study=studies.value.get(id);
  return study ? [{id,name,study}] : [];
}));
const unfinished = computed(()=>active.value.filter(({id})=>!studies.value.get(id)?.text.trim()).length);
watch(() => props.missing, (current, previous) => {
  const prior = new Map(previous.map(row=>[row.id,row.name]));
  selection.value = chosen.value.filter(row=>prior.get(row.id)===row.name).map(row => row.id);
  if (batch.value >= 0 && !planned.value.length && chosen.value.length) {
    batch.value = batches.value.findIndex(group=>group.length);
  }
  if (!chosen.value.length) regroup();
  const names = new Map(current.map(row => [row.id, row.name]));
  for (const row of previous) {
    if (names.get(row.id) !== row.name) {
      delete notes.value[row.id];
      studies.value.delete(row.id);
      received.value.delete(row.id);
    }
  }
});
watch(() => props.project, () => {
  clearBudget();
  studies.value.clear();
  received.value.clear();
  notes.value = {};
  selection.value = [];
  regroup();
  search.value = note.value = '';
  textOnly.value = false;
});
const jobs = computed(() => active.value.map(({id,name}) => artRequest('character_sprite',
  [t('castArt.role',{name}),note.value.trim(),notes.value[id]?.trim()].filter(Boolean).join('\n'),
  [id], [], textOnly.value)));
function files(id:string,code:string){
  return gaps(id).map(n=>`sprite-${code}-0${n}.png`);
}
const outputs=computed(()=>Object.fromEntries(active.value.map(({id})=>[id,files(id,id)])));
const brief=computed(()=>{
  if(!active.value.length) return '';
  const limit=batchCount.value;
  if (independent.value) {
    if (unfinished.value) return '';
    const entries = studyRows.value.map(({study,id}) => {
      return { files: files(id,study.code),
        description: study.text.trim() };
    });
    const prompt = t('castArt.studyRules',{limit})+'\n\n'+JSON.stringify(entries,null,2);
    return [t('handoffDesk.spriteFile'),prompt].join('\n\n');
  }
  const header=batch.value>=0 && batches.value.length>1
    ? t('castArt.batch',{index:batch.value+1,count:batches.value.length,limit})+'\n' : '';
  const requirements=header+t('castArt.rules',{count:copies.value,limit})+'\n'+t('castArt.exactFiles')+'\n'+
    active.value.flatMap(({id})=>outputs.value[id]).join('\n');
  return prepare(props.project,artRequest('character_sprite',requirements)) + '\n\n' + JSON.stringify(jobs.value,null,2);
});
const {expanded,copied,manual,copy,selectText}=useBriefCopy(brief);
</script>
<style scoped>
.cast-art {min-width:0; font-size:var(--spark-fs-sm); line-height:1.65; overflow-wrap:anywhere;}
summary,button {cursor:pointer; color:var(--spark-revision-mark); font:inherit; padding:5px 0;}
button:disabled {opacity:.5;cursor:default;}
button svg {display:inline;vertical-align:middle;}
.line,.cast {display:flex;align-items:center;flex-wrap:wrap;gap:4px 14px;margin-block:6px;}
.cast {max-height:28dvh;overflow:auto;overscroll-behavior:contain;background:linear-gradient(115deg,var(--spark-revision-wash),transparent);padding:6px;}
.studies { max-height:38dvh; overflow:auto; overscroll-behavior:contain; }
.receipts .cast { display:block; }
.receipts button { padding:.25em .5em; border-radius:5px; }
.receipts [aria-pressed=true] { background:var(--action-paper); box-shadow:inset 0 -1px var(--spark-revision-mark); }
.budget { border-block:1px dashed var(--spark-revision-rule); margin-block:.65em; }
.numbers { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,9em),1fr)); gap:.6em; }
.numbers label { min-width:0; display:grid; gap:.3em; }
.numbers input { font:inherit; min-width:0; width:100%; box-sizing:border-box; padding:.4em; border-radius:5px;
  background:var(--spark-revision-paper); color:inherit; border:1px solid var(--spark-revision-rule); }
.personal { display:grid; gap:.3rem; margin-top:.55rem; }
.cast label {display:flex;align-items:center;gap:6px;cursor:pointer;min-height:34px;min-width:0;}
input[type=checkbox] {accent-color:var(--spark-revision-mark);}
p,small {color:var(--spark-text-muted);}
input[type=search],select,textarea {max-width:100%;padding:5px 8px;color:inherit;font:inherit;border-radius:5px;
  background:var(--spark-revision-paper);border:1px solid var(--spark-revision-rule);}
textarea {width:100%;resize:vertical;box-sizing:border-box;}
</style>
