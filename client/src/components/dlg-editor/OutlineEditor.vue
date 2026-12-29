<template>
  <div class="outline-editor">
    <!-- 大纲头部信息 -->
    <div class="outline-header">
      <div class="header-row">
        <div class="title-display">{{ localOutline.title || t('components.outlineEditor.untitledStory') }}</div>
        <div class="header-actions" v-if="saveState!=='conflict'">
          <ui-button @click="saveToHistory" secondary>
            <template #icon><ui-icon :component="Clock" /></template>
            {{ t('components.outlineEditor.saveToHistory') }}
          </ui-button>
          <ui-button @click="handleExportToFiles" tertiary>
            <template #icon><ui-icon :component="FileText" /></template>
            {{ t('components.outlineEditor.exportToFiles') }}
          </ui-button>
        </div>
      </div>
      
      <small v-if="saveState==='waiting'" role="status">{{ t('components.outlineEditor.waiting') }}</small>
      <div v-if="saveState==='failed'" role="alert">
        {{ t('components.outlineEditor.failedWrite') }}
        <ui-button text @click="emit('retry')">{{ t('components.outlineEditor.retrySave') }}</ui-button>
      </div>
      <div v-if="saveState==='conflict'" class="conflict" role="alert">
        <span>{{ t('components.outlineEditor.conflict') }}</span>
        <ui-button secondary :loading="archiving" @click="confirmed() && emit('stash')">
          {{ t('components.outlineEditor.stash') }}
        </ui-button>
        <ui-button text @click="download">{{ t('components.outlineEditor.copy') }}</ui-button>
      </div>
      <div class="meta-tags" v-if="localOutline.mainTheme || localOutline.totalChapters">
        <small v-if="localOutline.mainTheme">{{ t('components.outlineEditor.theme') }} · {{ localOutline.mainTheme }}</small>
        <small v-if="localOutline.totalChapters">{{ localOutline.totalChapters }} {{ groupLabel }}</small>
        <small v-if="localOutline.estimatedScenes">≈ {{ localOutline.estimatedScenes }} {{ unitLabel }}</small>
      </div>
    </div>

    <div v-if="localOutline.nodes?.length" class="outline-find">
      <input type="search" v-model="query" :placeholder="t('components.outlineEditor.find')"
        :aria-label="t('components.outlineEditor.find')" @keydown.enter.prevent="go($event)"/>
      <small v-if="query.trim()" role="status">{{ matches.length
        ? t('components.outlineEditor.found',{at:position+1,n:matches.length}) : t('components.outlineEditor.miss') }}</small>
      <template v-if="matches.length>1">
        <button type="button" :aria-label="t('components.outlineEditor.prev')" @click="move(-1)"><ChevronUp :size="17"/></button>
        <button type="button" :aria-label="t('components.outlineEditor.next')" @click="move(1)"><ChevronDown :size="17"/></button>
      </template>
      <small v-if="hit" class="context">{{ hit.context }}</small>
    </div>
    <SettingTrial v-if="projectStore.currentProject" ref="trial" :key="projectStore.currentProject"
      :project="projectStore.currentProject" :base="localOutline.sourceRevision ?? ''"/>
    <OutlineExport v-if="exporting && projectStore.currentProject" :project="projectStore.currentProject"
      :mode="workspaceMode" :prepare="prepareExport" @close="exporting=false"/>
    <dialog ref="reading" class="cast-reading" :aria-label="t('components.outlineNode.follow',{name:reader})"
      @close="reader=''">
      <header>
        <strong>{{ t('components.outlineNode.follow',{name:reader}) }} · {{ appearances.length }}</strong>
        <button type="button" @click="reading?.close()">{{ t('common.close') }}</button>
      </header>
      <small>{{ t('components.outlineNode.appearances') }}</small>
      <article v-for="{scene,group,gap} in appearances" :key="scene.id">
        <small v-if="gap">{{ t('components.outlineNode.between',{n:gap,unit:unitLabel}) }}</small>
        <button type="button" @click="locate(group.id,scene.id)">
          {{ group.title }} · {{ scene.title }} <span aria-hidden="true">↗</span>
        </button>
        <p v-if="scene.description">{{ scene.description }}</p>
        <template v-for="field in storyFields" :key="field">
          <p v-if="scene[field]"><small>{{ t('components.outlineNode.'+field) }}</small> {{ scene[field] }}</p>
        </template>
      </article>
    </dialog>
    <!-- 大纲树 -->
    <div class="outline-tree">
      <div class="tree-container">
        <OutlineNode
          v-for="(node, index) in localOutline.nodes"
          :key="node.id"
          :node="node"
          :compact="compact"
          :focus-path="selectedPath ?? hit?.path"
          @follow="follow"
          @trial="tryScene"
          :depth="0"
          :index="Number(index)"
          :parent-array="localOutline.nodes"
          :workspace-mode="workspaceMode"
          @move="moveNode"
          @update="handleNodeUpdate"
          @delete="handleNodeDelete"
          @add-child="handleAddChild"
          @add-sibling="handleAddSibling"
        />
        
        <!-- 添加新的故事分组；node.type='chapter' 是历史兼容类型名。 -->
        <ui-button
          class="add-chapter-btn" 
          dashed 
          block 
          @click="addRootNode"
        >
          <template #icon><ui-icon :component="Plus" /></template>
          {{ t('components.outlineEditor.addNewGroup', { label: groupLabel }) }}
        </ui-button>
      </div>
    </div>

    <!-- Auto Write 已迁移到 DirectorAutoWriteOverlay（全局遮罩卡片），
         通过 directorAutoWriteStore.startManualWrite 触发 -->
  </div>
