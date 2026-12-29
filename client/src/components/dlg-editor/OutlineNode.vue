<template>
  <div
    class="outline-node"
    :class="[`type-${node.type}`, `depth-${depth}`, { expanded: isExpanded, editing: isEditing }]"
  >
    <!-- 节点卡片 -->
    <div ref="card" class="node-card" :class="{matched:focusPath?.at(-1)===node.id}" @click="toggleExpand">
      <!-- 展开/折叠指示器 -->
      <button type="button" class="expand-toggle" v-if="hasChildren" :aria-expanded="isExpanded"
        :aria-label="t('components.outlineEditor.fold',{name:node.title,n:node.children?.length})" @click.stop="toggleExpand">
        <ui-icon :component="isExpanded ? ChevronDown : ChevronRight" />
      </button>
      <div class="expand-placeholder" v-else></div>
      <!-- 节点类型标识 -->
      <div class="node-type-badge" :class="node.type">
        {{ node.type==='chapter' ? groupIndexLabel+' '+(index+1) : typeLabel }}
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
          <small v-if="hasChildren && !isExpanded">· {{ node.children?.length }}</small>

          <!-- 节拍映射标识 -->
          <SparkTag v-if="!isEditing && beatLabels(node).length" type="info" size="tiny">{{ t('components.outlineNode.linkedBeats') }}: {{ beatLabels(node).join(', ') }}</SparkTag>

          <small v-if="!isEditing && node.tension" class="tension-indicator">
            <svg width="23" height="13" viewBox="0 0 23 13" aria-hidden="true">
              <path fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"
                :d="'M1 11 Q6 11 9 '+(11-rise)+' T16 7 Q18 10 22 9'"/>
            </svg>{{ t('components.outlineNode.tension') }} · {{ tensionLabel }}
          </small>
          <small v-if="!isEditing && node.emotional_target">{{ t('components.outlineNode.emotionalTarget') }} · {{ node.emotional_target }}</small>
        </div>
        <div class="node-description" v-if="!isEditing && node.description">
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
        <template v-if="isEditing && node.type==='scene'">
          <details class="edit-extras">
            <summary>{{ t('components.outlineNode.dramaticArc') }}</summary>
            <label v-for="key in storyFields" :key="key">
              {{ t('components.outlineNode.'+key) }}
              <ui-input v-model:value="editingNode[key]" />
            </label>
          </details>
          <details class="edit-extras">
            <summary>{{ t('components.outlineNode.rhythm') }}</summary>
            <ui-form-item :label="t('components.outlineNode.linkedBeats')" label-placement="left" size="small">
              <ui-dynamic-tags v-model:value="editingMappedBeats" />            </ui-form-item>            <ui-form-item :label="t('components.outlineNode.emotionalTarget')" label-placement="left" size="small">              <ui-input v-model:value="editingNode.emotional_target" :placeholder="t('components.outlineNode.emotionalTargetPlaceholder')" />            </ui-form-item>            <ui-form-item :label="t('components.outlineNode.mood')" label-placement="left" size="small">              <ui-input v-model:value="editingNode.mood" :placeholder="t('components.outlineNode.moodPlaceholder')" />            </ui-form-item>            <ui-form-item :label="t('components.outlineNode.tension')" label-placement="left" size="small">                <SparkSegment                :model-value="editingNode.tension ?? ''"                :options="[{value:'Low',label:t('components.outlineNode.tensionLow')},{value:'Medium',label:t('components.outlineNode.tensionMedium')},{value:'High',label:t('components.outlineNode.tensionHigh')},{value:'Explosive',label:t('components.outlineNode.tensionExplosive')}]"                size="small"                @update:model-value="v => editingNode.tension = v as OutlineTension"              />            </ui-form-item>            <ui-form-item :label="t('components.outlineNode.characters')" label-placement="left" size="small">              <ui-dynamic-tags v-model:value="editingNode.characters" />            </ui-form-item>
          </details>
        </template>
        <!-- 标签展示 -->
        <div class="node-tags" v-if="!isEditing && (node.mood || node.characters?.length)">
          <SparkTag v-if="node.mood" size="tiny" type="info">{{ node.mood }}</SparkTag>
          <button v-for="chr in node.characters" :key="chr" type="button" class="cast-link"
            :aria-label="t('components.outlineNode.follow',{name:chr})" @click="emit('follow',chr)">{{ chr }}</button>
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
      <div v-if="mountedChildren && hasChildren" v-show="isExpanded" class="node-children">
        <OutlineNode
          v-for="(child, idx) in node.children"
          :key="child.id"
          :node="child"
          :compact="compact"
          :focus-path="focusPath"
          :depth="depth + 1"
          :index="Number(idx)"
          :parent-array="node.children || []"
          :workspace-mode="workspaceMode"
          @update="$emit('update', $event)"
          @follow="emit('follow',$event)"
          @trial="emit('trial',$event)"
          @move="(id,delta)=>emit('move',id,delta)"
          @delete="forwardDelete"
          @add-child="$emit('add-child', $event)"
          @add-sibling="forwardSibling"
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

