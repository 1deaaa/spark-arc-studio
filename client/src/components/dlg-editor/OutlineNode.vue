<template>
  <div 
    class="outline-node" 
    :class="[`type-${node.type}`, `depth-${depth}`, { expanded: isExpanded, editing: isEditing }]"
  >
    <!-- 节点卡片 -->
    <div class="node-card" @click="toggleExpand">
      <!-- 展开/折叠指示器 -->
      <div class="expand-toggle" v-if="hasChildren">
        <ui-icon :component="isExpanded ? ChevronDown : ChevronRight" />
      </div>
      <div class="expand-placeholder" v-else></div>
      
      <!-- 节点类型标识 -->
      <div class="node-type-badge" :class="node.type">
        {{ typeLabel }}
      </div>
      
      <!-- 节点内容 -->
      <div class="node-main" @click.stop>
        <div class="node-header">
          <ui-input
            v-if="isEditing"
            v-model:value="editingNode.title"
            size="small"
            @keyup.enter="saveEdit"
            @keyup.escape="cancelEdit"
            ref="titleInput"
          />
          <span v-else class="node-title">{{ node.title }}</span>
          <!-- chapter 是历史兼容字段；用户界面按模式显示剧幕或分卷序号。 -->
          <SparkTag v-if="node.type === 'chapter' && node.chapter" type="primary" size="tiny">{{ groupIndexLabel }} {{ node.chapter }}</SparkTag>

          <!-- 节拍映射标识 -->
          <SparkTag v-if="node.mapped_beats?.length" type="info" size="tiny">{{ t('components.outlineNode.linkedBeats') }}: {{ node.mapped_beats.join(', ') }}</SparkTag>

          <div class="tension-indicator" v-if="node.tension">
            <SparkTag :type="tensionType" size="tiny">{{ tensionLabel }}</SparkTag>
          </div>
          <SparkTag v-if="node.emotional_target" type="warning" size="tiny" :ghost="true" style="margin-left: 8px;">🎯 {{ node.emotional_target }}</SparkTag>
        </div>
        
        <div class="node-description" v-if="!isEditing && node.description">
          <div class="mapped-beats" v-if="node.mapped_beats?.length">
            <SparkTag v-for="bId in node.mapped_beats" :key="bId" size="tiny" type="info" :ghost="true">{{ t('components.outlineNode.linkedBeatItem', { id: bId }) }}</SparkTag>
          </div>
          <ui-ellipsis :line-clamp="2">{{ node.description }}</ui-ellipsis>
        </div>
        
        <ui-input
          v-if="isEditing"
          v-model:value="editingNode.description"
          type="textarea"
          size="small"
          :autosize="{ minRows: 2, maxRows: 4 }"
          :placeholder="t('components.outlineNode.descPlaceholder')"
        />
        
        <!-- 扩展编辑字段 -->
        <div v-if="isEditing" class="edit-extras">
          <ui-form-item v-if="node.type === 'chapter'" :label="groupNumberLabel" label-placement="left" size="small">
            <ui-input-number v-model:value="editingNode.chapter" :min="1" size="small" :placeholder="groupNumberPlaceholder"/>
          </ui-form-item>
          <ui-form-item :label="t('components.outlineNode.linkedBeats')" label-placement="left" size="small" v-if="node.type === 'chapter'">
            <ui-dynamic-tags v-model:value="editingMappedBeats" />
          </ui-form-item>
          <ui-form-item :label="t('components.outlineNode.emotionalTarget')" label-placement="left" size="small">
            <ui-input v-model:value="editingNode.emotional_target" :placeholder="t('components.outlineNode.emotionalTargetPlaceholder')" />
          </ui-form-item>
          <ui-form-item :label="t('components.outlineNode.mood')" label-placement="left" size="small">
            <ui-input v-model:value="editingNode.mood" :placeholder="t('components.outlineNode.moodPlaceholder')" />
          </ui-form-item>
          <ui-form-item :label="t('components.outlineNode.tension')" label-placement="left" size="small">
              <SparkSegment
              :model-value="editingNode.tension ?? ''"
              :options="[{value:'Low',label:t('components.outlineNode.tensionLow')},{value:'Medium',label:t('components.outlineNode.tensionMedium')},{value:'High',label:t('components.outlineNode.tensionHigh')},{value:'Explosive',label:t('components.outlineNode.tensionExplosive')}]"
              size="small"
              @update:model-value="v => editingNode.tension = v as OutlineTension"
            />
          </ui-form-item>
          <ui-form-item v-if="node.type === 'scene'" :label="t('components.outlineNode.characters')" label-placement="left" size="small">
            <ui-dynamic-tags v-model:value="editingNode.characters" />
          </ui-form-item>
        </div>
        
        <!-- 标签展示 -->
        <div class="node-tags" v-if="!isEditing && (node.mood || node.characters?.length)">
          <SparkTag v-if="node.mood" size="tiny" type="info">{{ node.mood }}</SparkTag>
          <SparkTag v-for="chr in (node.characters || [])" :key="chr" size="tiny" type="default">{{ chr }}</SparkTag>
        </div>
      </div>
      
      <!-- 操作按钮 -->
      <div class="node-actions" @click.stop>
        <template v-if="isEditing">
          <ui-button size="tiny" type="primary" :aria-label="t('common.confirm')" @click="saveEdit">
            <ui-icon :component="Check" />
          </ui-button>
          <ui-button size="tiny" :aria-label="t('common.cancel')" @click="cancelEdit">
            <ui-icon :component="X" />
          </ui-button>
        </template>
        <template v-else>
          <ui-button size="tiny" quaternary :aria-label="t('common.edit')" @click="startEdit">
            <ui-icon :component="SquarePen" />
          </ui-button>
          <ui-dropdown :options="actionOptions" @select="handleAction" trigger="click">
            <ui-button size="tiny" quaternary :aria-label="t('paper.more')">
              <ui-icon :component="EllipsisVertical" />
            </ui-button>
          </ui-dropdown>
        </template>
      </div>
    </div>
    
    <!-- 子节点 -->
    <transition name="expand">
      <div v-if="isExpanded && hasChildren" class="node-children">
        <OutlineNode
          v-for="(child, idx) in node.children"
          :key="child.id"
          :node="child"
          :depth="depth + 1"
          :index="Number(idx)"
          :parent-array="node.children || []"
          :workspace-mode="workspaceMode"
          @update="$emit('update', $event)"
          @delete="$emit('delete', $event, node.children || [])"
          @add-child="$emit('add-child', $event)"
          @add-sibling="$emit('add-sibling', $event, node.children || [], idx)"
        />
        
        <!-- 添加子节点按钮 -->
        <ui-button
          v-if="canHaveChildren"
          size="tiny" 
          dashed 
          class="add-child-btn"
          @click="$emit('add-child', node)"
        >
          <template #icon><ui-icon :component="Plus" /></template>
          {{ t('components.outlineNode.addChild', { type: childTypeLabel }) }}
        </ui-button>
      </div>
    </transition>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, nextTick, h } from 'vue';