</template>

<script setup lang="ts">
import { ref, watch, computed,provide,onBeforeUnmount,reactive } from 'vue';
import { UiButton, UiIcon, useMessage } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import { ChevronUp,ChevronDown,Clock, FileText, Plus } from '@lucide/vue';
import OutlineNode, {storyFields} from './OutlineNode.vue';
// Auto Write 统一由 DirectorAutoWriteOverlay 承载
import SettingTrial from './SettingTrial.vue';
import OutlineExport from './OutlineExport.vue';
import {downloadBlob} from '@/utils/downloadBlob';
import {serializeOutlineToMarkup} from '@/utils/markupSerializer';
import { useProjectStore } from '@/components/stores/projectStore';
import { useSceneStore } from '@/components/stores/sceneStore';
import bus from '@/eventBus';

const props = withDefaults(defineProps<{
  flushOutline:()=>Promise<boolean>;
  saveState?:'idle'|'waiting'|'failed'|'conflict';
  archiving?:boolean;
  outline?: Record<string, any>;
  workspaceMode?: 'script' | 'novel';
}>(), {
  outline: () => ({ title: '', summary: '', nodes: [] }),
  workspaceMode: 'script',
});

const emit = defineEmits(['update:outline', 'save-history','retry','stash','editing']);
const editing=reactive(new Set<string>());
watch(()=>editing.size,n=>emit('editing',n>0),{flush:'sync'});
provide('outlineEditing',editing);
let disposed=false;
onBeforeUnmount(()=>{disposed=true;emit('editing',false);});

const projectStore = useProjectStore();
const sceneStore = useSceneStore();
const { t } = useI18n();
const message = useMessage();

const exporting = ref(false);
const workspaceMode = computed(() => props.workspaceMode || sceneStore.workspaceMode || 'script');
const groupLabel = computed(() => t(workspaceMode.value === 'novel' ? 'components.outlineNode.typeGroupNovel' : 'components.outlineNode.typeGroupScript'));
const unitLabel = computed(() => t(workspaceMode.value === 'novel' ? 'components.outlineNode.typeUnitNovel' : 'components.outlineNode.typeUnitScript'));

