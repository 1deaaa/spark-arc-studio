<template>
  <section class="beats">
    <p>{{ t('studio.rulesHint') }}</p>
    <section v-for="group in groups" :key="group.title">
      <h4>{{ t('studio.' + group.title) }}</h4>
      <div v-for="row in state.rows.filter(item => group.kinds.includes(item.kind))" :key="row.field + row.index" class="line">
        <button type="button" @click="start(row.kind, row)">
          <PencilLine :size="14" />{{ t('studio.' + row.kind) }} · {{ row.name }}
          <b v-if="numeric(row.kind)">× {{ row.amount }}</b>
        </button>
        <button type="button" :aria-label="t('studio.removeRule') + ' ' + row.name" @click="remove(row)"><X :size="15"/></button>
      </div>
      <div class="tools">
        <template v-for="kind in group.kinds" :key="kind">
          <button type="button" v-if="canAdd(kind)" :aria-pressed="form?.kind === kind" @click="start(kind)">
            <Plus :size="14"/>{{ t('studio.' + kind) }}
          </button>
        </template>
      </div>
      <div v-if="form && group.kinds.includes(form.kind)" class="compose" @keydown.esc.stop="cancel">
        <label>{{ t('studio.' + form.kind) }}
          <input v-model="form.name" :list="suggestionId" @keydown.enter="submitName" maxlength="128" :placeholder="t('studio.' + (numeric(form.kind) ? 'nameHint' : 'eventHint'))" />
        </label>
        <datalist :id="suggestionId">
          <option v-for="name in names" :key="name" :value="name"/>
        </datalist>
        <label v-if="numeric(form.kind)">{{ t('studio.amount') }}
          <input type="number" @keydown.enter="submitName" v-model.number="form.amount" step="1" :min="form.kind === 'set' ? -2147483648 : 1" />
        </label>
        <small v-if="form.kind === 'take'">{{ t('studio.costHint') }}</small>
        <small v-if="form.kind === 'event'">{{ t('studio.eventHelp') }}</small>
        <small v-if="error" role="alert">{{ t('studio.invalid') }}</small>
        <div class="tools">
          <button type="button" @click="commit"><Check :size="15"/>{{ t('studio.apply') }}</button>
          <button type="button" @click="cancel">{{ t('nodeEditor.cancel') }}</button>
        </div>
      </div>
    </section>
    <p v-if="state.complex.length">{{ t('studio.complex') }}</p>
    <details>
      <summary>{{ t('studio.advanced') }}</summary>
      <p>{{ t('studio.advancedHint') }}</p>
      <h4>{{ t('nodeEditor.sceneRuntime.conditions') }}</h4>
      <ConditionsEditor :model-value="scene.conditions" @update:model-value="value => update({conditions:value})" />
      <h4>{{ t('nodeEditor.sceneRuntime.effects') }}</h4>
      <EffectsEditor :model-value="scene.effects" @update:model-value="value => update({effects:value})" />
      <h4>{{ t('studio.legacy') }}</h4>
      <label>{{ t('nodeEditor.sceneRuntime.buttonText') }}
        <input :value="scene.button_text" @change="update({button_text:($event.target as HTMLInputElement).value.trim() || undefined})" />
      </label>
      <label>{{ t('nodeEditor.sceneRuntime.priority') }}
        <input type="number" step="1" min="-2147483648" max="2147483647" :value="scene.priority" @change="setPriority" />
      </label>
      <label><input type="checkbox" :checked="scene.hiden" @change="update({hiden:!scene.hiden || undefined})" /> {{ t('nodeEditor.sceneRuntime.hiddenScene') }}</label>
    </details>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, useId, watch } from 'vue';
import { useSceneStore } from '@/components/stores/sceneStore';
import { useI18n } from 'vue-i18n';
import { Plus, Check, X, PencilLine } from '@lucide/vue';
import { changeBeat, fieldOf, readBeats, type Beat, type BeatKind, type BeatRow } from '@/services/sceneBeats';
import type { ArcScene } from '@/services/arcParser';
import ConditionsEditor from './ConditionsEditor.vue';
import EffectsEditor from './EffectsEditor.vue';