import { useI18n } from 'vue-i18n';
import {
  UiInput, UiButton, UiIcon, UiEllipsis, UiDropdown,
  UiFormItem, UiDynamicTags, UiInputNumber
} from '@/components/controls';
import SparkTag from '../share/SparkTag.vue';
import SparkSegment from '../share/SparkSegment.vue';
import type { DropdownOption } from '@/components/controls';
import { ArrowDown, Check, ChevronDown, ChevronRight, Copy, EllipsisVertical, Plus, SquarePen, Trash, X } from '@lucide/vue';
import type { OutlineChapter, OutlineScene } from '@/services/aiContracts';

type OutlineTension = OutlineScene['tension'] | 'Explosive';

type OutlineTreeNode = {
  id: string;
  name?: string;
  title: string;
  type: 'chapter' | 'scene';
  description: string;
  mood?: string;
  tension?: OutlineTension | null;
  characters?: string[];
  mapped_beats?: number[];
  emotional_target?: string;
  chapter?: number;
  children?: OutlineTreeNode[];
};

type EditableOutlineNode = OutlineTreeNode;

type ActionKey = 'add-child' | 'add-sibling' | 'delete';

const props = withDefaults(defineProps<{
  node: OutlineTreeNode;
  depth?: number;
  index?: number;
  parentArray: OutlineTreeNode[];
  workspaceMode?: 'script' | 'novel';
}>(), {
  depth: 0,
  index: 0,
  workspaceMode: 'script',
});

