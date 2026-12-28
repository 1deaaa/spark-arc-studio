<template>
  <div class="story-blueprint">
    <StoryFlow v-if="projectId && viewMode === 'files' && !canvasMode && !noFiles"
      :project="projectId" :files="files" @open="openFromMap">
      <button @click="toggleCanvas"><Network :size="16" />{{ t('studio.layout') }}</button>
    </StoryFlow>
    <div class="blueprint-toolbar" v-if="!noFiles && (currentFileId || canvasMode)">
      <button v-if="currentFileId" @click="showFileView"><ChevronLeft :size="16" />{{ t('studio.overview') }}</button>
      <strong :title="currentFileId || ''">{{ currentFileId || t('workbench.files') }}</strong>
      <span>{{ nodes.length }}</span>
      <input v-if="!canvasMode" v-model="query" type="search" :placeholder="t('workbench.search')" :aria-label="t('workbench.search')" />
      <RouteReplay v-if="currentFileId && currentFileId === sceneStore.currentFilePath" @focus="focusReplay" />
      <button v-if="currentFileId" @click="addSceneNode(null)"><Plus :size="16"/>{{ t('workbench.add') }}</button>
      <button @click="toggleCanvas"><component :is="canvasMode ? List : Network" :size="16" />
        {{ t(canvasMode ? 'workbench.list' : 'workbench.canvas') }}
      </button>
    </div>
    <div v-if="currentFileId && !canvasMode" class="atlas">
      <nav ref="indexNav" :aria-label="t('workbench.list')">
        <button v-for="entry in filtered" :key="entry.id" :aria-pressed="active?.id === entry.id"
          @click="selectNode(entry)" @dblclick="handleNodeDoubleClick(entry)">
          <em>{{ serial(entry) }}</em>
          <span>{{ entry.name }}<small>{{ entry.guide || entry.filePath }}</small></span>
          <CircleAlert v-if="diagnostic(entry)?.hasIssue" :size="15" />
          <ChevronRight v-else :size="15" />
        </button>
        <p v-if="!filtered.length && ready">{{ t('workbench.empty') }}</p>
      </nav>
      <article v-if="active" :key="active.id">
        <div class="vista">
          <svg viewBox="0 0 460 146" preserveAspectRatio="none" aria-hidden="true">
            <path fill="currentColor" opacity=".12" d="M0 94 87 55 112 63 178 28 240 68 304 40 356 54 410 17 460 38V146H0Z"/>
            <path fill="currentColor" opacity=".18" d="M0 70Q62 53 132 92T258 99L331 64 350 70 460 26V146H0Z"/>
            <path fill="currentColor" opacity=".24" d="M0 105Q86 80 190 119T390 90L460 57V146H0Z"/>
            <path stroke="currentColor" fill="none" stroke-width="1.6" d="M318 26q7 -2 11 5 2 -8 12 -10m12 -7q4 0 7 3 2 -5 8 -6" />
          </svg>
          <em>{{ serial(active) }}</em>
          <h2>{{ active.name }}</h2>
        </div>
        <p v-if="active.filePath">{{ active.filePath }}</p>
        <p v-else>{{ active.guide || info?.scene.intro }}</p>
        <strong v-if="active.filePath">{{ t('workbench.count', { count: active.sceneCount }) }}</strong>
        <template v-if="info">
          <strong>{{ t('views.blueprint.mobileNew.edgeSummary', { incoming: info.incoming.length, outgoing: info.jumps.length }) }}</strong>
          <p v-if="info.duplicateName">{{ t('views.blueprint.mobileNew.duplicateScene') }}</p>
          <p v-if="info.isolated">{{ t('views.blueprint.mobileNew.isolatedScene') }}</p>
          <div class="paths">
            <button v-for="name in info.incoming" :key="'in'+name" @click="follow(name)"><ArrowLeft :size="16"/>{{ name }}</button>
            <button v-for="jump in info.jumps" :key="jump.type+jump.target" :disabled="info.brokenTargets.includes(jump.target)" @click="follow(jump.target)">
              <ArrowRight :size="16"/>{{ jump.target }}
              <small v-if="info.brokenTargets.includes(jump.target)">{{ t('views.blueprint.mobileNew.brokenJump') }}</small>
            </button>
          </div>
        </template>
        <footer>
          <button @click="handleNodeDoubleClick(active)">{{ t(currentFileId ? 'workbench.edit' : 'workbench.scenes') }}<ArrowRight :size="16"/></button>
          <button v-if="currentFileId" @click="cmRenameScene(active)"><Pencil :size="15"/>{{ t('sceneRename.title') }}</button>
        </footer>
      </article>
    </div>
    <div v-show="canvasMode || noFiles" class="blueprint-canvas" :class="{ fresh: noFiles }" ref="canvasRef" @click="onCanvasClick" @contextmenu.prevent="onCanvasContextMenu">
      <section v-if="noFiles" class="blank-blueprint" @click.stop @contextmenu.stop>
        <FolioHeading scene="blueprint" :title="t('paper.blueprintTitle')" :hint="t('paper.blueprintHint')" />
        <ui-button type="primary" @click="viewStore.setView('production')">{{ t('activityBar.production') }} <ArrowRight /></ui-button>
      </section>
      <svg class="connections-layer" ref="svgRef">
        <defs>
          <marker id="arrowhead" markerUnits="userSpaceOnUse" markerWidth="10" markerHeight="7" refX="9" refY="3.5" orient="auto">
            <polygon points="0 0, 10 3.5, 0 7" class="arrowhead" />
          </marker>
          <linearGradient
            v-for="g in gradientDefs"
            :key="g.id"
            :id="g.id"
            gradientUnits="userSpaceOnUse"
            :x1="g.x1"
            :y1="g.y1"
            :x2="g.x2"
            :y2="g.y2"
          >
            <stop offset="0%" stop-color="var(--spark-contrast-output)" />
            <stop offset="20%" stop-color="var(--spark-contrast-output)" />
            <stop offset="80%" stop-color="var(--spark-contrast-input)" />
            <stop offset="100%" stop-color="var(--spark-contrast-input)" />
          </linearGradient>
        </defs>
        <path
          v-for="connection in connections"
          :key="`${connection.sourceId}-${connection.targetId}`"
          :d="calculateConnectionPath(connection)"
          class="connection-line"
          :class="{ selected: selectedConnection === connection }"
          :style="{ stroke: connectionStroke(connection) }"
          @click.stop="onConnectionClick($event, connection)"
          @contextmenu.stop.prevent="onConnectionContextMenu($event, connection)"
          @dblclick.stop="onConnectionDblClick(connection)"
        />
        <path v-if="tempConnectionPath" :d="tempConnectionPath" class="connection-line temp" />
      </svg>
      <div 
        v-for="node in nodes" 
        :key="node.id"
        class="blueprint-node"
        :class="{ selected: selectedNode === node.id }"
        :style="{ '--translateX': `${node.x}px`, '--translateY': `${node.y}px` }"
        :ref="el => setNodeRef(node.id, el as HTMLElement | null)"
        @click.stop="selectNode(node)"
        @dblclick="handleNodeDoubleClick(node)"
        @mousedown="startDrag($event, node)"
        @contextmenu.stop.prevent="onNodeContextMenu($event, node)"
      >
        <ui-tooltip v-if="currentFileId" trigger="hover">
          <template #trigger>
            <span
              class="port port-in"
              :class="{ selected: isPortSelected(node.id, 'in') }"
              @mousedown.stop="onPortMouseDown($event, node, 'in')"
            ></span>
          </template>
          {{ t('components.agentFlowBlueprint.portInput') }}
        </ui-tooltip>
        <ui-tooltip v-if="currentFileId" trigger="hover">
          <template #trigger>
            <span
              class="port port-out"
              :class="{ selected: isPortSelected(node.id, 'out') }"
              @mousedown.stop="onPortMouseDown($event, node, 'out')"
            ></span>
          </template>
          {{ t('components.agentFlowBlueprint.portOutput') }}
        </ui-tooltip>
        <em>{{ serial(node) }}</em>
        <strong>{{ node.name }}</strong>
        <small>{{ node.filePath ? t('workbench.count',{count:node.sceneCount}) : node.guide }}</small>
      </div>
      <!-- Context Menu is now handled by n-dropdown -->
    </div>
    <SceneRename v-if="viewMode === 'scenes'" ref="rename" headless @changed="onRenamed" />
    <ui-dropdown
      placement="bottom-start"
      trigger="manual"
      :x="contextMenu.x"
      :y="contextMenu.y"
      :options="contextMenu.options"
      :show="contextMenu.visible"
      @select="handleContextMenuSelect"
      @clickoutside="hideContextMenu"
    />
  </div>
