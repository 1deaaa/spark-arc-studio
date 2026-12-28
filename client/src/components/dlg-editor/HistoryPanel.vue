<template>
  <div class="history-panel" :class="{ 'idea-history': type === 'muse' }">
    <div v-if="showHeader" class="history-header">
      <h3>
        <ui-icon :component="Clock" />
        {{ title }}
        <ui-badge v-if="type === 'muse' && unreadCount > 0" :value="unreadCount" :max="99" />
      </h3>
      <ui-button size="tiny" quaternary @click="() => refresh()" :loading="loading">
        <ui-icon :component="RefreshCw" />
      </ui-button>
    </div>

    <!-- 灵感过滤器：三档（全部 / 当前项目 / 草稿），桌面端与移动端均可见 -->
    <div
      v-if="type === 'muse'"
      class="history-filter"
      role="tablist"
      :aria-label="t('views.world.history.filterAriaLabel')"
    >
      <button
        v-for="option in scopeOptions"
        :key="option.value"
        type="button"
        role="tab"
        class="filter-chip"
        :class="{ active: currentScope === option.value, disabled: option.disabled }"
        :aria-selected="currentScope === option.value"
        :disabled="option.disabled"
        :title="option.tooltip"
        @click="setScope(option.value)"
      >
        <ui-icon :component="option.icon" />
        <span class="chip-label">{{ option.label }}</span>
        <span v-if="typeof option.count === 'number'" class="chip-count">{{ option.count }}</span>
      </button>
    </div>

    <div class="history-content">
      <ui-empty v-if="!loading && history.length === 0" :description="emptyDescription" size="small" />

      <ui-spin v-else-if="loading" size="small" />

      <div v-else class="history-list">
        <div
          v-for="item in history"
          :key="item.id"
          class="history-item"
          :class="{
            'unread': type === 'muse' && isMcpUnread(item),
            'bound-current': type === 'muse' && isBoundToCurrent(item),
          }"
          @click="handleSelect(item)"
        >
          <div class="item-header">
            <!-- 未读标记（仅 MCP 未读灵感） -->
            <svg
              v-if="type === 'muse' && isMcpUnread(item)"
              class="unread-star"
              viewBox="0 0 16 16"
              aria-hidden="true"
              focusable="false"
            >
              <polygon points="8,0 9.6,5.6 16,8 9.6,10.4 8,16 6.4,10.4 0,8 6.4,5.6" />
            </svg>

            <!-- 项目绑定状态徽标 -->
            <span
              v-if="type === 'muse'"
              class="link-badge"
              :class="`badge-${getProjectLinkBadge(item).variant}`"
              :title="getProjectLinkBadge(item).tooltip"
            >
              <ui-icon :component="getProjectLinkBadge(item).icon" :size="12" />
              <span class="badge-label">{{ getProjectLinkBadge(item).label }}</span>
            </span>

            <!-- 标题 -->
            <button class="item-title" type="button" :title="getItemTitle(item)">{{ getItemTitle(item) }}</button>

            <!-- 右侧：时间 + 操作按钮 -->
            <div class="item-meta" @click.stop>
              <span class="item-time">{{ formatTime(item.timestamp) }}</span>
              <ui-button
                v-if="type === 'outline'"
                size="tiny"
                type="primary"
                @click.stop="handleSelect(item)"
              >
                {{ t('components.outlineEditor.compare') }}
              </ui-button>
              <!-- 绑定/解绑按钮：仅在有当前项目上下文时可见 -->
              <ui-tooltip
                v-if="type === 'muse' && currentProject"
                trigger="hover"
                :show-arrow="false"
                placement="top"
              >
                <template #trigger>
                  <ui-button
                    size="tiny"
                    quaternary
                    :type="isBoundToCurrent(item) ? 'warning' : 'primary'"
                    :loading="bindingId === item.id"
                    @click.stop="toggleBind(item)"
                  >
                    <ui-icon :component="isBoundToCurrent(item) ? PinOff : Pin" />
                  </ui-button>
                </template>
                {{ isBoundToCurrent(item)
                  ? t('views.world.history.unbindTooltip', { project: currentProject })
                  : t('views.world.history.bindTooltip', { project: currentProject }) }}
              </ui-tooltip>
              <ui-button
                size="tiny"
                quaternary
                type="error"
                :aria-label="t('common.delete')" @click.stop="handleDelete(item)"
              >
                <ui-icon :component="Trash" />
              </ui-button>
            </div>
          </div>

          <!-- 标签展示 -->
          <div v-if="type === 'muse' && hasAnyTags(item)" class="item-tags">
            <ui-tag v-for="tag in getDisplayTags(item)" :key="tag" size="tiny" :bordered="false">{{ tag }}</ui-tag>
          </div>

          <div class="item-preview">
            {{ getItemPreview(item) }}
          </div>
        </div>
      </div>
    </div>
    <OutlineHistoryReview v-if="review && prepareOutline && currentProject" :key="currentProject"
    :id="review.id" :project="currentProject" :title="review.title" :markup="review.markup" :prepare="prepareOutline"
    @close="review=null" @restored="restored"/>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, computed, watch,defineAsyncComponent,type PropType } from 'vue';