const emit = defineEmits<{
  (e: 'update', payload: OutlineTreeNode): void;
  (e: 'delete', id: string, parentArray: OutlineTreeNode[]): void;
  (e: 'add-child', node: OutlineTreeNode): void;
  (e: 'add-sibling', node: OutlineTreeNode, parentArray: OutlineTreeNode[], index: number): void;
}>();

const isExpanded = ref(true);
const isEditing = ref(false);
const editingNode = ref<EditableOutlineNode>(cloneNode(props.node));
const titleInput = ref<{ focus: () => void } | null>(null);

const editingMappedBeats = computed<string[]>({
  get: () => (editingNode.value.mapped_beats || []).map((item) => String(item)),
  set: (value) => {
    editingNode.value.mapped_beats = value
      .map((item) => Number(item))
      .filter((item) => !Number.isNaN(item));
  },
});

function cloneNode(node: OutlineTreeNode): EditableOutlineNode {
  const rawCopy = JSON.parse(JSON.stringify(node)) as OutlineTreeNode;
  return {
    ...rawCopy,
    mapped_beats: Array.isArray(rawCopy.mapped_beats) ? rawCopy.mapped_beats : [],
    characters: Array.isArray(rawCopy.characters) ? rawCopy.characters : [],
    children: Array.isArray(rawCopy.children) ? rawCopy.children : undefined,
  };
}

// 计算属性
const { t } = useI18n();

const hasChildren = computed(() => Array.isArray(props.node.children) && props.node.children.length > 0);
const canHaveChildren = computed(() => props.node.type === 'chapter');
const workspaceMode = computed(() => props.workspaceMode === 'novel' ? 'novel' : 'script');
const groupIndexLabel = computed(() => t(workspaceMode.value === 'novel' ? 'components.outlineNode.groupIndexNovel' : 'components.outlineNode.groupIndexScript'));
const groupNumberLabel = computed(() => t(workspaceMode.value === 'novel' ? 'components.outlineNode.groupNumberNovel' : 'components.outlineNode.groupNumberScript'));
const groupNumberPlaceholder = computed(() => t('components.outlineNode.groupNumberPlaceholder'));

const typeLabel = computed(() => {
  const labels: Record<OutlineTreeNode['type'], string> = {
    chapter: t(workspaceMode.value === 'novel' ? 'components.outlineNode.typeGroupNovel' : 'components.outlineNode.typeGroupScript'),
    scene: t(workspaceMode.value === 'novel' ? 'components.outlineNode.typeUnitNovel' : 'components.outlineNode.typeUnitScript'),
  };
  return labels[props.node.type] || '?';
});

const childTypeLabel = computed(() => {
  if (props.node.type === 'chapter') return t(workspaceMode.value === 'novel' ? 'components.outlineNode.typeUnitNovel' : 'components.outlineNode.typeUnitScript');
  return t('components.outlineNode.typeNode');
});

const tensionType = computed(() => {
  const types: Record<string, 'default' | 'success' | 'warning' | 'error'> = {
    low: 'success',
    Low: 'success',
    medium: 'warning',
    Medium: 'warning',
    high: 'error',
    High: 'error',
    Explosive: 'error',
  };
  return types[props.node.tension || ''] || 'default';
});

const tensionLabel = computed(() => {
  const labels: Record<string, string> = {
    low: t('components.outlineNode.tensionLow'),
    Low: t('components.outlineNode.tensionLow'),
    medium: t('components.outlineNode.tensionMedium'),
    Medium: t('components.outlineNode.tensionMedium'),
    high: t('components.outlineNode.tensionHigh'),
    High: t('components.outlineNode.tensionHigh'),
    Explosive: t('components.outlineNode.tensionExplosive'),
  };
  return labels[props.node.tension || ''] || '';
});