</template>

<script setup lang="ts">
import StoryFlow from '@/views/Blueprint/StoryFlow.vue';
import FolioHeading from '@/components/share/FolioHeading.vue';
import { useViewStore } from '@/components/stores/viewStore';
import { buildRelationDiagnostics } from '@/views/Blueprint/relationDiagnostics';
import { ArrowRight, ArrowLeft, Network, List, ChevronLeft, ChevronRight, CircleAlert } from '@lucide/vue';
import RouteReplay from './RouteReplay.vue';
import SceneRename from './SceneRename.vue';
import { ref, onMounted, onBeforeUnmount, watch, h, onActivated, computed, nextTick } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiButton, UiDropdown, UiIcon, UiTooltip, type DropdownOption } from '@/components/controls';
import { Pencil, Plus, Sparkles, Trash2 } from '@lucide/vue';
import { useRoute } from 'vue-router';
import { useSceneStore } from '../stores/sceneStore';
import { useFileStore } from '../stores/fileStore';
import { useBlueprintStore, sceneNodeId } from '../stores/blueprintStore';
import { useBlueprintCanvas } from '../../hooks/useBlueprintCanvas';
import bus from '../../eventBus';
import { selectBlueprintStoryFiles } from './storyBlueprintFiles';

const props = defineProps({
  projectId: String,
});
const emit = defineEmits(['close']);