import { UiButton, UiIcon, UiEmpty, UiSpin, UiTag, UiBadge, UiTooltip, useMessage } from '@/components/controls';
import { Clock, FileEdit, Layers, Link2, Pin, PinOff, RefreshCw, Trash } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import {
  getInspirations, deleteInspiration, markInspirationRead,
  bindInspiration, unbindInspiration,
  getOutlineHistory, deleteOutlineHistory
} from '../../services/api';
import { useProjectStore } from '../stores/projectStore';
import bus from '../../eventBus';
import type {
  InspirationBindChangedPayload,
  InspirationEntry,
  InspirationScope,
  OutlineHistoryEntry,OutlineData,
} from '../../services/aiContracts';

type HistoryItem = InspirationEntry | OutlineHistoryEntry;
type FilterScope = InspirationScope;

const OutlineHistoryReview=defineAsyncComponent(()=>import('./OutlineHistoryReview.vue'));
const review=ref<{id:number;title:string;markup:string}|null>(null);
const props = defineProps({
  prepareOutline:Function as PropType<()=>boolean|Promise<boolean>>,
  type: {
    type: String,
    required: true,
    validator: (v: string) => ['muse', 'outline'].includes(v)
  },
  showHeader: {
    type: Boolean,
    default: true
  }
});

const emit = defineEmits(['select', 'restore', 'unread-change']);

const projectStore = useProjectStore();
const message = useMessage();
const { t } = useI18n();

const loading = ref(false);
const history = ref<HistoryItem[]>([]);
const unreadCount = ref(0);
// 筛选范围由项目状态统一托管，响应式切换重挂载组件时仍能保留用户选择。
const currentScope = computed<FilterScope>({
  get: () => projectStore.inspirationHistoryScope,
  set: (scope) => {
    projectStore.inspirationHistoryScope = scope;
  },
});
// 正在进行绑定/解绑操作的灵感 id，用于在按钮上显示 loading
const bindingId = ref<string | null>(null);

const title = computed(() => props.type === 'muse'
  ? t('views.world.common.history')
  : t('views.structure.mobile.history'));

const currentProject = computed(() => projectStore.currentProject || '');

// 当用户未选中任何项目时，“当前项目”过滤项不可用
const scopeOptions = computed(() => {
  const projectName = currentProject.value;
  return [
    {
      value: 'project' as FilterScope,
      label: projectName
        ? t('views.world.history.currentProject')
        : t('views.world.history.currentProjectUnavailable'),
      icon: Pin,
      count: undefined as number | undefined,
      disabled: !projectName,
      tooltip: projectName
        ? t('views.world.history.currentProjectTooltip', { project: projectName })
        : t('views.world.history.selectProjectTooltip'),
    },
    {
      value: 'drafts' as FilterScope,
      label: t('views.world.history.drafts'),
      icon: FileEdit,
      count: undefined as number | undefined,
      disabled: false,
      tooltip: t('views.world.history.draftsTooltip'),
    },
    {
      value: 'all' as FilterScope,
      label: t('views.world.history.all'),
      icon: Layers,
      count: undefined as number | undefined,
      disabled: false,
      tooltip: t('views.world.history.allTooltip'),
    },
  ];
});

