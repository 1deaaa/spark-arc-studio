<template>
  <div class="act-editor">
    <ui-text depth="3" class="ae-hint">{{ t('actEditor.hint') }}</ui-text>
    <div class="ae-header">
      <SparkSegment :model-value="mode" :options="modes" size="small" @update:model-value="switchMode" />
      <ui-button v-if="error" size="tiny" text @click="reset">{{ t('actEditor.reset') }}</ui-button>
    </div>
    <p v-if="error" role="alert" class="ae-error">{{ t(`actEditor.${error}`) }}</p>
    <div v-if="mode === 'visual'" class="ae-visual">
      <div class="ae-rows">
        <div v-for="(entry, idx) in entries" :key="entry.id" class="ae-row">
          <div class="ae-toolbar">
            <span class="ae-order">{{ idx + 1 }}</span>
            <ui-tag v-if="entry.refId" size="small" :title="entry.refId">{{ t('actEditor.linked') }}</ui-tag>
            <span class="ae-spacer" />
            <ui-button v-for="item in controls" :key="item.name" quaternary circle size="tiny"
              :disabled="item.disabled(idx)" :aria-label="item.label" :title="item.label" @click="item.run(idx)">
              <template #icon><ui-icon :component="item.icon" /></template>
            </ui-button>
          </div>
          <ui-select :value="entry.key || null" :options="keyOptions" :consistent-menu-width="false"
            filterable tag size="small" class="ae-key" :placeholder="t('actEditor.key')"
            @update:value="value => { entry.key = value; applyVisual(); }" />
          <ui-input :value="entry.value" size="small" class="ae-val" :placeholder="getValuePlaceholder(entry.key)"
            @update:value="value => { entry.value = value; applyVisual(); }" />
        </div>
      </div>
      <ui-button dashed block size="small" @click="addEntry">
        <template #icon><ui-icon :component="Plus" /></template>
        {{ t('actEditor.add') }}
      </ui-button>
    </div>
    <template v-else>
      <ui-input v-model:value="jsonText" type="textarea" :autosize="{ minRows: 4, maxRows: 10 }"
        :status="error ? 'error' : undefined" placeholder='{"bgm":"theme_sad","sound":"rain,wind"}'
        @blur="applyJson" />
      <ui-text depth="3" class="ae-hint">{{ t('actEditor.jsonHint') }}</ui-text>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, computed, toRaw } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiInput, UiSelect, UiButton, UiIcon, UiText, UiTag } from '@/components/controls';
import SparkSegment from '../share/SparkSegment.vue';
import { Plus, Copy, ArrowUp, ArrowDown, X } from '@lucide/vue';
import { useActionBindingStore } from '@/components/stores/actionBindingStore';
import { newRequestId } from '@/utils/requestId';
import type { ArcDialogueNode } from '@/services/arcParser';
import { actionRows, collectActions, parseActionJson, type ActionRow, type ActionUpdate } from '@/services/dialogueActions';

const props = defineProps<{ node: ArcDialogueNode }>();
const emit = defineEmits<{ change: [update: ActionUpdate] }>();
const { t } = useI18n();
const bindings = useActionBindingStore();
const mode = ref<'visual' | 'json'>('visual');
const modes = computed(() => [
  { value: 'visual' as const, label: t('actEditor.visual') },
  { value: 'json' as const, label: 'JSON' },
]);
const jsonText = ref('');
const error = ref('');
const entries = ref<(ActionRow & { id: number })[]>([]);
let nextId = 0;
let submitted: ActionUpdate | undefined;

const keyOptions = computed(() => bindings.actionBindings.filter(b => b.act_name.trim()).map(b => ({
  label: b.act_description ? `${b.act_name} — ${b.act_description}` : b.act_name,
  value: b.act_name,
})));

function getValuePlaceholder(key: string) {
  const binding = bindings.actionBindingMap[key];
  const args = Object.keys(binding?.act_args ?? {});
  return args.length ? args.join(', ') : binding?.act_description || t('actEditor.args');
}

