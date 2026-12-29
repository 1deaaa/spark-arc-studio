<template>
  <details class="cast-art">
    <summary>{{ t('castArt.title', {count:missing.length}) }}</summary>
    <p>{{ t('castArt.help') }}</p>
    <div class="line">
      <input v-if="missing.length>6" v-model="search" type="search" :placeholder="t('views.characters.searchPlaceholder')"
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
    <label v-if="batches.length>1" class="line">
      {{ t('castArt.scope') }}
      <select v-model.number="batch">
        <option v-for="(group,i) in batches" :key="i" :value="i" :disabled="!group.length">
          {{ t('castArt.batch',{ index:i+1, count:batches.length, limit:group.length*copies }) }}
        </option>
        <option :value="-1">{{ t('castArt.whole') }}</option>
      </select>
    </label>
    <p v-if="(search || batches.length>1) && active.length">{{ active.map(row=>row.name).join(' · ') }}</p>
    <textarea v-model="note" :placeholder="t('castArt.note')" :aria-label="t('castArt.note')" maxlength="1200" rows="2" />
    <div class="line">
      <button type="button" :disabled="!active.length" @click="copy">
        <Copy :size="15"/> {{ t(copied ? 'components.mcpConnectCard.copied' : 'handoffDesk.copy') }}
      </button>
      <button type="button" :aria-expanded="expanded" @click="expanded=!expanded">{{ t('handoffDesk.preview') }}</button>
    </div>
    <textarea v-if="expanded" readonly rows="7" :value="brief" @focus="selectText" :aria-label="t('handoffDesk.preview')" />
    <ArtProof v-if="jobs.length" v-model:text-only="textOnly" :project="project" :jobs="jobs" :roles="active"
      v-slot="{ person }">
      <label class="personal" :key="person.id">
        {{ t('artProof.personal', { name:person.name, id:person.id }) }}
        <textarea v-model="notes[person.id]" maxlength="1200" rows="2" :placeholder="t('artProof.example')" />
      </label>
    </ArtProof>
    <small v-if="manual" role="alert">{{ t('handoffDesk.manual') }}</small>
    <slot />
  </details>
</template>
<script setup lang="ts">
import {computed,ref,watch} from 'vue';
import {useI18n} from 'vue-i18n';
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
const note=ref('');
const shown=computed(()=>{
  const q=search.value.trim().toLowerCase();
  return props.missing.filter(row=>!q || row.name.toLowerCase().includes(q) || row.id.includes(q));
});
const chosen=computed(()=>props.missing.filter(row=>selection.value.includes(row.id)));
const allShown=computed(()=>shown.value.length>0 && shown.value.every(row=>selection.value.includes(row.id)));
const batch=ref(0);
const groups=ref<string[][]>([]);
// 只在作者主动增删委托或调整候选数量时重分。接收立绘导致缺口减少时保留批号。
function regroup(){
  const size=Math.floor(spriteIntakeLimit/copies.value);
  const ids=chosen.value.map(row=>row.id);
  const next:string[][]=[];
  for(let i=0;i<ids.length;i+=size) next.push(ids.slice(i,i+size));
  groups.value=next;
  batch.value=0;
}
watch(copies,regroup);
const batches=computed(()=>{
  const roles=new Map(chosen.value.map(row=>[row.id,row]));
  return groups.value.map(ids=>ids.flatMap(id=>roles.get(id) ?? []));
});
const active=computed(()=>batch.value<0 ? chosen.value : batches.value[batch.value] ?? []);
function toggleAll(){
  const next=new Set(selection.value);
  for(const {id} of shown.value) {
    if(allShown.value) next.delete(id);
    else next.add(id);
  }
  selection.value=[...next];
  regroup();
}
const limit=computed(()=>chosen.value.length*copies.value);
const textOnly = ref(false);
const notes = ref<Record<string, string>>({});
watch(() => props.missing, (current, previous) => {
  const prior = new Map(previous.map(row=>[row.id,row.name]));
  selection.value = chosen.value.filter(row=>prior.get(row.id)===row.name).map(row => row.id);
  if (batch.value >= 0 && !active.value.length && chosen.value.length) {
    batch.value = batches.value.findIndex(group=>group.length);
  }
  if (!chosen.value.length) regroup();
  const names = new Map(current.map(row => [row.id, row.name]));
  for (const row of previous) {
    if (names.get(row.id) !== row.name) delete notes.value[row.id];
  }
});
watch(() => props.project, () => {
  notes.value = {};
  selection.value = [];
  regroup();
  search.value = note.value = '';
  textOnly.value = false;
});
const jobs = computed(() => active.value.map(({id,name}) => artRequest('character_sprite',
  [t('castArt.role',{name}),note.value.trim(),notes.value[id]?.trim()].filter(Boolean).join('\n'),
  [id], [], textOnly.value)));
const brief=computed(()=>{
  if(!active.value.length) return '';
  const limit=active.value.length*copies.value;
  const header=batch.value>=0 && batches.value.length>1
    ? t('castArt.batch',{index:batch.value+1,count:batches.value.length,limit})+'\n' : '';
  const requirements=header+t('castArt.rules',{count:copies.value,limit});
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
.personal { display:grid; gap:.3rem; margin-top:.55rem; }
.cast label {display:flex;align-items:center;gap:6px;cursor:pointer;min-height:34px;min-width:0;}
input[type=checkbox] {accent-color:var(--spark-revision-mark);}
p,small {color:var(--spark-text-muted);}
input[type=search],select,textarea {max-width:100%;padding:5px 8px;color:inherit;font:inherit;border-radius:5px;
  background:var(--spark-revision-paper);border:1px solid var(--spark-revision-rule);}
textarea {width:100%;resize:vertical;box-sizing:border-box;}
</style>