const emptyDescription = computed(() => {
  if (props.type !== 'muse') return t('views.world.history.emptyOutline');
  if (currentScope.value === 'project') {
    return currentProject.value
      ? t('views.world.history.emptyProject', { project: currentProject.value })
      : t('views.world.history.selectProject');
  }
  if (currentScope.value === 'drafts') return t('views.world.history.emptyDrafts');
  return t('views.world.history.emptyAll');
});

// 加载历史
// @param silent - 静默模式：不显示 loading 状态，用于局部更新后的同步
let outlineRequest=0;
async function refresh(silent: boolean = false) {
  const ticket=props.type==='outline'?++outlineRequest:0;
  if (!silent) loading.value = true;
  try {
    let data: HistoryItem[] = [];
    if (props.type === 'muse') {
      // 灵感是用户级别的。过滤范围由 currentScope 控制：
      // - all：全部，保持原行为
      // - project：仅返回绑定到当前项目的条目
      // - drafts：仅返回草稿
      const scope = currentScope.value;
      const project = projectStore.currentProject || null;
      // 当前项目过滤但却没有项目上下文时，防御性回退到草稿。
      const effectiveScope: FilterScope = scope === 'project' && !project ? 'drafts' : scope;
      if (effectiveScope !== scope) {
        currentScope.value = effectiveScope;
      }
      const result = await getInspirations({
        scope: effectiveScope,
        project: effectiveScope === 'project' ? project : null,
      });
      data = result.inspirations;
      unreadCount.value = result.unreadCount;
      emit('unread-change', unreadCount.value);
    } else {
      if (!projectStore.currentProject) return;
      data = await getOutlineHistory(projectStore.currentProject);
      if (ticket!==outlineRequest) return;
    }
    history.value = data;
  } catch (e: unknown) {
    console.error(`[HistoryPanel] Failed to load ${props.type} history:`, e);
    const errorMessage = e instanceof Error ? e.message : String(e || t('common.unknownError'));
    message.error(t('views.world.history.loadFailed', { error: errorMessage }));
  } finally {
    if (!silent && (!ticket || ticket===outlineRequest)) loading.value = false;
  }
}

function setScope(scope: FilterScope) {
  if (currentScope.value === scope) return;
  if (scope === 'project' && !projectStore.currentProject) return;
  currentScope.value = scope;
  refresh();
}

// 格式化时间 - 显示日时分
function formatTime(isoString) {
  if (!isoString) return '';
  const date = new Date(isoString);
  const now = new Date();
  const diff = now.getTime() - date.getTime();
  
  // 1小时内显示相对时间
  if (diff < 3600000) {
    if (diff < 60000) return t('views.world.history.justNow');
    return t('views.world.history.minutesAgo', { count: Math.floor(diff / 60000) });
  }
  
  // 超过1小时显示日时分
  const month = date.getMonth() + 1;
  const day = date.getDate();
  const hours = date.getHours().toString().padStart(2, '0');
  const minutes = date.getMinutes().toString().padStart(2, '0');
  
  // 如果是今天，只显示时分
  if (date.toDateString() === now.toDateString()) {
    return `${hours}:${minutes}`;
  }
  
  return `${month}/${day} ${hours}:${minutes}`;
}

// 获取条目标题
function getItemTitle(item) {
  if (props.type === 'muse') {
    // 新格式使用 source 的前30个字符作为标题
    return item.source?.slice(0, 30) || t('views.world.history.untitled');
  }
  return item.title || item.outline?.title || t('views.world.history.outline');
}

// 获取预览内容
function getItemPreview(item) {
  if (props.type === 'muse') {
    // 新格式: content 是扩展后的内容
    return item.content?.slice(0, 100) || t('views.world.history.pendingExpansion');
  }
  return item.outline?.summary || t('views.world.history.nodeCount', { count: item.nodeCount || 0 });
}

// 检查是否有任何标签
function hasAnyTags(item) {
  if (!item.tags) return false;
  const { styles, genres, tones, worldviews } = item.tags;
  return (styles?.length > 0) || (genres?.length > 0) || (tones?.length > 0) || (worldviews?.length > 0);
}

// 获取用于显示的标签（最多显示4个）
function getDisplayTags(item) {
  if (!item.tags) return [];
  const allTags = [
    ...(item.tags.styles || []),
    ...(item.tags.genres || []),
    ...(item.tags.tones || []),
    ...(item.tags.worldviews || [])
  ];
  return allTags.slice(0, 4);
}