type ViewMode = 'files' | 'scenes';

type BlueprintCanvasNode = {
  id: string;
  x: number;
  y: number;
  name: string;
  filePath?: string;
  sceneIndex?: number;
  scene?: string;
  guide?: string;
  sceneCount?: number;
};

type BlueprintCanvasConnection = {
  sourceId: string;
  targetId: string;
};

type ContextMenuOption = DropdownOption;

type ContextMenuState = {
  visible: boolean;
  x: number;
  y: number;
  options: ContextMenuOption[];
  node: BlueprintCanvasNode | null;
  connection: BlueprintCanvasConnection | null;
};

type DragState = {
  isDragging: boolean;
  node: BlueprintCanvasNode | null;
  startX: number;
  startY: number;
  startNodeX: number;
  startNodeY: number;
};

type ConnectState = {
  isConnecting: boolean;
  sourceId: string | null;
  startX: number;
  startY: number;
  pending: boolean;
  startClientX: number;
  startClientY: number;
  sourceType: 'out' | 'in';
};

const viewStore = useViewStore();
const sceneStore = useSceneStore();
const fileStore = useFileStore();
const { t } = useI18n();
const blueprintStore = useBlueprintStore();
const route = useRoute();

// 使用共享的蓝图画布 composable
const {
  canvasRef,
  svgRef,
  nodeEls,
  layoutTick,
  setNodeRef,
  getPortCenter,
  calculateConnectionPath,
  sanitizeSvgId,
  gradientId,
  connectionStroke,
  computeGradientDefs,
  createDragHandler,
} = useBlueprintCanvas({ gradientPrefix: 'scenebp' });

// 视图模式: 'files' 或 'scenes'
const viewMode = ref<ViewMode>('files');
const currentFileId = ref<string | null>(null);

// 节点数据
const nodes = ref<BlueprintCanvasNode[]>([]);
const ready = ref(false);
const files = computed(() => nodes.value.flatMap(node => node.filePath ? [{ path: node.filePath, name:node.name }] : []));
async function openFromMap(path: string, index?: number, name?: string) {
  await showSceneView(path);
  await nextTick();
  if (index !== undefined && currentFileId.value === path && nodes.value[index]?.name === name) focusReplay(index);
}
const noFiles = computed(() => ready.value && viewMode.value === 'files' && nodes.value.length === 0);
const connections = ref<BlueprintCanvasConnection[]>([]);
const selectedNode = ref<string | null>(null);
const indexNav = ref<HTMLElement>();
const query = ref('');
const canvasMode = ref(false);
const filtered = computed(() => nodes.value.filter(n =>
  [n.name, n.guide, n.filePath].some(v => v?.toLowerCase().includes(query.value.toLowerCase().trim()))));
const active = computed(() => filtered.value.find(n => n.id === selectedNode.value) ?? filtered.value[0]);
const order = computed(() => new Map(nodes.value.map((node, i) => [node.id, String(i + 1).padStart(2, '0')])));
const serial = (n: BlueprintCanvasNode) => order.value.get(n.id);
const diagnostics = computed(() => buildRelationDiagnostics(
  currentFileId.value && Array.isArray(sceneStore.scriptData) ? sceneStore.scriptData : []));
const diagnostic = (n: BlueprintCanvasNode) => diagnostics.value.items[n.sceneIndex ?? -1];
const info = computed(() => active.value && diagnostic(active.value));

function follow(name: string) {
  const matches = nodes.value.filter(n => n.name.trim() === name);
  query.value = matches.length > 1 ? name : '';
  if (matches.length === 1) focusReplay(matches[0].sceneIndex!);
}
async function toggleCanvas() {
  const target = active.value;
  canvasMode.value = !canvasMode.value;
  query.value = '';
  selectedConnection.value = null;
  cancelConnect();
  if (canvasMode.value && target) {
    selectNode(target);
    await nextTick();
    layoutTick.value++;
    nodeEls.value.get(target.id)?.scrollIntoView({block:'nearest', inline:'nearest'});
  }
}
const selectedConnection = ref<BlueprintCanvasConnection | null>(null);
const selectedPort = ref<{ nodeId: string; type: 'in' | 'out' } | null>(null);

// 拖拽相关
const dragState = ref<DragState>({
  isDragging: false,
  node: null,
  startX: 0,
  startY: 0,
  startNodeX: 0,
  startNodeY: 0
});

// 连线拖拽状态
const connectState = ref<ConnectState>({
  isConnecting: false,
  sourceId: null,
  startX: 0,
  startY: 0,
  pending: false,
  startClientX: 0,
  startClientY: 0,
  sourceType: 'out',
});
const tempConnectionPath = ref('');
// 右键菜单
const contextMenu = ref<ContextMenuState>({
  visible: false,
  x: 0,
  y: 0,
  options: [],
  node: null,
  connection: null,
});