<script lang="ts">
export const storyFields=['objective','conflict','turn'] as const;
</script>

<script setup lang="ts">
import { outlineBeats } from "@/utils/markupSerializer";
import { ref, computed, nextTick, h, watch,inject,onBeforeUnmount } from 'vue';
import { useI18n } from 'vue-i18n';
import {
  UiInput, UiButton, UiIcon, UiEllipsis, UiDropdown,
  UiFormItem, UiDynamicTags
} from '@/components/controls';
import SparkTag from '../share/SparkTag.vue';
import SparkSegment from '../share/SparkSegment.vue';
import type { DropdownOption } from '@/components/controls';
import { ArrowDown, Check, ChevronDown, ChevronRight, Copy, EllipsisVertical, Plus, SquarePen, Trash, X } from '@lucide/vue';
import type { OutlineScene } from '@/services/aiContracts';

type OutlineTension = OutlineScene['tension'];


type OutlineTreeNode = Partial<Pick<OutlineScene,typeof storyFields[number]>> & {
  id: string;
  name?: string;
  title: string;
  type: 'chapter' | 'scene';
  description: string;
  mood?: string;
  tension?: OutlineTension | null;
  characters?: string[];
  beat_refs?: string[];
  mapped_beats?: number[];
  emotional_target?: string;
  chapter?: number;
  children?: OutlineTreeNode[];
};

type EditableOutlineNode = OutlineTreeNode;

type ActionKey = 'add-child' | 'add-sibling' | 'delete';

const props = withDefaults(defineProps<{
  node: OutlineTreeNode;
  compact?:boolean;
  focusPath?:string[];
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
  (e:'follow',name:string):void;
  (e:'trial',id:string):void;
  (e:'move',id:string,delta:number):void;
  (e: 'update', payload: OutlineTreeNode): void;
  (e: 'delete', id: string, parentArray: OutlineTreeNode[]): void;
  (e: 'add-child', node: OutlineTreeNode): void;
  (e: 'add-sibling', node: OutlineTreeNode, parentArray: OutlineTreeNode[], index: number): void;
}>();

const card=ref<HTMLElement>();
const isExpanded=ref(!props.compact);
const mountedChildren=ref(isExpanded.value);
watch(isExpanded,open=>{if (open) mountedChildren.value=true;},{flush:'sync'});
watch(()=>props.focusPath,path=>{
  if (!path || path[props.depth]!==props.node.id) return;
  if (path.length>props.depth+1) isExpanded.value=true;
  else nextTick(()=>card.value?.scrollIntoView?.({block:'nearest'}));
},{immediate:true});
const draft=ref<EditableOutlineNode>();
const isEditing=computed(()=>!!draft.value);
const editing=inject<Set<string>>('outlineEditing');
watch(isEditing,open=>{
  if (open) editing?.add(props.node.id);
  else editing?.delete(props.node.id);
},{flush:'sync'});
onBeforeUnmount(()=>editing?.delete(props.node.id));
const editingNode=computed(()=>draft.value??props.node);
const titleInput = ref<{ focus: () => void } | null>(null);

function beatLabels(node:OutlineTreeNode) {
  return node.beat_refs?.length ? [...node.beat_refs] : (node.mapped_beats??[]).map(String);
}
const editingMappedBeats = computed<string[]>({
  get: () => beatLabels(editingNode.value),
  set: value => Object.assign(editingNode.value,outlineBeats(value.join(', '))),
});

function cloneNode(node: OutlineTreeNode): EditableOutlineNode {
  // 父节点编辑期间允许修改子节点，提交只带自身字段，避免覆盖新子树。
  const {children:_,...fields}=node;
  return {
    ...fields,
    mapped_beats: [...node.mapped_beats??[]],
    characters: [...node.characters??[]],
  };
}

// 计算属性
const { t } = useI18n();

const hasChildren = computed(() => Array.isArray(props.node.children) && props.node.children.length > 0);
const canHaveChildren = computed(() => props.node.type === 'chapter');
const workspaceMode = computed(() => props.workspaceMode === 'novel' ? 'novel' : 'script');
const groupIndexLabel = computed(() => t(workspaceMode.value === 'novel' ? 'components.outlineNode.groupIndexNovel' : 'components.outlineNode.groupIndexScript'));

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

const rise=computed(()=>({low:2,medium:5,high:8,explosive:10} as Record<string,number>)[props.node.tension?.toLowerCase()??'']??5);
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
  ...(props.node.type==='scene' && props.node.description?.trim()
    ? [{label:t('worldTrial.outline'),key:'trial'}] : []),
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
  { label:t('components.outlineNode.earlier'),key:'earlier',disabled:props.index===0 },
  { label:t('components.outlineNode.later'),key:'later',disabled:props.index>=props.parentArray.length-1 },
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
  draft.value = cloneNode(props.node);
  nextTick(() => {
    titleInput.value?.focus();
  });
}