// 是否已绑定到当前项目
function isBoundToCurrent(item: HistoryItem): boolean {
  const links = (item as InspirationEntry).project_links;
  if (!Array.isArray(links) || links.length === 0) return false;
  return !!projectStore.currentProject && links.includes(projectStore.currentProject);
}

// 为单条灵感计算项目绑定徽标：草稿 / 当前项目 / 其他项目
function getProjectLinkBadge(item: HistoryItem) {
  const links = (item as InspirationEntry).project_links;
  const list = Array.isArray(links) ? links : [];
  if (list.length === 0) {
    return {
      variant: 'draft' as const,
      icon: FileEdit,
      label: t('views.world.history.draftBadge'),
      tooltip: t('views.world.history.draftBadgeTooltip'),
    };
  }
  if (projectStore.currentProject && list.includes(projectStore.currentProject)) {
    return {
      variant: 'bound' as const,
      icon: Pin,
      label: t('views.world.history.currentProjectBadge'),
      tooltip: list.length === 1
        ? t('views.world.history.currentProjectBadgeTooltip', { project: list[0] })
        : t('views.world.history.multipleProjectsBadgeTooltip', {
            count: list.length,
            projects: list.join('、'),
          }),
    };
  }
  return {
    variant: 'other' as const,
    icon: Link2,
    label: list.length === 1
      ? list[0]
      : t('views.world.history.otherProjectsBadge', { count: list.length }),
    tooltip: t('views.world.history.otherProjectsBadgeTooltip', { projects: list.join('、') }),
  };
}

async function toggleBind(item: HistoryItem) {
  const inspiration = item as InspirationEntry;
  const projectName = projectStore.currentProject;
  if (!projectName) return;
  if (bindingId.value) return;
  bindingId.value = inspiration.id;
  try {
    if (isBoundToCurrent(inspiration)) {
      await unbindInspiration(inspiration.id, projectName);
      inspiration.project_links = (inspiration.project_links || []).filter(
        (name: string) => name !== projectName
      );
      message.success(t('views.world.history.unbound', { project: projectName }));
      // 通知其他组件绑定状态变化
      bus.emit('inspiration-bind-changed', {
        boundId: null,
        unboundIds: [inspiration.id],
        projectName,
      });
    } else {
      // 设为项目当前灵感，同时移除该项目对旧灵感的引用。
      const result = await bindInspiration(inspiration.id, projectName);
      const unboundIds = (result as any)?.unbound_ids || [];
      
      // 局部更新：更新当前条目的 project_links
      const links = Array.isArray(inspiration.project_links) ? [...inspiration.project_links] : [];
      if (!links.includes(projectName)) links.push(projectName);
      inspiration.project_links = links;
      
      // 局部更新：更新被解绑的旧灵感的 project_links
      if (unboundIds.length > 0) {
        for (const unboundId of unboundIds) {
          const unboundItem = history.value.find(h => h.id === unboundId) as InspirationEntry | undefined;
          if (unboundItem) {
            unboundItem.project_links = (unboundItem.project_links || []).filter(
              (name: string) => name !== projectName
            );
          }
        }
      }
      
      message.success(t('views.world.history.bound', { project: projectName }));
      // 通知其他组件绑定状态变化
      bus.emit('inspiration-bind-changed', {
        boundId: inspiration.id,
        unboundIds,
        projectName,
        entry: inspiration,
      });
    }
    // 在"当前项目"或"草稿"过滤下，绑定状态变化后需要检查可见性
    // 如果当前条目不再符合过滤条件，才需要静默刷新
    if (currentScope.value === 'project' && !isBoundToCurrent(inspiration)) {
      await refresh(true);
    } else if (currentScope.value === 'drafts' && inspiration.project_links && inspiration.project_links.length > 0) {
      await refresh(true);
    }
  } catch (e: unknown) {
    const errorMessage = e instanceof Error ? e.message : String(e || t('common.unknownError'));
    message.error(isBoundToCurrent(inspiration)
      ? t('views.world.history.unbindFailed', { error: errorMessage })
      : t('views.world.history.bindFailed', { error: errorMessage }));
  } finally {
    bindingId.value = null;
  }
}

