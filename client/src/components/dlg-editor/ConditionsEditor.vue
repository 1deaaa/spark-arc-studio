<template>
  <div class="conditions-editor">
    <!-- 模式切换 -->
    <div class="ce-header">
      <SparkSegment
        v-if="visual && !parseError"
        v-model="mode"
        :options="[{value:'visual',label:t('stateEditor.visual')},{value:'json',label:'JSON'}]"
        size="small"
      />
      <ui-tag v-if="parseError" type="error" size="small" style="margin-left:8px">{{ t('stateEditor.error') }}</ui-tag>
      <ui-text v-if="!visual && !parseError" depth="3">{{ t('stateEditor.source') }}</ui-text>
    </div>

    <!-- 可视化模式 -->
    <ui-text v-if="mode === 'visual'" depth="3">{{ t('stateEditor.hint') }}</ui-text>
    <div v-if="mode === 'visual'" class="ce-visual">
      <!-- 逻辑类型 -->
      <div class="ce-logic-row">
        <ui-text depth="3" class="ce-logic-label">{{ t('stateEditor.logic') }}</ui-text>
        <SparkSegment
          :model-value="logicType"
          :options="[{value:'all',label:t('stateEditor.all')},{value:'any',label:t('stateEditor.any')}]"
          size="small"
          @update:model-value="v => { logicType = v; emitChange() }"
        />
      </div>

      <!-- 条件为空提示 -->
      <ui-text v-if="conditions.length === 0" depth="3" class="ce-hint">
        {{ t('stateEditor.open') }}
      </ui-text>

      <!-- 条件行列表 -->
      <div v-else class="ce-rows">
        <div v-for="(cond, idx) in conditions" :key="idx" class="ce-row">
          <ui-input
            v-model:value="cond.varName"
            :placeholder="t('sandbox.variable')"
            size="small"
            class="ce-var"
            @input="emitChange"
          />
          <ui-select
            v-model:value="cond.op"
            :options="opOptions"
            size="small"
            class="ce-op"
            @update:value="emitChange"
          />
          <ui-input
            v-model:value="cond.valueStr"
            :placeholder="t('stateEditor.value')"
            size="small"
            class="ce-val"
            @input="emitChange"
          />
          <ui-button
            quaternary
            circle
            size="small"
            type="error"
            style="flex-shrink:0"
            @click="removeCondition(idx)"
          >
            <template #icon><ui-icon :component="X" /></template>
          </ui-button>
        </div>
      </div>

      <ui-button dashed block size="small" @click="addCondition" style="margin-top:6px">
        <template #icon><ui-icon :component="Plus" /></template>
        {{ t('stateEditor.condition') }}
      </ui-button>
    </div>

    <!-- JSON 源码模式 -->
    <ui-input
      v-else
      v-model:value="jsonText"
      type="textarea"
      :autosize="{ minRows: 4, maxRows: 10 }"
      :status="parseError ? 'error' : undefined"
      placeholder='{"all":[{"var":"quest.main.step","op":"==","value":3}]}'
      class="ce-json"
      @blur="onJsonBlur"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { displayStateValue, isStateRow, parseStateValue } from '@/utils/sceneStateValue';
import {
  UiInput, UiSelect, UiButton,
  UiIcon, UiText, UiTag,
} from '@/components/controls';
import SparkSegment from '../share/SparkSegment.vue';
import { Plus, X } from '@lucide/vue';

/** 条件行的内部表示（仅在可视化模式使用） */
interface ConditionRow {
  varName: string;
  op: string;
  valueStr: string; // 始终以字符串编辑，emit 时自动推断类型
}

const props = defineProps<{
  /** conditions 可以是 all/any 对象、旧式 KV 对象、数组（旧式格式），或 null */
  modelValue: Record<string, unknown> | Array<unknown> | null | undefined;
}>();

const emit = defineEmits<{
  (e: 'update:modelValue', val: Record<string, unknown> | Array<unknown> | null): void;
}>();

