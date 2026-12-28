<template>
  <details class="term-range" :open="expanded" @toggle="expanded=($event.target as HTMLDetailsElement).open">
    <summary>{{ t('termRange.title') }}</summary>
    <template v-if="expanded">
    <div class="modes" role="group" :aria-label="t('termRange.title')">
      <label v-for="item in modes" :key="item" :class="{selected:mode===item}">
        <input type="radio" v-model="mode" :value="item" :disabled="disabled" />
        {{ t('termGuard.'+item) }}
      </label>
    </div>
    <p>{{ t(mode==='preserve' ? 'termGuard.hint' : 'termRange.scope') }}</p>
    <p role="status" v-if="partial">{{ t('termRange.partial') }}</p>
    <label v-for="key in ends" :key="key" class="bound">
      {{ t('termRange.'+key) }}
      <select :value="edge[key]" @change="edge[key]=($event.target as HTMLSelectElement).value">
        <optgroup v-for="[chapter,rows] in groups" :key="chapter" :label="chapter">
          <option v-for="m in rows" :key="m.key" :value="m.key">
            {{ chapter }} · {{ m.hit.line }}　{{ m.hit.before.slice(-12) }}{{ m.hit.matched }}{{ m.hit.after.slice(0,12) }}
          </option>
        </optgroup>
      </select>
    </label>
    <div class="actions">
      <label>{{ t('termRange.usage') }}
        <select v-model="role">
          <option v-for="name in usages" :value="name" :key="name">{{ t('terms.'+name) }}</option>
        </select>
      </label>
      <label v-if="mode==='rename'"><input type="checkbox" v-model="protect"/>{{ t('termRange.protect') }}</label>
    </div>
    <template v-if="plan">
      <div class="timeline" aria-hidden="true">
        <i :style="{flex:plan.start}"></i><i class="within" :style="{flex:plan.end-plan.start+1}"></i>
        <i :style="{flex:matches.length-1-plan.end}"></i>
      </div>
      <div v-for="at in [...new Set([plan.start,plan.end])]" :key="at" class="quote">
        <small>{{ matches[at].hit.display_path }} · {{ matches[at].hit.line }}</small>
        <p>{{ matches[at].hit.before }}<mark>{{ matches[at].hit.matched }}</mark>
          <ins v-if="!plan.next[matches[at].key].keep">{{ addressFor(plan.next[matches[at].key].role,replacement,variants) }}</ins>
          <small v-else>{{ t('terms.keep') }}</small>{{ matches[at].hit.after }}</p>
      </div>
      <p>{{ t('termRange.total',{n:plan.edit,c:plan.chapters,k:plan.preserve,s:plan.skipped}) }}</p>
      <p v-if="plan.earlierEdits" role="alert">{{ t('termRange.conflict',{n:plan.earlierEdits}) }}</p>
      <template v-if="plan.reverting.length">
        <details class="conflicts">
          <summary>{{ t('termGuard.review',{n:plan.reverting.length}) }}</summary>
          <div v-for="{hit,key} in plan.reverting" :key="key" class="quote">
            <small>{{ hit.display_path }} · {{ hit.line }} · {{ t('terms.'+choices[key].role) }}</small>
            <p>{{ hit.before }}<mark>{{ hit.matched }}</mark>{{ hit.after }}</p>
          </div>
        </details>
        <label class="confirm"><input type="checkbox" v-model="confirmed" :disabled="disabled"/>
          {{ t('termGuard.confirm',{n:plan.reverting.length}) }}
        </label>
      </template>
      <p v-if="plan.limit" role="alert">{{ t('terms.limit') }}</p>
      <button type="button" :disabled="!ready" @click="apply">
        {{ t(mode==='preserve' ? 'termGuard.apply' : 'termRange.apply') }}
      </button>
    </template>
    <p v-else role="alert">{{ t('termRange.order') }}</p>
    <button type="button" v-if="undo" :disabled="disabled" @click="restore">{{ t('termRange.undo') }}</button>
    </template>
  </details>