const actionOptions = computed<DropdownOption[]>(() => [
  { 
    label: t(workspaceMode.value === 'novel' ? 'components.outlineNode.addUnitNovel' : 'components.outlineNode.addUnitScript'),
    key: 'add-child', 
    icon: () => h(UiIcon, null, { default: () => h(Plus) }),
    disabled: !canHaveChildren.value
  },
  { 
    label: t('components.outlineNode.addAfter'), 
    key: 'add-sibling', 
    icon: () => h(UiIcon, null, { default: () => h(ArrowDown) })
  },
  { type: 'divider' },
  { 
    label: t('common.delete'), 
    key: 'delete', 
    icon: () => h(UiIcon, null, { default: () => h(Trash) })
  }
]);

// 方法
function toggleExpand() {
  if (hasChildren.value) {
    isExpanded.value = !isExpanded.value;
  }
}

function startEdit() {
  editingNode.value = cloneNode(props.node);
  isEditing.value = true;
  nextTick(() => {
    titleInput.value?.focus();
  });
}

function saveEdit() {
  emit('update', editingNode.value);
  isEditing.value = false;
}

function cancelEdit() {
  isEditing.value = false;
  editingNode.value = cloneNode(props.node);
}

function handleAction(key: string | number) {
  switch (key) {
    case 'add-child':
      emit('add-child', props.node);
      break;
    case 'add-sibling':
      emit('add-sibling', props.node, props.parentArray, props.index);
      break;
    case 'delete':
      emit('delete', props.node.id, props.parentArray);
      break;
  }
}
</script>

<style scoped>
.outline-node {
  margin-bottom: 4px;
}

.node-card {
  display: flex;
  align-items: flex-start;
  padding: 8px 12px;
  border-bottom: 1px solid var(--spark-border);
  cursor: pointer;
  transition: all 0.2s;
}

.node-card:hover {
  border-color: var(--spark-primary);
  background: linear-gradient(95deg,var(--soft),transparent);
}

.outline-node.editing .node-card {
  border-color: var(--spark-primary);
  background: var(--spark-bg);
}

/* 深度缩进 */
.outline-node.depth-1 { margin-left: 24px; }
.outline-node.depth-2 { margin-left: 48px; }
.outline-node.depth-3 { margin-left: 72px; }

/* 展开/折叠 */
.expand-toggle, .expand-placeholder {
  width: 20px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--spark-text-muted);
}

/* 类型标识 */
.node-type-badge {
  flex: none;
  margin-right: 12px;
  padding: 2px 7px;
  line-height: 1.5;
  font-size: 13px;
  white-space: nowrap;
  border-radius: 4px;
  color: var(--action-ink);
  background: linear-gradient(110deg, var(--wash), transparent);
}

/* 主内容区 */
.node-main {
  flex: 1;
  min-width: 0;
}

.node-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}

.node-title {
  overflow-wrap:anywhere;
  font-weight: 500;
  color: var(--spark-text);
}

.node-description {
  font-size: var(--spark-fs-sm);
  color: var(--spark-text-muted);
  line-height: 1.4;
}

.node-tags {
  display: flex;
  gap: 4px;
  margin-top: 6px;
  flex-wrap: wrap;
}

/* 编辑模式扩展字段 */
.edit-extras {
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px dashed var(--spark-border);
}

.edit-extras :deep(.ui-form-item) {
  margin-bottom: 8px;
}

/* 操作按钮 */
.node-actions {
  display: flex;
  gap: 4px;
  opacity: .68;
  transition: opacity 0.2s;
  flex-shrink: 0;
  margin-left: 8px;
}

.node-card:hover .node-actions,
.node-card:focus-within .node-actions,
.outline-node.editing .node-actions {
  opacity: 1;
}

/* 子节点容器 */
.node-children {
  margin-top: 4px;
  padding-left: 20px;
  border-left: 2px solid var(--spark-border);
  margin-left: 10px;
}

.add-child-btn {
  margin: 8px 0 8px 24px;
}

/* 展开动画：仅 opacity（GPU 合成属性），不触发 reflow */
.expand-enter-active,
.expand-leave-active {
  transition: opacity 0.2s ease;
}

.expand-enter-from,
.expand-leave-to {
  opacity: 0;
}

</style>