const props = defineProps<{ scene: ArcScene }>();
const emit = defineEmits<{ change:[patch:Partial<ArcScene>] }>();
const { t } = useI18n();
const groups: { title:string; kinds:BeatKind[] }[] = [
  { title:'before', kinds:['need','event'] },
  { title:'after', kinds:['give','take','set','once'] },
];
const state = computed(() => readBeats(props.scene));
const form = ref<Beat>();
const editing = ref<number>();
const store = useSceneStore();
const suggestionId = useId();
const names = computed(() => {
  const kind = form.value?.kind;
  if (!kind || !Array.isArray(store.scriptData)) return [];
  const suggestions = new Set<string>();
  for (const scene of store.scriptData) {
    for (const row of readBeats(scene).rows) {
      if (numeric(kind) ? numeric(row.kind) : kind === row.kind) suggestions.add(row.name);
    }
  }
  return [...suggestions];
});
function submitName(event: KeyboardEvent) {
  if (event.isComposing) return;
  event.preventDefault();
  commit();
}
const error = ref(false);
const numeric = (kind: BeatKind) => kind !== 'once' && kind !== 'event';
function canAdd(kind: BeatKind) {
  const field = fieldOf(kind);
  return field === 'trigger_event' || field === 'once_key' ? !props.scene[field] : !state.value.complex.includes(field);
}
function start(kind: BeatKind, row?: BeatRow) {
  editing.value = row?.index;
  form.value = { kind, name:row?.name ?? (kind === 'once' ? props.scene.scene : ''), amount:row?.amount ?? 1 };
  error.value = false;
}
function cancel() {
  form.value = undefined;
  editing.value = undefined;
  error.value = false;
}
watch(() => [props.scene, props.scene.conditions, props.scene.effects, props.scene.trigger_event, props.scene.once_key], cancel);
function update(patch: Partial<ArcScene>) {
  emit('change', patch);
  cancel();
}
function commit() {
  if (!form.value) return;
  try { update(changeBeat(props.scene, form.value, editing.value)); }
  catch { error.value = true; }
}
function remove(row: BeatRow) {
  update(changeBeat(props.scene, row, row.index, true));
}
function setPriority(event: Event) {
  const field = event.target as HTMLInputElement;
  if (field.reportValidity()) update({ priority:field.value ? field.valueAsNumber : undefined });
}
</script>
<style scoped>
.beats { display:grid; gap:14px; padding:8px 0; min-width:0; font-size:15px; }
.beats section, details { border-top:1px solid var(--spark-border); padding:12px 0; min-width:0; }
h4,summary { font-size:16px; margin-bottom:8px; }
p,small,label { display:block; color:var(--spark-text-muted); font-size:14px; line-height:1.7; }
button,.tools,.line { display:flex; align-items:center; gap:6px; }
.tools { flex-wrap:wrap; }
button { cursor:pointer; color:var(--spark-primary); text-align:start; padding:7px 9px; background:transparent; border:0; font:inherit; overflow-wrap:anywhere; }
button:hover,button[aria-pressed=true],.line { background:linear-gradient(105deg,var(--spark-primary-container),transparent); }
.line { justify-content:space-between; margin-bottom:4px; }
.line button:first-child { color:inherit; flex:1; }
.line b, .line :deep(svg) { flex:none; }
.compose { padding:10px; background:var(--spark-primary-container); border-radius:4px 14px 4px 4px; margin-top:8px; }
input:not([type=checkbox]) { width:100%; background:var(--spark-panel-bg); border:1px solid var(--spark-border); padding:8px; border-radius:6px; color:var(--spark-text); font-size:16px; margin:4px 0 10px; }
summary { cursor:pointer; color:var(--spark-primary); }
details h4 { margin-top:16px; }
[role=alert] { color:var(--spark-danger); }
</style>