// 本地副本用于编辑
const localOutline = ref(JSON.parse(JSON.stringify(props.outline)));
type NodeData=InstanceType<typeof OutlineNode>['$props']['node'];
const roots=computed<NodeData[]>(()=>localOutline.value.nodes??[]);
const reading=ref<HTMLDialogElement>();
const reader=ref('');
const selectedPath=ref<string[]>();
const appearances=computed(()=>{
  const rows:{group:NodeData;scene:NodeData;gap:number}[]=[];
  if (!reader.value) return rows;
  let gap=0;
  for (const group of roots.value) {
    for (const scene of group.children??[]) {
      if (!scene.characters?.includes(reader.value)) {
        if (rows.length) gap++;
        continue;
      }
      rows.push({group,scene,gap});
      gap=0;
    }
  }
  return rows;
});
function follow(name:string) {
  reader.value=name;
  reading.value?.showModal();
  if (reading.value) reading.value.scrollTop=0;
}
function locate(group:string,scene:string) {
  reading.value?.close();
  query.value='';
  selectedPath.value=[group,scene];
}
const query=ref('');
const position=ref(0);
const compact=computed(()=>{
  let count=roots.value.length;
  function large(nodes:NodeData[]):boolean {
    for (const node of nodes) {
      count+=node.children?.length??0;
      if (count>48 || (node.children?.length && large(node.children))) return true;
    }
    return false;
  }
  return large(roots.value);
});
const matches=computed(()=>{
  const term=query.value.trim().toLowerCase();
  const found:{path:string[];context:string}[]=[];
  if (!term) return found;
  function visit(nodes:NodeData[],parents:string[]) {
    for (const node of nodes) {
      const path=[...parents,node.id];
      const fields=[node.title,node.description,node.objective,node.conflict,node.turn,node.emotional_target,node.mood,...node.characters??[],...node.beat_refs??[],...node.mapped_beats??[]];
      for (const field of fields) {
        const text=String(field??'');
        const at=text.toLowerCase().indexOf(term);
        if (at<0) continue;
        const end=at+term.length+38;
        found.push({path,context:(at>20?'…':'')+text.slice(Math.max(0,at-20),end)+(text.length>end?'…':'')});
        break;
      }
      if (node.children?.length) visit(node.children,path);
    }
  }
  visit(roots.value,[]);
  return found;
});
const hit=computed(()=>matches.value[position.value]);
watch(query,term=>{position.value=0;if(term) selectedPath.value=undefined;});
watch(matches,list=>{if (position.value>=list.length) position.value=0;});
function move(direction:number) {
  const n=matches.value.length;
  if (n) position.value=(position.value+direction+n)%n;
}
function go(event:KeyboardEvent) {
  if (!event.isComposing) move(event.shiftKey?-1:1);
}

// 监听外部变化
watch(() => props.outline, (newVal) => {
  localOutline.value = JSON.parse(JSON.stringify(newVal));
}, { deep: true });

// ID 生成器
let idCounter = 0;
function generateId(type = 'node') {
  idCounter++;
  return `${type}_${Date.now()}_${idCounter}`;
}

// 触发更新
function moveNode(id:string,delta:number) {
  for (const siblings of [roots.value,...roots.value.map(group=>group.children??[])]) {
    const from=siblings.findIndex(item=>item.id===id);
    if (from<0) continue;
    const to=from+delta;
    if (to<0 || to>=siblings.length) return;
    siblings.splice(to,0,...siblings.splice(from,1));
    emitChange();
    return;
  }
}

function emitChange() {
  roots.value.forEach((group,i)=>{group.chapter=i+1;});
  emit('update:outline', JSON.parse(JSON.stringify(localOutline.value)));
}

// 存档到历史
function saveToHistory() {
  if (!confirmed()) return;
  emit('save-history', localOutline.value);
}

function confirmed() {
  if (!editing.size) return true;
  message.warning(t('components.outlineEditor.confirmEdit'));
  return false;
}