function renderIcon(icon: unknown) {
  return () => h(UiIcon, null, { default: () => h(icon as never) });
}

function onCanvasContextMenu(e: MouseEvent) {
  if (viewMode.value !== 'scenes') return;
  e.preventDefault();
  contextMenu.value.options = [
    { label: t('workbench.add'), key: 'add-scene', icon: renderIcon(Plus) }
  ];
  contextMenu.value.node = null;
  contextMenu.value.connection = null;
  contextMenu.value.x = e.clientX;
  contextMenu.value.y = e.clientY;
  contextMenu.value.visible = true;
}

function onNodeContextMenu(e: MouseEvent, node: BlueprintCanvasNode) {
  if (viewMode.value !== 'scenes') return;
  e.preventDefault();
  contextMenu.value.options = [
    { label: t('sceneRename.title'), key: 'rename-scene', icon: renderIcon(Pencil) },
    { type: 'divider', key: 'd1' },
    { label: t('workbench.remove'), key: 'delete-scene', icon: renderIcon(Trash2) }
  ];
  contextMenu.value.node = node;
  contextMenu.value.connection = null;
  contextMenu.value.x = e.clientX;
  contextMenu.value.y = e.clientY;
  contextMenu.value.visible = true;
}

function onConnectionContextMenu(e: MouseEvent, connection: BlueprintCanvasConnection) {
  if (viewMode.value !== 'scenes') return;
  e.preventDefault();
  selectedConnection.value = connection;
  contextMenu.value.options = [
    { label: '生成过渡场景', key: 'generate-bridge', icon: renderIcon(Sparkles) },
    { type: 'divider', key: 'd2' },
    { label: '删除连线', key: 'delete-connection', icon: renderIcon(Trash2) }
  ];
  contextMenu.value.node = null;
  contextMenu.value.connection = connection;
  contextMenu.value.x = e.clientX;
  contextMenu.value.y = e.clientY;
  contextMenu.value.visible = true;
}

function hideContextMenu() {
  contextMenu.value.visible = false;
}

function handleContextMenuSelect(key: string) {
  hideContextMenu();
  const node = contextMenu.value.node;
  const connection = contextMenu.value.connection;
  switch (key) {
    case 'add-scene':
      if (!canvasRef.value) return;
      const rect = canvasRef.value.getBoundingClientRect();
      const pos = {
        x: contextMenu.value.x - rect.left + canvasRef.value.scrollLeft,
        y: contextMenu.value.y - rect.top + canvasRef.value.scrollTop
      };
      addSceneNode(pos);
      break;
    case 'rename-scene':
      cmRenameScene(node);
      break;
    case 'delete-scene':
      cmDeleteScene(node);
      break;
    case 'generate-bridge':
      if (connection) onConnectionDblClick(connection);
      break;
    case 'delete-connection':
      if (connection) deleteSelectedConnection();
      break;
  }
}

const rename = ref<InstanceType<typeof SceneRename> | null>(null);

function cmRenameScene(node: BlueprintCanvasNode | null) {
  const scenes = sceneStore.scriptData;
  if (!Array.isArray(scenes) || node?.sceneIndex == null || currentFileId.value !== sceneStore.currentFilePath) return;
  const target = scenes[node.sceneIndex];
  if (target && target.scene === node.scene) rename.value?.open(target);
}

async function onRenamed(file: string, name: string) {
  if (file !== currentFileId.value) return;
  await initializeNodes();
  selectedNode.value = sceneNodeId(file, name);
}

function cmDeleteScene(node: BlueprintCanvasNode | null) {
  if (!node) return;
  const name = node.scene || node.name;
  const scenes = Array.isArray(sceneStore.scriptData) ? sceneStore.scriptData : [];
  const scene = scenes[node.sceneIndex ?? -1];
  if (!scene || scene.scene !== name || currentFileId.value !== sceneStore.currentFilePath) return;
  const nodeId = node.id;
  sceneStore.selectScene(scene);
  sceneStore.deleteCurrentScene().then(() => {
    if (scenes.some(s => s.scene === name)) {
      initializeNodes();
      return;
    }
    if (blueprintStore.nodePositions[nodeId]) delete blueprintStore.nodePositions[nodeId];
    blueprintStore.connections = (blueprintStore.connections || []).filter(c => c.sourceId !== nodeId && c.targetId !== nodeId);
    initializeNodes();
    saveBlueprint();
  });
}

// setNodeRef 和 getPortCenter 已从 useBlueprintCanvas 导入

// --- Node ID Generation ---
const fileNodeId = (filePath: string) => `file::${filePath}`;