// 选择条目
async function handleSelect(item) {
  if (props.type==='outline') {
    if (props.prepareOutline && Number.isSafeInteger(item.id)) {
      review.value={id:item.id,markup:item.markup??'',title:getItemTitle(item)};
    }
    return;
  }
  // 如果是未读的灵感，标记为已读
  if (props.type === 'muse' && isMcpUnread(item)) {
    try {
      await markInspirationRead(item.id);
      item.status = 'read';
      unreadCount.value = Math.max(0, unreadCount.value - 1);
      emit('unread-change', unreadCount.value);
    } catch (e) {
      console.error('Failed to mark as read:', e);
    }
  }
  emit('select', item);
}

function restored(outline:OutlineData) {
  review.value=null;
  emit('restore',outline);
  message.success(t('views.world.history.outlineRestored'));
  void refresh();
}

// 删除条目
async function handleDelete(item) {
  try {
    if (props.type === 'muse') {
      await deleteInspiration(item.id);
      // 如果删除的是未读项，更新未读数
      if (isMcpUnread(item)) {
        unreadCount.value = Math.max(0, unreadCount.value - 1);
        emit('unread-change', unreadCount.value);
      }
    } else {
      if (!window.confirm(t('components.outlineEditor.removeEntry'))) return;
      const project=projectStore.currentProject;
      const ticket=outlineRequest;
      await deleteOutlineHistory(project, item.id);
      if (project!==projectStore.currentProject || ticket!==outlineRequest) return;
    }
    history.value = history.value.filter(h => h.id !== item.id);
    message.success(t('views.world.history.deleted'));
  } catch (e: unknown) {
    const errorMessage = e instanceof Error ? e.message : String(e || t('common.unknownError'));
    message.error(t('views.world.history.deleteFailed', { error: errorMessage }));
  }
}

function isMcpUnread(item) {
  return item?.origin === 'mcp' && item?.status === 'unread';
}

onMounted(() => {
  refresh();
  // 监听外部绑定状态变化事件，局部更新
  bus.on('inspiration-bind-changed', handleExternalBindChange);
});

onBeforeUnmount(() => {
  bus.off('inspiration-bind-changed', handleExternalBindChange);
});

// 处理外部触发的绑定状态变化（如 useWorldLogic 中的自动绑定）
function handleExternalBindChange(payload: unknown) {
  if (props.type !== 'muse') return;
  const data = payload as InspirationBindChangedPayload;
  if (!data?.projectName) return;
  
  const projectName = data.projectName;
  const boundId = data.boundId;
  const unboundIds = data.unboundIds || [];
  
  // 局部更新：更新被绑定的条目
  if (boundId) {
    const boundItem = history.value.find(h => h.id === boundId) as InspirationEntry | undefined;
    if (boundItem) {
      const links = Array.isArray(boundItem.project_links) ? [...boundItem.project_links] : [];
      if (!links.includes(projectName)) links.push(projectName);
      boundItem.project_links = links;
    }
  }
  
  // 局部更新：更新被解绑的条目
  for (const unboundId of unboundIds) {
    const unboundItem = history.value.find(h => h.id === unboundId) as InspirationEntry | undefined;
    if (unboundItem) {
      unboundItem.project_links = (unboundItem.project_links || []).filter(
        (name: string) => name !== projectName
      );
    }
  }
  
  // 检查是否需要全量刷新（当前过滤条件下条目可见性可能变化）
  if (currentScope.value === 'project' || currentScope.value === 'drafts') {
    // 延迟静默刷新，避免频繁请求且不触发 loading 闪烁
    setTimeout(() => refresh(true), 100);
  }
}

// 项目切换时筛选范围由 projectStore 统一重置；这里只负责刷新数据。
watch(() => projectStore.currentProject, () => {
  if (props.type==='outline') {review.value=null;history.value=[];}
  refresh();
});

// 暴露刷新方法
defineExpose({ refresh });
</script>

<style scoped>
.history-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--spark-panel-bg);
  border-radius: 8px;
  overflow: hidden;
}

.history-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  border-bottom: 1px solid var(--spark-border);
}

.history-header h3 {
  margin: 0;
  font-size: var(--spark-fs-sm);
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 6px;
  color: var(--spark-text);
}

.history-content {
  flex: 1;
  overflow-y: auto;
  padding: 6px;
}