const { t } = useI18n();
const visual = ref(true);
const mode = ref<'visual' | 'json'>('visual');
const logicType = ref<'all' | 'any'>('all');
const conditions = reactive<ConditionRow[]>([]);
const jsonText = ref('');
const parseError = ref(false);

const opOptions = [
  { label: '==', value: '==' },
  { label: '!=', value: '!=' },
  { label: '>', value: '>' },
  { label: '>=', value: '>=' },
  { label: '<', value: '<' },
  { label: '<=', value: '<=' },
];

/** 从外部 modelValue 同步到内部状态 */
function loadFromValue(val: Record<string, unknown> | Array<unknown> | null | undefined) {
  parseError.value = false;
  jsonText.value = val == null ? '' : JSON.stringify(val, null, 2);
  const group = val && !Array.isArray(val) && Object.keys(val).length === 1
    ? ('all' in val ? 'all' : 'any' in val ? 'any' : null) : null;
  const list = group ? (val as Record<string, unknown>)[group] : val == null ? [] : [val];
  conditions.splice(0);
  if (!Array.isArray(list) || !list.every(item => isStateRow(item, 'var', opOptions.map(o => o.value)))) {
    visual.value = false;
    mode.value = 'json';
    return;
  }
  visual.value = true;
  logicType.value = group ?? 'all';
  for (const row of list) conditions.push({
    varName: String(row.var), op: String(row.op ?? '=='), valueStr: displayStateValue(row.value),
  });
}

watch(() => props.modelValue, val => loadFromValue(val), { immediate: true, deep: true });

/** 将条件行转为输出对象 */
function toValue(): Record<string, unknown> | null {
  if (conditions.length === 0) return null;
  const list: Record<string, unknown>[] = conditions.map(c => {
    return { var: c.varName, op: c.op, value: parseStateValue(c.valueStr) };
  });
  return { [logicType.value]: list };
}

function emitChange() {
  if (mode.value !== 'visual') return;
  const val = toValue();
  emit('update:modelValue', val);
  jsonText.value = val ? JSON.stringify(val, null, 2) : '';
}

function addCondition() {
  conditions.push({ varName: '', op: '==', valueStr: '' });
  emitChange();
}

function removeCondition(idx: number) {
  conditions.splice(idx, 1);
  emitChange();
}

function onJsonBlur() {
  const raw = jsonText.value.trim();
  if (!raw) {
    loadFromValue(null);
    parseError.value = false;
    emit('update:modelValue', null);
    return;
  }
  try {
    const parsed = JSON.parse(raw) as Record<string, unknown> | Array<unknown>;
    parseError.value = false;
    if (parsed !== null && typeof parsed !== 'object') throw new Error();
    emit('update:modelValue', parsed);
    loadFromValue(parsed);
  } catch {
    parseError.value = true;
  }
}
</script>

<style scoped>
.conditions-editor {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.ce-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.ce-visual {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.ce-logic-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 6px;
}
.ce-logic-label {
  font-size: var(--spark-fs-xs);
  white-space: nowrap;
}
.ce-segment {
  flex-wrap: wrap;
}
.ce-rows {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.ce-row {
  display: grid;
  grid-template-columns: minmax(0, 2fr) 92px minmax(0, 1.3fr) auto;
  align-items: center;
  gap: 8px;
  padding: 10px;
  border: 1px solid color-mix(in srgb, var(--spark-border), transparent 8%);
  border-radius: 12px;
  background: color-mix(in srgb, var(--spark-panel-bg), var(--spark-primary) 3%);
}
.ce-var { min-width: 0; }
.ce-op { width: 92px; flex-shrink: 0; }
.ce-val { min-width: 0; }
.ce-hint {
  font-size: var(--spark-fs-xs);
  padding: 2px 0;
}
.ce-json {
  font-family: monospace;
  font-size: var(--spark-fs-xs);
}

@media (max-width: 720px) {
  .ce-row {
    grid-template-columns: 1fr;
  }

  .ce-op {
    width: 100%;
  }
}
</style>