// --- Core Functions ---
async function initializeNodes() {
  const bp = blueprintStore.nodePositions;
  
  if (viewMode.value === 'files') {
    if (!props.projectId) {
      nodes.value = [];
      connections.value = [];
      return;
    }
    await fileStore.loadFileTree(props.projectId);
    const storyFiles = selectBlueprintStoryFiles(fileStore.fileTree);

    nodes.value = storyFiles.map((file, index) => {
      const id = fileNodeId(file.path);
      const pos = bp[id] || { x: 100 + (index % 5) * 220, y: 100 + Math.floor(index / 5) * 150 };
      return {
        id,
        name: file.name,
        filePath: file.path,
        sceneCount: file.sceneCount || 0,
        ...pos
      };
    });
    connections.value = []; // 文件视图暂不支持连线
  } else {
    if (sceneStore.scriptData && Array.isArray(sceneStore.scriptData)) {
      const seen = new Set<string>();
      nodes.value = sceneStore.scriptData.map((scene, index) => {
        const id = seen.has(scene.scene) ? `duplicate::${currentFileId.value}::${index}` : sceneNodeId(currentFileId.value, scene.scene);
        seen.add(scene.scene);
        const pos = bp[id] || { x: 100 + (index % 5) * 180, y: 100 + Math.floor(index / 5) * 120 };
        return {
          id,
          name: scene.scene || `场景 ${index + 1}`,
          sceneIndex: index,
          scene: scene.scene,
          guide: scene.guide || '',
          ...pos
        };
      });
    }
    // 从 store 读取当前文件下的连线（仅场景间）
    const all = blueprintStore.connections || [];
    const prefix = `scene::${currentFileId.value}::`;
    connections.value = all.filter(c => String(c.sourceId).startsWith(prefix) && String(c.targetId).startsWith(prefix));
  }
  nextTick(() => {
    layoutTick.value++;
  });
}

function saveNodePositions() {
  nodes.value.forEach((node) => {
    if (!node.id.startsWith('duplicate::')) blueprintStore.updateNodePosition(node.id, node.x, node.y);
  });
}

async function saveBlueprint() {
  saveNodePositions();
  await blueprintStore.saveBlueprint(props.projectId);
}

// --- Event Handlers ---
function focusReplay(index: number) {
  const node = nodes.value.find(item => item.sceneIndex === index);
  if (node) {
    query.value = '';
    selectNode(node);
    if (!canvasMode.value) {
      nextTick(() => indexNav.value?.querySelector('[aria-pressed=true]')?.scrollIntoView({ block:'nearest' }));
      return;
    }
    nodeEls.value.get(node.id)?.scrollIntoView?.({ block: 'nearest', inline: 'nearest' });
  }
}

function selectNode(node: BlueprintCanvasNode) {
  selectedNode.value = node.id;
}

function handleNodeDoubleClick(node: BlueprintCanvasNode) {
  if (viewMode.value === 'files') {
    if (!node.filePath) return;
    showSceneView(node.filePath);
  } else {
    openSceneEditor(node);
  }
}

function openSceneEditor(node: BlueprintCanvasNode) {
  const scenes = Array.isArray(sceneStore.scriptData) ? sceneStore.scriptData : [];
  const scene = scenes[node.sceneIndex ?? -1];
  if (scene) {
    sceneStore.selectScene(scene);
    viewStore.setView('production');
    bus.emit('scene-selected');
  }
}

function startDrag(event: MouseEvent, node: BlueprintCanvasNode) {
  if (!canvasRef.value) return;
  selectNode(node);
  event.preventDefault();
  dragState.value = {
    isDragging: true,
    node: node,
    startX: event.clientX,
    startY: event.clientY,
    startNodeX: node.x,
    startNodeY: node.y
  };
  canvasRef.value.classList.add('is-dragging');
  document.addEventListener('mousemove', onDrag);
  document.addEventListener('mouseup', stopDrag, { once: true });
}

function onDrag(event: MouseEvent) {
  if (!dragState.value.isDragging) return;
  const deltaX = event.clientX - dragState.value.startX;
  const deltaY = event.clientY - dragState.value.startY;
  const node = dragState.value.node;
  if (node) {
    node.x = dragState.value.startNodeX + deltaX;
    node.y = dragState.value.startNodeY + deltaY;
    layoutTick.value++;
  }
}

function stopDrag() {
  if (dragState.value.isDragging) {
    dragState.value.isDragging = false;
    if (canvasRef.value) canvasRef.value.classList.remove('is-dragging');
    document.removeEventListener('mousemove', onDrag);
    saveBlueprint(); // Auto-save after dragging
  }
}

async function addSceneNode(pos: { x?: number; y?: number } | null) {
  const scene = await sceneStore.createNewScene();
  if (!scene || !currentFileId.value) return;
  const id = sceneNodeId(currentFileId.value, scene.scene);
  const x = pos?.x ?? (100 + Math.random() * 200);
  const y = pos?.y ?? (100 + Math.random() * 200);
  blueprintStore.updateNodePosition(id, x, y);
  await initializeNodes();
  await saveBlueprint();
}

