<template>
  <div class="property-control">
    <UiInput v-if="spec.kind === 'text'" :value="field.value" type="textarea" class="property-input-el"
      :autosize="{ minRows:1, maxRows:6 }" :placeholder="t('components.lorebookEditor.fieldValuePlaceholder')"
      :aria-label="spec.name" @update:value="value => emit('value',value)" />
    <template v-else>
      <select :aria-label="spec.name" :value="field.value"
        @change="emit('value', ($event.target as HTMLSelectElement).value)">
        <option value="">{{ t('worldCard.empty') }}</option>
        <option v-if="unknown" :value="field.value" disabled>{{ field.value }}</option>
        <option v-for="value in options" :key="value" :value="value">{{ value }}</option>
      </select>
      <button v-if="target != null" type="button" :title="t('worldCard.open')" :aria-label="t('worldCard.open')"
        @click="emit('visit',target)"><ArrowUpRight :size="17" /></button>
    </template>
    <button type="button" :title="t('worldCard.configure')" :aria-label="t('worldCard.configure')"
      :aria-expanded="editing" @click="toggle"><SlidersHorizontal :size="15" /></button>
  </div>
  <small v-if="unknown" role="status">{{ t('worldCard.'+unknown) }}</small>
  <form v-if="editing" @submit.prevent="apply">
    <label>{{ t('worldCard.configure') }}
      <select v-model="kind">
        <option v-for="key in kinds" :key="key" :value="key">{{ t('worldCard.'+key) }}</option>
      </select>
    </label>
    <label v-if="kind==='choice'">{{ t('worldCard.list') }}
      <textarea v-model="draft" rows="4" maxlength="1600" />
    </label>
    <small v-if="kind==='link'">{{ t('worldCard.linkHint') }}</small>
    <button type="button" @click="editing=false">{{ t('common.cancel') }}</button>
    <button type="submit" :disabled="!valid">{{ t('worldCard.apply') }}</button>
  </form>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { ArrowUpRight, SlidersHorizontal } from '@lucide/vue';
import { UiInput } from '@/components/controls';
import type { WorldviewField } from '@/utils/worldviewMarkdown';
import { propertyIssue, propertyLabel, validOptions, type PropertyKind, type PropertySpec } from '@/utils/worldviewCards';

const props = defineProps<{
  field:WorldviewField; spec:PropertySpec; titles:Map<string,number|null>; active:number;
}>();
const emit = defineEmits<{ value:[value:string]; label:[label:string]; visit:[index:number] }>();
const { t } = useI18n();
const kinds:PropertyKind[] = ['text','choice','link'];
const editing = ref(false);
const kind = ref<PropertyKind>('text');
const draft = ref('');
const choices = computed(() => draft.value.split('\n').map(v=>v.trim()).filter(Boolean));
const valid = computed(() => kind.value!=='choice' || validOptions(choices.value));
const options = computed(() => props.spec.kind==='link'
  ? [...props.titles].flatMap(([name,index]) => index!=null && index!==props.active ? [name] : [])
  : props.spec.options);
const unknown = computed(() => propertyIssue(props.spec, props.field.value, props.titles, props.active));
const target = computed(() => props.spec.kind==='link' && !unknown.value ? props.titles.get(props.field.value) : null);
watch(() => props.field.label, () => { editing.value=false; });
function toggle() {
  if (!editing.value) {
    kind.value=props.spec.kind;
    draft.value=props.spec.options.join('\n');
  }
  editing.value=!editing.value;
}
function apply() {
  if (!valid.value) return;
  emit('label',propertyLabel({ name:props.spec.name, kind:kind.value, options:choices.value }));
  editing.value=false;
}
</script>

<style scoped>
.property-control {display:flex;align-items:center;gap:4px}
.property-control>*:first-child {flex:1;min-width:0}
button,select,textarea {font:inherit;color:inherit;background:transparent;border:none;padding:8px;max-width:100%}
select,textarea {width:100%;background:var(--spark-revision-paper);border:1px solid var(--spark-revision-rule);border-radius:7px}
button {color:var(--spark-revision-mark);cursor:pointer;border-radius:6px}
button:hover,button[aria-expanded=true] {background:var(--spark-revision-wash)}
button:disabled {opacity:.45;cursor:default}
small {display:block;line-height:1.65;color:var(--spark-revision-mark);overflow-wrap:anywhere}
form {margin-top:8px;padding-block:8px;border-top:1px dashed var(--spark-revision-rule)}
label {display:grid;gap:5px;margin-bottom:6px}
textarea {resize:vertical}
</style>