function saveEdit() {
  if (draft.value) emit('update',draft.value);
  draft.value=undefined;
}

function cancelEdit() {
  draft.value=undefined;
}

function forwardDelete(id:string,parent:OutlineTreeNode[]) {emit('delete',id,parent);}
function forwardSibling(node:OutlineTreeNode,parent:OutlineTreeNode[],index:number) {
  emit('add-sibling',node,parent,index);
}

function handleAction(key: string | number) {
  switch (key) {
    case 'trial':
      emit('trial',props.node.id);
      break;
    case 'earlier':
    case 'later':
      emit('move',props.node.id,key==='earlier'?-1:1);
      break;
    case 'add-child':
      isExpanded.value=true;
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

.outline-node.editing > .node-card {
  border-color: var(--spark-primary);
  background: var(--spark-bg);
}

.node-card.matched {background:linear-gradient(100deg,var(--spark-revision-wash),transparent);border-color:var(--action-ink)}
.expand-toggle {cursor:pointer;background:none;border:0;padding:0;min-height:30px}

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

.tension-indicator {display:inline-flex;align-items:center;gap:5px;color:var(--action-ink);font-size:12px}
.node-header small {overflow-wrap:anywhere}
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

.cast-link {
  background:none; border:none; color:var(--action-ink); font:inherit; font-size:var(--spark-fs-sm);
  cursor:pointer; padding:4px 6px; text-decoration:underline dotted; text-underline-offset:4px;
  border-radius:5px; overflow-wrap:anywhere; transition:background .16s;
}
.cast-link:hover,.cast-link:focus-visible { background:var(--spark-revision-wash) }
.node-tags {
  display: flex;
  gap: 4px;
  margin-top: 6px;
  flex-wrap: wrap;
}

/* 编辑模式扩展字段 */
.edit-extras summary { cursor:pointer; padding:6px 0; color:var(--spark-primary); }
.edit-extras label { display:grid; gap:5px; margin:10px 0; font-size:.92em; }
.edit-extras[open] summary { margin-bottom:8px }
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
  padding-left: clamp(3px,1vw,14px);
  border-left: 2px solid var(--spark-border);
  margin-left: 5px;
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
@container outline (max-width:540px) {
  .node-card {display:grid;grid-template-columns:36px minmax(0,1fr) auto;align-items:center;padding:4px 0 10px}
  .expand-toggle {width:36px;min-height:38px}
  .node-type-badge {justify-self:start;max-width:100%;white-space:normal;margin:0}
  .node-actions {grid-area:1 / 3;opacity:1}
  .node-actions :deep(button) {min-width:36px;min-height:36px}
  .node-main {grid-column:1 / -1;padding:0 6px}
  .node-description {line-height:1.7}
  .node-children {padding-left:8px}
  .add-child-btn {margin-left:6px}
}
@media (prefers-reduced-motion:reduce) {
  .expand-enter-active,.expand-leave-active,.node-card,.node-actions {transition:none}
}

</style>