function onCanvasClick() {
  selectedNode.value = null;
  selectedConnection.value = null;
  // 不主动清理端口选择，便于点-点连接的下一步点击
}

async function showSceneView(filePath: string) {
  if (!props.projectId) return;
  await fileStore.setCurrentFile(props.projectId, filePath);
  if (sceneStore.currentFilePath !== filePath) return;
  currentFileId.value = filePath;
  viewMode.value = 'scenes';
}

function showFileView() {
  canvasMode.value = false;
  currentFileId.value = null;
  viewMode.value = 'files';
}

// --- Lifecycle & Watchers ---
onMounted(async () => {
  await blueprintStore.loadBlueprint(props.projectId);
  await initializeNodes();
  ready.value = true;
  window.addEventListener('keydown', handleKeyDown);
});

onActivated(async () => {
  // Refresh nodes silently when view is reactivated
  await initializeNodes();
});

onBeforeUnmount(() => {
  document.removeEventListener('mousemove', onDrag);
  document.removeEventListener('mouseup', stopDrag);
  document.removeEventListener('mousemove', onConnectingMove);
  document.removeEventListener('mousemove', onPortMouseMove);
  window.removeEventListener('keydown', handleKeyDown);
});

watch(viewMode, () => {
  query.value = '';
  selectedNode.value = null;
  selectedConnection.value = null;
  initializeNodes();
});

// 项目切换时重新加载蓝图并初始化节点
watch(() => props.projectId, async (newId) => {
  if (newId) {
    await blueprintStore.loadBlueprint(newId);
  }
  canvasMode.value = false;
  currentFileId.value = null;
  viewMode.value = 'files';
  await initializeNodes();
});

function handleKeyDown(event: KeyboardEvent) {
  if (!canvasMode.value || rename.value?.plan || (event.target instanceof Element && event.target.closest('[role="dialog"]'))) return;
  if (event.key === 'Escape') {
    if (connectState.value.isConnecting) {
      cancelConnect();
      return;
    }
    // emit('close'); // Removed as it is now a view
  }
  if ((event.key === 'Delete' || event.key === 'Backspace') && selectedConnection.value) {
    deleteSelectedConnection();
  }
  if (event.key === 'Escape' && contextMenu.value.visible) hideContextMenu();
}

// calculateConnectionPath, sanitizeSvgId, gradientId, connectionStroke 已从 useBlueprintCanvas 导入

const gradientDefs = computed(() => {
  // eslint-disable-next-line no-unused-vars
  const _tick = layoutTick.value;
  return computeGradientDefs(connections.value);
});

// --- Port interactions & Connection drag threshold ---
function isPortSelected(nodeId: string, type: 'in' | 'out') {
  return !!selectedPort.value && selectedPort.value.nodeId === nodeId && selectedPort.value.type === type;
}

function onPortMouseDown(e: MouseEvent, node: BlueprintCanvasNode, type: 'in' | 'out') {
  // 保存上一次选择用于点-点连接判定
  const prev = selectedPort.value ? { ...selectedPort.value } : null;
  // 点击即选中端口
  selectedPort.value = { nodeId: node.id, type };
  if (viewMode.value !== 'scenes') return;
  // 点-点连接：若已选中一个输出端，再点输入端则连线
  if (type === 'in' && prev && prev.type === 'out') {
    const sourceId = prev.nodeId;
    const targetId = node.id;
    if (sourceId && targetId && sourceId !== targetId) {
      if (blueprintStore.addConnection(sourceId, targetId)) {
        initializeNodes();
        saveBlueprint();
      }
    }
    // 完成后清理，仅保留输入端选中状态
    cancelConnect();
    return;
  }
  if (type !== 'out') return; // 其余情况仅选中返回
  const s = getPortCenter(node.id, 'out');
  connectState.value = {
    isConnecting: false,
    pending: true,
    sourceId: node.id,
    sourceType: type,
    startX: s?.x ?? 0,
    startY: s?.y ?? 0,
    startClientX: e.clientX,
    startClientY: e.clientY,
  };
  tempConnectionPath.value = '';
  document.addEventListener('mousemove', onPortMouseMove);
  document.addEventListener('mouseup', onPortMouseUp, { once: true });
}

function onPortMouseMove(e: MouseEvent) {
  if (!connectState.value.pending && !connectState.value.isConnecting) return;
  const dx = e.clientX - connectState.value.startClientX;
  const dy = e.clientY - connectState.value.startClientY;
  const moved = Math.hypot(dx, dy) > 6; // 拖拽阈值
  if (connectState.value.pending && moved) {
    connectState.value.pending = false;
    connectState.value.isConnecting = true;
  }
  if (connectState.value.isConnecting) {
    onConnectingMove(e);
  }
}

