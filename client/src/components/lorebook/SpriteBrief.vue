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
        <input type="checkbox" v-model="selection" :value="role.id" />
        <span>{{ role.name }} <small>#{{ role.id }}</small></span>
      </label>
    </div>
    <label class="line">
      {{ t('castArt.perRole') }}
      <select v-model.number="copies"><option v-for="n in 4" :key="n" :value="n">{{ n }}</option></select>
      <strong aria-live="polite">{{ t('castArt.total',{count:chosen.length, limit}) }}</strong>
    </label>
    <p v-if="search && chosen.length">{{ chosen.map(row=>row.name).join(' · ') }}</p>
    <textarea v-model="note" :placeholder="t('castArt.note')" :aria-label="t('castArt.note')" maxlength="1200" rows="2" />
    <div class="line">
      <button type="button" :disabled="!chosen.length" @click="copy">
        <Copy :size="15"/> {{ t(copied ? 'components.mcpConnectCard.copied' : 'handoffDesk.copy') }}
      </button>
      <button type="button" :aria-expanded="expanded" @click="expanded=!expanded">{{ t('handoffDesk.preview') }}</button>
    </div>
    <textarea v-if="expanded" readonly rows="7" :value="brief" @focus="selectText" :aria-label="t('handoffDesk.preview')" />
    <small v-if="manual" role="alert">{{ t('handoffDesk.manual') }}</small>
    <slot />
  </details>
</template>
<script setup lang="ts">
import {computed,ref,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {Copy} from '@lucide/vue';
import {useBriefCopy} from '@/composables/useBriefCopy';
import {useArtBrief} from '@/composables/useArtBrief';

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
function toggleAll(){
  const next=new Set(selection.value);
  for(const {id} of shown.value) {
    if(allShown.value) next.delete(id);
    else next.add(id);
  }
  selection.value=[...next];
}
watch(()=>props.missing,()=>{ selection.value=chosen.value.map(row=>row.id); });
const limit=computed(()=>chosen.value.length*copies.value);
const brief=computed(()=>{
  if(!chosen.value.length) return '';
  const jobs=chosen.value.map(({id,name})=>({
    assetType:'character_sprite', characterIds:[id],
    prompt:t('castArt.role',{name}) + (note.value.trim() ? '\n'+note.value.trim() : ''),
  }));
  const requirements=t('castArt.rules',{count:copies.value,limit:limit.value});
  return prepare(props.project,'character_sprite',requirements) + '\n\n' + JSON.stringify(jobs,null,2);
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
.cast label {display:flex;align-items:center;gap:6px;cursor:pointer;min-height:34px;min-width:0;}
input[type=checkbox] {accent-color:var(--spark-revision-mark);}
p,small {color:var(--spark-text-muted);}
input[type=search],select,textarea {max-width:100%;padding:5px 8px;color:inherit;font:inherit;border-radius:5px;
  background:var(--spark-revision-paper);border:1px solid var(--spark-revision-rule);}
textarea {width:100%;resize:vertical;box-sizing:border-box;}
</style>
