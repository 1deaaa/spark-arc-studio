<template>
  <details class="cast" @toggle="toggle">
    <summary>{{ t('witness.cast') }}</summary>
    <small v-if="loading" role="status">{{ t('witness.loading') }}</small>
    <button v-else-if="failed" type="button" @click="load">{{ t('witness.retry') }}</button>
    <template v-else-if="people.length">
      <small>{{ t('witness.castHint') }}</small>
      <label>{{ t('witness.focus') }}
        <select v-model="focus">
          <option value="">{{ t('witness.choose') }}</option>
          <option v-for="person in people" :key="person.id" :value="person.id">{{ person.label }}</option>
        </select>
      </label>
      <template v-if="center">
        <button type="button" :disabled="disabled || included.has(center.id)" @click="emit('add',center)">
          <Plus v-if="!included.has(center.id)" :size="15"/>
          {{ center.label }} · {{ t(included.has(center.id) ? 'witness.included' : 'witness.include') }}
        </button>
        <small v-if="!neighbors.length">{{ t('witness.noLinks') }}</small>
        <div v-for="{person,links} in neighbors" :key="person.id" class="neighbor">
          <div>
            <p v-for="link in links" :key="link.id">
              {{ byId.get(link.source)?.label }} → {{ byId.get(link.target)?.label }}
              <strong>{{ link.relation }}</strong>
              <small v-if="link.note">{{ link.note }}</small>
            </p>
          </div>
          <button type="button" :disabled="disabled || included.has(person.id)" @click="emit('add',person)">
            <Plus v-if="!included.has(person.id)" :size="15"/>
            {{ person.label }} · {{ t(included.has(person.id) ? 'witness.included' : 'witness.include') }}
          </button>
        </div>
      </template>
    </template>
    <small v-else>{{ t('witness.empty') }}</small>
  </details>
</template>

<script setup lang="ts">
import { computed, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Plus } from '@lucide/vue';
import { fetchCharacters, fetchCharacterRelations, type CharacterRelation } from '@/services/storyService';
import type { Witness } from '@/services/revealStudy';

type Person={id:string;label:string};
const props=defineProps<{project:string; subject?:string; witnesses:Witness[]; disabled:boolean}>();
const emit=defineEmits<{add:[person:Person]}>();
const {t}=useI18n();
const people=shallowRef<Person[]>([]);
const links=shallowRef<CharacterRelation[]>([]);
const focus=ref('');
const loading=ref(false);
const failed=ref(false);
const expanded=ref(false);
const included=computed(()=>new Set(props.witnesses.map(row=>row.characterId)));
const byId=computed(()=>new Map(people.value.map(person=>[person.id,person])));
const center=computed(()=>byId.value.get(focus.value));
const neighbors=computed(()=>{
  const groups=new Map<string,{person:Person;links:CharacterRelation[]}>();
  for (const link of links.value) {
    const id=link.source===focus.value ? link.target : link.target===focus.value ? link.source : '';
    const person=byId.value.get(id);
    if (!person || id===focus.value) continue;
    const group=groups.get(id) ?? {person,links:[] as CharacterRelation[]};
    group.links.push(link);
    groups.set(id,group);
  }
  return [...groups.values()];
});

function toggle(event:Event) {
  expanded.value=(event.currentTarget as HTMLDetailsElement).open;
}
let request=0;
watch([expanded,()=>props.project],()=>{
  request++;
  focus.value='';
  people.value=[];
  links.value=[];
  failed.value=false;
  loading.value=false;
  if (expanded.value && props.project) void load();
});
async function load() {
  const token=++request;
  loading.value=true;
  failed.value=false;
  try {
    const [cast,relations]=await Promise.all([fetchCharacters(props.project),fetchCharacterRelations(props.project)]);
    if (token!==request) return;
    const counts=new Map<string,number>();
    for (const {name} of cast) counts.set(name,(counts.get(name)??0)+1);
    people.value=cast.map(({id,name})=>({id:String(id),label:counts.get(name)===1 ? name : name+' #'+id}));
    links.value=relations;
    // 只预选唯一同名的档案，不据此添加人物或填写知情时间。
    if (props.subject && counts.get(props.subject)===1) {
      focus.value=String(cast.find(person=>person.name===props.subject)!.id);
    }
  } catch {
    if (token===request) failed.value=true;
  } finally {
    if (token===request) loading.value=false;
  }
}
</script>

<style scoped>
.cast {margin:10px 0;padding:8px 12px;overflow-wrap:anywhere;background:linear-gradient(105deg,var(--spark-revision-wash),transparent);border-inline-start:2px solid var(--spark-revision-rule)}
summary,button {cursor:pointer;color:var(--spark-revision-mark)}
small {display:block;color:var(--spark-text-muted);margin:5px 0;white-space:pre-wrap}
label {display:grid;gap:5px}
select {font:inherit;color:inherit;min-width:0;width:100%;background:var(--spark-revision-paper);border:1px solid var(--spark-revision-rule);padding:7px;border-radius:7px}
.neighbor {display:flex;flex-wrap:wrap;align-items:center;gap:4px 12px;border-top:1px dashed var(--spark-revision-rule);padding-block:6px}
.neighbor div {flex:1 1 14em;min-width:0}
p {margin:4px 0}
strong {margin-inline-start:.45em}
button {display:flex;align-items:center;gap:4px;background:transparent;border:0;padding:8px 4px;font:inherit;text-align:start;max-width:100%}
button:disabled {cursor:default;color:var(--spark-text-muted)}
button:enabled:hover {background:var(--spark-revision-wash)}
</style>