function onPortMouseUp(e: MouseEvent) {
  document.removeEventListener('mousemove', onPortMouseMove);
  if (connectState.value.isConnecting) {
    onConnectingEnd(e);
  } else {
    // 只是点击，保持端口选中状态
    cancelConnect();
  }
}

function onConnectingMove(e: MouseEvent) {
  if (!connectState.value.isConnecting) return;
  if (!canvasRef.value) return;
  const { startX, startY } = connectState.value;
  // 将鼠标坐标转换到画布相对坐标
  const rect = canvasRef.value.getBoundingClientRect();
  const x = e.clientX - rect.left + canvasRef.value.scrollLeft;
  const y = e.clientY - rect.top + canvasRef.value.scrollTop;
  const midX = (startX + x) / 2;
  tempConnectionPath.value = `M ${startX} ${startY} C ${midX} ${startY}, ${midX} ${y}, ${x} ${y}`;
}

function onConnectingEnd(e: MouseEvent) {
  document.removeEventListener('mousemove', onConnectingMove);
  const hit = findNodeAtPointer(e);
  const sourceId = connectState.value.sourceId;
  if (hit && sourceId && hit.id !== sourceId) {
    if (blueprintStore.addConnection(sourceId, hit.id)) {
      // 刷新当前视图下的连接
      initializeNodes();
      saveBlueprint();
    }
  }
  cancelConnect();
}

function cancelConnect() {
  connectState.value.isConnecting = false;
  connectState.value.pending = false;
  connectState.value.sourceId = null;
  tempConnectionPath.value = '';
  document.removeEventListener('mousemove', onPortMouseMove);
}

function findNodeAtPointer(e: MouseEvent) {
  if (!canvasRef.value) return null;
  const canvasRect = canvasRef.value.getBoundingClientRect();
  const px = e.clientX - canvasRect.left + canvasRef.value.scrollLeft;
  const py = e.clientY - canvasRect.top + canvasRef.value.scrollTop; // 注意修正
  // 基于输入端口的精确命中，扩大 6px 热区
  for (const n of nodes.value) {
    const nodeEl = nodeEls.value.get(n.id);
    if (!nodeEl) continue;
    const inEl = nodeEl.querySelector('.port-in');
    if (!inEl) continue;
    const r = inEl.getBoundingClientRect();
    const left = r.left - canvasRect.left + canvasRef.value.scrollLeft - 6;
    const top = r.top - canvasRect.top + canvasRef.value.scrollTop - 6;
    const right = left + r.width + 12;
    const bottom = top + r.height + 12;
    if (px >= left && px <= right && py >= top && py <= bottom) return n;
  }
  return null;
}

function onConnectionClick(e: MouseEvent, conn: BlueprintCanvasConnection) {
  selectedConnection.value = conn;
  // 点击弹出菜单
  onConnectionContextMenu(e, conn);
}

function deleteSelectedConnection() {
  if (!selectedConnection.value) return;
  const { sourceId, targetId } = selectedConnection.value;
  if (blueprintStore.removeConnection(sourceId, targetId)) {
    initializeNodes();
    saveBlueprint();
  }
  selectedConnection.value = null;
}

function onConnectionDblClick(conn: BlueprintCanvasConnection | null) {
  if (!conn) return;
  
  // 提取场景名称（格式：scene::filePath::sceneName）
  const extractSceneName = (id: string) => {
    const parts = String(id).split('::');
    return parts.length >= 3 ? parts[2] : null;
  };
  
  const prevScene = extractSceneName(conn.sourceId);
  const nextScene = extractSceneName(conn.targetId);
  
  if (prevScene && nextScene) {
    // 触发 Bridge 生成 - 发送事件到 AiPanel
    viewStore.setView('production');
    nextTick(() => bus.emit('trigger-bridge', { prevScene, nextScene }));
    bus.emit('toast', { type: 'info', message: `准备生成「${prevScene}」到「${nextScene}」的过渡对话` });
  }
}
</script>

<style scoped>
.story-blueprint {
  width: 100%;
  height: 100%;
  background-color: var(--spark-bg);

  overflow: hidden;
  display: flex;
  flex-direction: column;
}

/* 禁用文本选中，避免拖拽/连线时选中文字 */
.story-blueprint, .blueprint-canvas, .blueprint-node, .node-header, .node-content {
  -webkit-user-select: none;
  -ms-user-select: none;
  user-select: none;
}