.history-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.history-item {
  padding: 8px 10px;
  background: var(--spark-bg);
  border: 1px solid var(--spark-border);
  border-left: 3px solid transparent;
  border-radius: 6px;
  cursor: pointer;
  transition: background 0.2s, border-color 0.2s;
}

.history-item:hover {
  border-color: var(--spark-primary);
  background: var(--spark-hover);
}

.item-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 2px;
}

.item-title {
  font-weight: 600;
  font-size: var(--spark-fs-xs);
  color: var(--spark-text);
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  text-align:start;
}

.item-title:hover {
  color: var(--spark-primary);
}

.title-input {
  flex: 1;
  min-width: 0;
}

.item-meta {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}

.item-time {
  font-size: var(--spark-fs-3xs);
  color: var(--spark-text-muted);
  white-space: nowrap;
}

.item-preview {
  display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; overflow-wrap:anywhere;
  font-size: var(--spark-fs-2xs);
  color: var(--spark-text-muted);
  line-height: 1.3;
}

/* 未读样式 */
.history-item.unread {
  border-left: 3px solid var(--spark-primary);
  background: rgba(var(--spark-primary-rgb, 255,170,64), 0.05);
}

.unread-star {
  width: 12px;
  height: 12px;
  fill: var(--spark-primary);
  flex-shrink: 0;
  margin-right: 6px;
}

.item-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-bottom: 4px;
}

/* 过滤器栏：与 history-content 同级，在 flex column 中作为固定头部，滚动发生在下方 history-content 内 */
.idea-history.history-panel { background:none;border-radius:0; }
.idea-history .history-content {min-height:0;padding:0;scrollbar-gutter:stable;}
.idea-history .history-list {gap:0;}
.idea-history .history-item {border:0;border-radius:0;border-bottom:1px solid var(--spark-border);padding:14px 5px;}
.idea-history .history-item:is(:hover,:focus-within,.unread) {background:linear-gradient(100deg,var(--soft),transparent);}
.idea-history .item-header {display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 8px;}
.idea-history .item-title {font-size:16px;font-weight:500;color:var(--ink);grid-column:1/-1;grid-row:2;line-height:1.55;}
.idea-history .item-meta {grid-column:2;grid-row:1;gap:2px;}
.idea-history .item-time {font-size:12px;}
.idea-history .link-badge {background:transparent; padding:0; font-weight:400; font-size:13px;grid-row:1;grid-column:1;max-width:100%;}
.idea-history .unread-star {grid-area:1/1;}
.idea-history .unread .link-badge {padding-left:18px;}
.idea-history .item-preview {font-size:14px;line-height:1.7;}
.idea-history .item-tags :deep(.ui-tag) {font-size:12px;border-radius:4px; padding:2px 5px}
.history-filter {
  display:flex; flex-wrap:wrap; gap:4px;
  border-bottom:1px solid var(--rule); padding-bottom:8px;
}
.filter-chip {
  display:inline-flex;align-items:center;justify-content:center;
  gap:5px;flex:auto; padding:7px 4px;
  font-size:14px;color:var(--spark-text-muted);
  border-bottom:1px solid transparent;
}
.filter-chip:is(:hover,.active) {color:var(--action-ink);}
.filter-chip.active {border-color:currentColor;background:linear-gradient(0deg,var(--soft),transparent);}
.filter-chip.disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.filter-chip .chip-label {
  font-weight: 400;
}

.filter-chip .chip-count {
  font-size: 11px;
  padding: 0 5px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.18);
}

.filter-chip:not(.active) .chip-count {
  background: rgba(var(--spark-primary-rgb), 0.12);
  color: var(--spark-primary);
}

/* 项目绑定徽标 */
.link-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  line-height: 1;
  flex-shrink: 0;
  white-space: nowrap;
  max-width: 110px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.link-badge .badge-label {
  overflow: hidden;
  text-overflow: ellipsis;
}

.badge-draft {
  color: var(--spark-text-muted);
  background: rgba(128, 128, 128, 0.12);
}

.badge-bound {
  color: var(--spark-primary);
  background: rgba(var(--spark-primary-rgb), 0.14);
}

.badge-other {
  color: var(--spark-text-muted);
  background: rgba(120, 160, 220, 0.12);
}

.history-item.bound-current {
  border-left: 3px solid rgba(var(--spark-primary-rgb), 0.55);
}

</style>