</template>

<script setup lang="ts">
import {computed,ref,shallowRef,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {addressFor,planTermRange,usages,type Decision,type Usage} from '@/services/termSheet';
import type {ReadingMark} from '@/services/revealStudy';

const props=defineProps<{matches:ReadingMark[];boundary?:string;replacement:string;variants:Record<string,string>;disabled:boolean;partial:boolean}>();
const choices=defineModel<Record<string,Decision>>({required:true});
const {t}=useI18n();
const expanded=ref(!!props.boundary);
const ends=['from','to'] as const;
const edge=ref({from:props.boundary || props.matches[0].key,to:props.matches.at(-1)!.key});
const modes=['rename','preserve'] as const;
const mode=ref<typeof modes[number]>('rename');
const confirmed=ref(false);
const role=ref<Usage>('plain');
const protect=ref(!!props.boundary);
const groups=computed(()=>{
  const map=new Map<string,ReadingMark[]>();
  for (const row of props.matches) {
    const path=row.hit.display_path;
    if (!map.has(path)) map.set(path,[]);
    map.get(path)!.push(row);
  }
  return map;
});
const plan=computed(()=>planTermRange(props.matches,choices.value,edge.value.from,edge.value.to,role.value,protect.value,mode.value));
watch(plan,()=>{confirmed.value=false;});
const ready=computed(()=>{
  const row=plan.value;
  return row && !props.disabled && !row.limit && !row.earlierEdits && row.edit+row.preserve>0 &&
    (!row.reverting.length || confirmed.value);
});
const undo=shallowRef<Record<string,Decision>>();
function apply() {
  if (!ready.value || !plan.value) return;
  // 既可新增保留标记，也可能把先前的改动转为保留。撤回时一并还原用法。
  undo.value=choices.value;
  choices.value=plan.value.next;
}
function restore() {
  if (!undo.value || props.disabled) return;
  choices.value=undo.value;
  undo.value=undefined;
}
// 手动复核后不再撤回这批标注，避免抹掉更新的逐句决定。
watch(choices,(now,previous)=>{if (now===previous) undo.value=undefined;},{deep:true});
</script>

<style scoped>
.term-range {padding-block:8px;border-block:1px dashed var(--spark-revision-rule);margin-bottom:12px}
summary,button {color:var(--spark-revision-mark);cursor:pointer}
.bound {display:grid;grid-template-columns:auto minmax(0,1fr);gap:10px;align-items:center;margin:10px 0}
select,button {background:var(--spark-revision-paper);color:inherit;border:1px solid var(--spark-revision-rule);font:inherit;border-radius:6px;max-width:100%;padding:6px}
.modes {display:flex;flex-wrap:wrap;gap:4px;padding:4px;background:var(--spark-revision-wash);border-radius:9px}
.modes label {flex:1 1 auto;display:flex;align-items:center;justify-content:center;padding:6px;cursor:pointer}
.modes .selected {color:var(--spark-revision-mark);background:var(--spark-revision-paper);border-radius:6px}
.conflicts {max-height:32dvh;overflow:auto;padding:8px 12px;border-inline-start:2px solid var(--spark-revision-mark)}
.confirm {display:block;padding-block:12px;line-height:1.7}
.actions {display:flex;align-items:center;gap:12px;flex-wrap:wrap}
input {accent-color:var(--spark-revision-mark);margin-inline-end:6px}
.timeline {display:flex;margin:14px 0;height:5px;background:var(--spark-revision-wash)}
.within {background:var(--spark-revision-mark);border-radius:60% 22% 55% 16%}
p,.quote {font-size:14px;line-height:1.75}
.quote p {margin:2px 0 8px;white-space:pre-wrap}
small {color:var(--spark-text-muted)}
mark,ins,button {background:linear-gradient(110deg,var(--spark-revision-wash),transparent);color:var(--spark-revision-mark)}
button {margin-inline-end:8px}
button:disabled {opacity:.55;cursor:default}
</style>
