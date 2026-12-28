<template>
  <div v-if="project" class="bindings">
    <p v-if="failed" role="alert">{{ label('loadError') }}
      <UiButton size="small" @click="load">{{ t('views.common.reload') }}</UiButton>
    </p>
    <template v-else-if="store.loadedForProject === project && !store.loading">
      <BindingReview v-show="!draft" :project="project" @reviewing="reviewing = $event" />
      <template v-if="!reviewing">
        <template v-if="!draft">
          <details v-for="kind in kinds" :key="kind">
            <summary>{{ label(kind) }} · {{ lists[kind].length }}</summary>
            <p v-if="kind==='variables'">{{ label('variableHint') }}</p>
            <UiButton size="small" secondary @click="edit(kind)"><Plus :size="15" />{{ label('add') }}</UiButton>
            <button v-for="(entry,i) in lists[kind]" :key="entry.id" type="button" class="row" @click="edit(kind,i)">
              <span>{{ 'act_name' in entry ? entry.act_name : '{'+entry.name+'}' }}</span>
              <small>{{ 'func_name' in entry ? entry.func_name : entry.value.join(' · ') }}</small>
              <ChevronRight :size="15" />
            </button>
          </details>
        </template>
        <form v-else @submit.prevent="save(false)">
          <strong>{{ label(draft.kind) }}</strong>
          <label>{{ label('name') }}<UiInput v-model:value="draft.name" /></label>
          <template v-if="draft.kind==='methods'">
            <label>{{ label('method') }}<UiInput v-model:value="draft.method" /></label>
            <label>{{ label('handler') }}<UiInput v-model:value="draft.handler" /></label>
            <label>{{ label('category') }}<UiInput v-model:value="draft.category" /></label>
            <label>{{ label('description') }}<UiInput v-model:value="draft.description" /></label>
          </template>
          <label class="wide">{{ label(draft.kind==='methods' ? 'examples' : 'values') }} · JSON
            <UiInput v-model:value="draft.json" type="textarea" :autosize="{minRows:2,maxRows:8}" />
          </label>
          <p v-if="error" role="alert" class="wide">{{ label(error) }}</p>
          <footer class="wide">
            <UiPopconfirm v-if="draft.index>=0" @positive-click="save(true)">
              <template #trigger><UiButton quaternary type="error" :disabled="saving">{{ t('common.delete') }}</UiButton></template>
              {{ label('confirm') }}
            </UiPopconfirm>
            <UiButton quaternary :disabled="saving" @click="draft=null">{{ t('common.cancel') }}</UiButton>
            <UiButton type="primary" :loading="saving" @click="save(false)">{{ t('views.common.save') }}</UiButton>
          </footer>
        </form>
      </template>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { ChevronRight, Plus } from '@lucide/vue';
import { UiButton, UiInput, UiPopconfirm } from '@/components/controls';
import { useProjectStore } from '@/components/stores/projectStore';
import { useActionBindingStore } from '@/components/stores/actionBindingStore';
import BindingReview from './BindingReview.vue';

const { t } = useI18n();
const label = (key:string) => t('components.bindingEditor.' + key);
const projects = useProjectStore();
const project = computed(()=>projects.currentProject);
const store = useActionBindingStore();
const kinds = ['methods','variables'] as const;
type Kind = typeof kinds[number];
const lists = computed(()=>({methods:store.actionBindings, variables:store.registries}));
const reviewing = ref(false);
const failed = ref(false);
const saving = ref(false);
const error = ref('');
const draft = ref<{kind:Kind; index:number; name:string; method:string; handler:string;
  category:string; description:string; json:string} | null>(null);

async function load() {
  const target = project.value;
  failed.value = false;
  try { await store.load(target,true); }
  catch { if (project.value === target) failed.value = true; }
}
watch(project,()=>{
  reviewing.value = false;
  draft.value = null;
  void load();
},{immediate:true});

function edit(kind:Kind,index=-1) {
  const action = kind==='methods' ? store.actionBindings[index] : undefined;
  const variable = kind==='variables' ? store.registries[index] : undefined;
  error.value = '';
  draft.value = {kind,index,name:action?.act_name ?? variable?.name ?? '',
    method:action?.func_name ?? '',handler:action?.handler_type ?? '',
    category:action?.act_type ?? '',description:action?.act_description ?? '',
    json:action?.act_args_str ?? variable?.value_str ?? (kind==='methods' ? '{}' : '[]')};
}

async function save(remove:boolean) {
  const item = draft.value;
  const target = project.value;
  if (!item || !target || saving.value || target!==store.loadedForProject) return;
  const {kind,index} = item;
  const name = item.name.trim();
  const method = item.method.trim();
  const isAction = kind==='methods';
  let data;
  if (!remove) {
    if (!name || (isAction && !method)) { error.value='required'; return; }
    if (lists.value[kind].some((r,i)=>i!==index && ('act_name' in r ? r.act_name : r.name)===name)) {
      error.value='duplicate'; return;
    }
    try { data = JSON.parse(item.json); } catch { error.value='badJson'; return; }
    if (!data || typeof data!=='object' || Array.isArray(data)===isAction) { error.value='badJson'; return; }
  }
  saving.value = true;
  try {
    if (isAction) {
      const rows = store.actionBindings.slice();
      const old = rows[index];
      if (remove) rows.splice(index,1);
      else rows[index<0 ? rows.length : index] = {id:old?.id ?? Date.now(), act_name:name, func_name:method,
        handler_type:item.handler.trim() || null, act_type:item.category.trim() || null,
        act_description:item.description.trim() || null, act_args:data,
        parameters:old?.func_name === method && (old.handler_type ?? '')===item.handler.trim() ? old.parameters : undefined};
      await store.saveActionBindingsForProject(target,rows);
    } else {
      const rows = store.registries.slice();
      if (remove) rows.splice(index,1);
      else rows[index<0 ? rows.length : index] = {id:rows[index]?.id ?? Date.now(),name,value:data};
      await store.saveRegistriesForProject(target,rows);
    }
    if (draft.value===item) draft.value = null;
  } catch { if (draft.value===item) error.value='saveError'; }
  finally { saving.value=false; }
}
</script>

<style scoped>
.bindings { min-width:0; color:var(--spark-text); padding:0 6px 12px; overflow-wrap:anywhere; }
details { border-top:1px dashed var(--spark-revision-rule); padding:6px 0; }
summary { cursor:pointer; padding:9px 0; }
.row { display:grid; grid-template-columns:minmax(0,2fr) minmax(0,3fr) auto; width:100%; text-align:start;
  gap:8px; align-items:center; padding:10px 0; background:transparent; border:0; color:inherit; cursor:pointer; }
.row:hover,summary:hover { color:var(--spark-primary); }
small,p { color:var(--spark-text-muted); }
small { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
form { display:grid; gap:12px; grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr)); }
label { display:grid; min-width:0; gap:4px; }
strong,.wide { grid-column:1/-1; }
footer { display:flex; flex-wrap:wrap; justify-content:flex-end; gap:8px; }
[role=alert] { color:var(--spark-revision-cut); }
</style>