function download() {
  if (!confirmed()) return;
  const text=serializeOutlineToMarkup(localOutline.value);
  downloadBlob(new Blob([text],{type:'text/plain;charset=utf-8'}),t('components.outlineEditor.copyTitle')+'.txt');
}

function handleExportToFiles() {
  if (!projectStore.currentProject) return message.warning(t('components.outlineEditor.selectProject'));
  if (!roots.value.length) return message.warning(t('components.outlineEditor.emptyOutlineExport'));
  if (confirmed()) exporting.value=true;
}

const trial=ref<InstanceType<typeof SettingTrial>>();
async function tryScene(id:string) {
  const project=projectStore.currentProject;
  if (!project || !await prepareExport() || project!==projectStore.currentProject) return;
  for (const [i,group] of roots.value.entries()) {
    const j=group.children?.findIndex(child=>child.id===id) ?? -1;
    const scene=group.children?.[j];
    if (!scene || scene.type!=='scene') continue;
    const description=scene.description.split('\n').map(line=>line.trim()).filter(Boolean).join('\n');
    trial.value?.open([group.title,scene.title].join(' › '),description,{group:i+1,unit:j+1});
    return;
  }
}

async function prepareExport() {
  if (!confirmed() || !await props.flushOutline() || disposed || !confirmed()) return '';
  return localOutline.value.sourceRevision??'';
}

// 添加根节点。chapter/type 字段是历史兼容结构名，界面按模式显示为剧幕或分卷。
function addRootNode() {
  localOutline.value.nodes ??= [];
  const groupNum = localOutline.value.nodes.length + 1;
  const newNode = {
    id: generateId('chapter'),
    title: t('components.outlineEditor.defaultGroupTitle', { number: groupNum, label: groupLabel.value }),
    type: 'chapter',
    chapter: groupNum,
    description: '',
    children: []
  };
  localOutline.value.nodes.push(newNode);
  emitChange();
}

// 处理节点更新
function handleNodeUpdate(updatedNode) {
  // 递归查找并更新节点
  updateNodeInTree(localOutline.value.nodes, updatedNode);
  emitChange();
}

function updateNodeInTree(nodes, updatedNode) {
  for (let i = 0; i < nodes.length; i++) {
    if (nodes[i].id === updatedNode.id) {
      nodes[i] = { ...nodes[i], ...updatedNode };
      return true;
    }
    if (nodes[i].children && nodes[i].children.length) {
      if (updateNodeInTree(nodes[i].children, updatedNode)) return true;
    }
  }
  return false;
}

// 处理节点删除
function handleNodeDelete(nodeId, parentArray) {
  const index = parentArray.findIndex(n => n.id === nodeId);
  if (index !== -1) {
    parentArray.splice(index, 1);
    emitChange();
  }
}

// 添加子节点
function handleAddChild(parentNode) {
  if (!parentNode.children) {
    parentNode.children = [];
  }
  
  // 根据父节点类型决定子节点类型；scene 是正文单元的历史兼容类型名。
  const childType = 'scene';
  
  const childNum = parentNode.children.length + 1;
  const newChild = {
    id: generateId(childType),
    title: t('components.outlineEditor.defaultUnitTitle', { number: childNum, label: unitLabel.value }),
    type: childType,
    description: '',
    mood: '',
    tension: 'Medium',
    children: []
  };
  
  parentNode.children.push(newChild);
  emitChange();
}

// 添加兄弟节点
function handleAddSibling(node, parentArray, index) {
  // chapter 是历史兼容类型名；它表示当前模式下的故事分组。
  const newGroupNum = node.type === 'chapter' ? parentArray.length + 1 : undefined;
  const newNode = {
    id: generateId(node.type),
    title: node.type === 'chapter'
      ? t('components.outlineEditor.newGroupTitle', { label: groupLabel.value })
      : t('components.outlineEditor.newUnitTitle', { label: unitLabel.value }),
    type: node.type,
    chapter: newGroupNum,
    description: '',
    children: []
  };
  
  parentArray.splice(index + 1, 0, newNode);
  emitChange();
}

