<template>
  <div class="effects-editor">
    <!-- 模式切换 -->
    <div class="ee-header">
      <SparkSegment
        v-if="visual && !parseError"
        v-model="mode"
        :options="[{value:'visual',label:t('stateEditor.visual')},{value:'json',label:'JSON'}]"
        size="small"
      />
      <ui-text v-if="parseError" type="error">{{ t('stateEditor.error') }}</ui-text>
      <ui-text v-if="!visual && !parseError" depth="3">{{ t('stateEditor.source') }}</ui-text>
    </div>

    <!-- 可视化模式 -->
    <ui-text v-if="mode === 'visual'" depth="3">{{ t('stateEditor.hint') }}</ui-text>
    <div v-if="mode === 'visual'" class="ee-visual">
      <!-- 空状态 -->
      <ui-text v-if="effects.length === 0" depth="3" class="ee-hint">
        {{ t('stateEditor.noEffects') }}
      </ui-text>

      <!-- 效果行列表 -->
      <div v-else class="ee-rows">
        <div v-for="(effect, idx) in effects" :key="idx" class="ee-row">
          <ui-select
            v-model:value="effect.op"
            :options="opOptions"
            size="small"
            class="ee-op"
            @update:value="emitChange"
          />
          <ui-input
            v-model:value="effect.key"
            :placeholder="t('sandbox.variable')"
            size="small"
            class="ee-key"
            @input="emitChange"
          />
          <ui-input
            v-if="needsValue(effect.op)"
            v-model:value="effect.valueStr"
            :placeholder="t('stateEditor.value')"
            size="small"
            class="ee-val"
            @input="emitChange"
          />
          <div v-else class="ee-val-placeholder" />
          <ui-button
            quaternary
            circle
            size="small"
            type="error"
            style="flex-shrink:0"
            @click="removeEffect(idx)"
          >
            <template #icon><ui-icon :component="X" /></template>
          </ui-button>
        </div>
      </div>

      <ui-button dashed block size="small" @click="addEffect" style="margin-top:6px">
        <template #icon><ui-icon :component="Plus" /></template>
        {{ t('stateEditor.effect') }}
      </ui-button>
    </div>

    <!-- JSON 源码模式 -->
    <ui-input
      v-else
      v-model:value="jsonText"
      type="textarea"
      :autosize="{ minRows: 4, maxRows: 10 }"
      placeholder='[{"op":"set","key":"npc.venti.met","value":true}]'
      :status="parseError ? 'error' : undefined"
      class="ee-json"
      @blur="onJsonBlur"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, ref, reactive, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import type { SceneEffectItem } from '@/services/arcParser';
import { displayStateValue, isStateRow, parseStateValue } from '@/utils/sceneStateValue';
import {
  UiInput, UiSelect, UiButton, UiIcon, UiText,
} from '@/components/controls';
import SparkSegment from '../share/SparkSegment.vue';
import { Plus, X } from '@lucide/vue';

/**
 * 效果行的内部表示（场景完成后的状态写入）。
 *
 * op 说明：
 * - set         → 设置变量为指定值
 * - unset       → 删除变量（重置为 null）
 * - add         → 数值累加
 * - mark_played → 标记此键为已播放/true（等价于 set key true）
 * - unlock      → 解锁某个区域/功能（等价于 set key true）
 */
interface EffectRow {
  op: string;
  key: string;
  valueStr: string; // 始终以字符串编辑，emit 时自动推断类型
}

const props = defineProps<{
  /** 对应 SceneData.effects：数组格式（op/key/value 对象列表），或 null */
  modelValue: unknown[] | Record<string, unknown> | null | undefined;
}>();

const emit = defineEmits<{
  (e: 'update:modelValue', val: SceneEffectItem[] | Record<string, unknown> | null): void;
}>();

const { t } = useI18n();
const visual = ref(true);
const mode = ref<'visual' | 'json'>('visual');
const effects = reactive<EffectRow[]>([]);
const jsonText = ref('');

/** op 下拉选项（带说明） */
const parseError = ref(false);
const operations = ['set', 'unset', 'add', 'mark_played', 'unlock'];
const opOptions = computed(() => operations.map(value => ({
  value, label: value + ' · ' + t(`stateEditor.${value}`),
})));

/** set 和 add 需要 value 字段，其他操作不需要 */
function needsValue(op: string) {
  return op === 'set' || op === 'add';
}

/** 从外部 modelValue 同步到内部状态 */
function loadFromValue(val: unknown[] | Record<string, unknown> | null | undefined) {
  parseError.value = false;
  jsonText.value = val == null ? '' : JSON.stringify(val, null, 2);
  const list = Array.isArray(val) ? val : val == null ? [] : [val];
  effects.splice(0);
  if (!list.every(item => isStateRow(item, 'key', operations))) {
    visual.value = false;
    mode.value = 'json';
    return;
  }
  visual.value = true;
  for (const row of list) effects.push({
    op: String(row.op ?? 'set'), key: String(row.key), valueStr: displayStateValue(row.value),
  });
}

watch(() => props.modelValue, val => loadFromValue(val), { immediate: true, deep: true });

/** 将效果行转为输出数组 */
function toValue(): SceneEffectItem[] | null {
  if (effects.length === 0) return null;
  return effects.map(e => {
    const item: Record<string, unknown> = { op: e.op, key: e.key };
    if (needsValue(e.op)) {
      item.value = parseStateValue(e.valueStr);
    }
    return item;
  });
}

function emitChange() {
  if (mode.value !== 'visual') return;
  const val = toValue();
  emit('update:modelValue', val);
  jsonText.value = val ? JSON.stringify(val, null, 2) : '';
}

function addEffect() {
  effects.push({ op: 'set', key: '', valueStr: '' });
  emitChange();
}

function removeEffect(idx: number) {
  effects.splice(idx, 1);
  emitChange();
}

function onJsonBlur() {
  const raw = jsonText.value.trim();
  if (!raw) {
    loadFromValue(null);
    emit('update:modelValue', null);
    return;
  }
  try {
    const parsed = JSON.parse(raw);
    if (typeof parsed !== 'object' || (Array.isArray(parsed) &&
      parsed.some(row => !row || typeof row !== 'object' || Array.isArray(row)))) throw new Error();
    emit('update:modelValue', parsed);
    loadFromValue(parsed);
  } catch {
    parseError.value = true;
  }
}
</script>

<style scoped>
.effects-editor {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.ee-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.ee-visual {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.ee-segment {
  flex-wrap: wrap;
}
.ee-rows {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.ee-row {
  display: grid;
  grid-template-columns: 150px minmax(0, 2fr) minmax(0, 1.2fr) auto;
  align-items: center;
  gap: 8px;
  padding: 10px;
  border: 1px solid color-mix(in srgb, var(--spark-border), transparent 8%);
  border-radius: 12px;
  background: color-mix(in srgb, var(--spark-panel-bg), var(--spark-primary) 3%);
}
.ee-op { width: 150px; flex-shrink: 0; }
.ee-key { min-width: 0; }
.ee-val { min-width: 0; }
.ee-val-placeholder { min-width: 0; }
.ee-hint {
  font-size: var(--spark-fs-xs);
  padding: 2px 0;
}
.ee-json {
  font-family: monospace;
  font-size: var(--spark-fs-xs);
}

@media (max-width: 720px) {
  .ee-row {
    grid-template-columns: 1fr;
  }

  .ee-op {
    width: 100%;
  }
}
</style>