function reset() {
  error.value = '';
  entries.value = actionRows(props.node).map(row => ({ ...row, id: ++nextId }));
  jsonText.value = JSON.stringify(props.node.act ?? {}, null, 2);
}

watch(() => [props.node, props.node.act, props.node.action_refs] as const, ([node, act, refs], previous) => {
  // 自己提交的更新保留输入焦点和未归一化的逗号，切换节点与撤销时重新读取。
  const own = previous?.[0] === node && submitted &&
    toRaw(act) === submitted.act && toRaw(refs) === submitted.action_refs;
  submitted = undefined;
  if (!own) reset();
}, { immediate: true });

function publish(result: ReturnType<typeof collectActions>) {
  if ('error' in result) {
    error.value = result.error;
    return false;
  }
  error.value = '';
  submitted = result.update;
  emit('change', result.update);
  return true;
}

function applyVisual() {
  return publish(collectActions(entries.value));
}

function applyJson() {
  if (mode.value !== 'json') return !error.value;
  const result = parseActionJson(jsonText.value, props.node);
  if ('error' in result) return publish(result);
  entries.value = actionRows(result.update).map(row => ({ ...row, id: ++nextId }));
  return publish(result);
}

function switchMode(next: 'visual' | 'json') {
  if (mode.value === next) return;
  if (next === 'json') {
    const result = collectActions(entries.value);
    if ('error' in result) return void publish(result);
    jsonText.value = JSON.stringify(result.update.act ?? {}, null, 2);
  } else if (!applyJson()) return;
  mode.value = next;
}

function addEntry() {
  const key = keyOptions.value.find(option => !entries.value.some(row => row.key === option.value))?.value ?? '';
  entries.value.push({ id: ++nextId, key, value: '' });
}

function move(index: number, step: number) {
  const [row] = entries.value.splice(index, 1);
  entries.value.splice(index + step, 0, row);
  applyVisual();
}

const controls = computed(() => [
  { name: 'up', icon: ArrowUp, label: t('actEditor.up'), disabled: (i: number) => i === 0,
    run: (i: number) => move(i, -1) },
  { name: 'down', icon: ArrowDown, label: t('actEditor.down'), disabled: (i: number) => i === entries.value.length - 1,
    run: (i: number) => move(i, 1) },
  { name: 'copy', icon: Copy, label: t('actEditor.copy'), disabled: () => false,
    run: (i: number) => {
      const row = entries.value[i];
      entries.value.splice(i + 1, 0, { id: ++nextId, key: '', value: row.value,
        refId: row.refId ? newRequestId() : undefined });
      applyVisual();
    } },
  { name: 'remove', icon: X, label: t('actEditor.remove'), disabled: () => false,
    run: (i: number) => { entries.value.splice(i, 1); applyVisual(); } },
]);
</script>

<style scoped>
.act-editor {
  display: flex;
  flex-direction: column;
  gap: 0;
  container-type: inline-size;
}

.ae-error { color: var(--n-error-color, #cf5050); margin: 0 0 8px; font-size: var(--spark-fs-xs); }
.ae-toolbar { display: flex; align-items: center; gap: 5px; width: 100%; }
.ae-order { opacity: .7; font-variant-numeric: tabular-nums; }
.ae-spacer { flex: 1; }
.ae-header {
  justify-content: space-between;
  display: flex;
  align-items: center;
  margin-bottom: 10px;
}

.ae-visual {
  display: flex;
  flex-direction: column;
  gap: 0;
}

.ae-hint {
  font-size: var(--spark-fs-xs);
  display: block;
  padding: 8px 0 4px;
}

.ae-rows {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 2px;
}

.ae-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px 6px;
  background: var(--n-color-embedded, rgba(128,128,128,.05));
  border-radius: 6px;
  padding: 6px 8px;
  border: 1px solid var(--n-border-color, rgba(128,128,128,.15));
}

.ae-key {
  flex: 1 1 140px;
  min-width: 0;
}

.ae-val {
  flex: 2 1 100px;
  min-width: 0;
}

@container (max-width: 320px) {
  .ae-key {
    flex: 1 1 100%;
  }
}

</style>