async function openAutoWriteModal() {
  if (!localOutline.value.nodes || localOutline.value.nodes.length === 0) {
    message.warning(t('components.outlineEditor.emptyOutlineForAutoWrite', { label: groupLabel.value }));
    return;
  }
  // 通过 event bus 通知 DirectorAutoWriteOverlay 打开 setup 面板
  if (confirmed() && await props.flushOutline() && !disposed && confirmed()) bus.emit('open-auto-write-setup');
}

defineExpose({
    prepareHistory:async()=>confirmed() && await props.flushOutline() && !disposed && confirmed(),
    addRootNode,
    openAutoWriteModal
});
</script>

<style scoped>
.outline-editor {
  container: outline / inline-size;
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--spark-bg);
}

.outline-header {
  padding: 16px;
  border-bottom: 1px solid var(--spark-border);
  background: linear-gradient(115deg, var(--soft), transparent 68%);
}
.cast-reading {
  width:min(40rem,92vw);max-height:78dvh;overscroll-behavior:contain;
  padding:0 clamp(16px,4vw,36px) 22px;border:1px solid var(--spark-border);border-radius:14px;
  background:var(--spark-bg,Canvas);color:var(--spark-text);overflow-wrap:anywhere;
}
.cast-reading::backdrop {background:rgb(12 19 36 / .35)}
.cast-reading header {display:flex;justify-content:space-between;align-items:center;gap:10px;padding:16px 0 8px}
.cast-reading button {font:inherit;cursor:pointer;color:var(--action-ink);background:none;border:0;padding:8px 0;text-align:start}
.cast-reading button:hover {text-decoration:underline;text-underline-offset:5px}
.cast-reading header button {flex:none}
.cast-reading article {margin-top:16px;border-top:1px dashed var(--spark-border);padding-top:10px}
.cast-reading article>small {display:block}
.cast-reading small {color:var(--spark-text-muted)}
.cast-reading p {margin:4px 0;white-space:pre-wrap;line-height:1.85}
.outline-find {display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding:8px 16px;border-bottom:1px solid var(--spark-border)}
.conflict {display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding-block:6px}
.conflict :deep(button) {height:auto;max-width:100%;white-space:normal}
.outline-find input {min-width:0;flex:1 1 170px;padding:7px 8px;border:0;border-radius:6px;background:var(--action-paper);font:inherit;color:inherit}
.outline-find button {display:grid;place-items:center;width:32px;height:32px;color:var(--action-ink);cursor:pointer;background:none;border:0}
.outline-find button:hover {background:var(--spark-revision-wash)}
.context {width:100%;overflow-wrap:anywhere;color:var(--action-ink)}
.header-row,.meta-tags,.header-actions {flex-wrap:wrap}

.header-row {
  display: flex;
  gap: 12px;
  margin-bottom: 12px;
  align-items: center;
}

.title-input {
  flex: 1;
}

.title-display {
  flex: 1;
  font-size: 22px;
  line-height: 1.4;
  font-weight: 500;
  color: var(--spark-text);
  padding: 4px 0;
  min-width: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.header-actions {
  display: flex;
  gap: 8px;
}

.meta-tags small {color:var(--action-ink)}
.meta-tags small + small::before {content:"·";margin-right:8px}
.meta-tags {
  display: flex;
  gap: 8px;
  margin-top: 12px;
}

.outline-tree {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
}

.tree-container {
  max-width: 900px;
  margin: 0 auto;
}

.add-chapter-btn {
  margin-top: 16px;
  border-style: dashed;
}
@container outline (max-width:540px) {
  .header-row {margin:0;gap:4px}
  .header-actions {gap:2px}
  .outline-header,.outline-tree {padding:10px 12px}
  .outline-find {padding:6px 12px}
  .outline-find input {flex-basis:135px}
  .outline-find button {height:38px;width:36px}
  .title-display {font-size:18px}
}
</style>