.blueprint-toolbar, footer, .paths { display:flex; align-items:center; gap:10px; flex-wrap:wrap; }
.blueprint-toolbar { padding:12px 20px; border-bottom:1px solid var(--spark-border); font-size:15px; }
.blueprint-toolbar strong { max-width:32%; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.blueprint-toolbar input { margin-inline-start:auto; min-width:0; width:clamp(160px,20vw,300px); padding:7px 14px; background:var(--spark-primary-container); border-radius:8px; }
button { font:inherit; background:transparent; border:0; display:inline-flex; align-items:center; gap:7px; padding:8px 12px; cursor:pointer; color:var(--spark-primary); text-align:start; }
button:disabled { color:var(--spark-text-muted); cursor:default; }
button:enabled:hover,button[aria-pressed=true] { background:linear-gradient(105deg,var(--spark-primary-container),transparent); }
.atlas { display:grid; grid-template-columns:minmax(240px,36%) minmax(0,1fr); min-height:0; flex:1; background:var(--spark-panel-bg); }
.atlas nav,.atlas article { overflow:auto; padding:clamp(14px,2vw,36px); }
.atlas nav { border-inline-end:1px solid var(--spark-border); background:linear-gradient(164deg,var(--spark-primary-container),transparent 290px); }
nav button { width:100%; min-width:0; display:grid; grid-template-columns:36px minmax(0,1fr) 16px; color:inherit; padding:18px 10px; border-bottom:1px solid var(--spark-border); }
nav button[aria-pressed=true] { box-shadow:inset 2px 0 var(--spark-primary); color:var(--spark-primary); }
nav span, nav small, .blueprint-node strong,.blueprint-node small { display:block; overflow:hidden; white-space:nowrap; text-overflow:ellipsis; }
small { font-size:13px; color:var(--spark-text-muted); }
em { color:var(--spark-primary); font:italic 20px Georgia,serif; }
.atlas article { overflow-wrap:anywhere; width:min(100%,800px); margin-inline:auto; }
.vista { position:relative; isolation:isolate; padding:36px 24px; min-height:168px; }
.vista svg { color:var(--spark-primary); position:absolute; inset:0; width:100%; height:100%; z-index:-1; mask-image:radial-gradient(ellipse 80% 57% at 64% 50%,#000 20%,transparent 98%); }
.vista em { font-size:32px; }
.vista h2 { font-size:clamp(22px,2vw,34px); letter-spacing:.05em; }
article p { color:var(--spark-text-muted); line-height:1.9; white-space:pre-wrap; margin:20px 0; }
footer { margin-top:24px; padding-top:14px; border-top:1px solid var(--spark-border); }
footer button:first-child { background:var(--spark-primary-container); border-radius:6px; }
@media(prefers-reduced-motion:no-preference) { .vista svg { animation:mist .55s ease-out; } @keyframes mist { from{opacity:0;transform:translateY(6px)} } }
.blank-blueprint { width:min(90%,800px); margin:clamp(20px,10vh,110px) auto; animation:paper-in .3s var(--ease-paper); }
.blueprint-canvas {
  position: relative;
  width: 100%;
  flex: 1;
  overflow: auto;
  cursor: default;
  background-color: var(--spark-bg);
  background-image: radial-gradient(var(--spark-border) 1px, transparent 1px);
  background-size: 20px 20px;
}

.connections-layer {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none; /* allow underlying drag */
  z-index: 1;
}

.arrowhead {
  fill: var(--spark-primary);
}

.connection-line {
  stroke: var(--spark-primary); /* 兜底颜色 */
  stroke-width: 3;
  stroke-linecap: round;
  fill: none;
  marker-end: url(#arrowhead);
  transition: stroke 0.2s ease, stroke-width 0.2s ease;
  cursor: pointer;
  pointer-events: stroke; /* 确保线本身可点击 */
}

.connection-line:hover {
  stroke-width: 5;
}

.connection-line.selected {
  stroke-width: 5;
  filter: drop-shadow(0 0 4px var(--spark-primary-glow));
}

.connection-line.temp { 
  stroke: var(--spark-primary);
  stroke-width: 2; 
  stroke-dasharray: 6 6; 
  marker-end: none; 
}

.blueprint-node {
  position:absolute; width:160px; min-height:86px; padding:8px 15px 12px; z-index:2; cursor:move;
  transform:translate(var(--translateX),var(--translateY)); border:1px solid var(--spark-border); border-radius:3px 14px 4px 4px;
  background:linear-gradient(147deg,var(--spark-primary-container),transparent 64%),var(--spark-panel-bg);
  transition:border-color .18s;
}
.blueprint-node:hover,.blueprint-node.selected { border-color:var(--spark-primary); }
.blueprint-node.selected { box-shadow:0 0 0 4px var(--spark-primary-container); }
.blueprint-node em { font-size:14px; }
.port { position:absolute; width:12px; height:12px; border-radius:50%; box-shadow:0 0 0 2px rgba(0,0,0,0.1); cursor: crosshair; z-index: 3; transition: transform .1s ease, box-shadow .1s ease; }
.port-in { background:var(--spark-contrast-input); left:-6px; top:50%; transform:translateY(-50%); }
.port-out { background:var(--spark-contrast-output); right:-6px; top:50%; transform:translateY(-50%); }

.port:hover { transform: translateY(-50%) scale(1.15); box-shadow:0 0 0 3px var(--spark-primary-glow); }
.port.selected { box-shadow:0 0 0 3px var(--spark-accent), inset 0 0 0 2px var(--spark-panel-bg); }

</style>
