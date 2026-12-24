<template>
  <div id="dialogue-tree" class="dialogue-tree">
    <div v-if="!sceneStore.currentScene" class="dialogue-tree-empty">
      <FolioHeading scene="synopsis" :title="t('views.scriptWriter.desktop.noSceneSelected')"
        :hint="t('views.scriptWriter.desktop.noFileSubtitle')" />
    </div>
    <template v-else>
      <RouteReplay />
      <Draggable
        v-model="sceneStore.currentScene.dia"
        item-key="id"
        :group="{ name: 'root', pull: false, put: false }"
        :animation="150"
        handle=".dialogue-handle"
        :move="onMove"
        @end="onDragEndRoot"
      >
        <template #item="{ element: d }">
          <DialogueNode 
            :node="d"
            :parent="null"
            :selected-node="sceneStore.currentNode"
            :selection-type="sceneStore.selectionType"
            :character-map="characterStore.map"
            @select="selectDialogue"
            @select-option="selectOption"
            @drag-end="saveAfterDrag"
            @add-act="onAddAct"
          />
        </template>
      </Draggable>
    </template>
  </div>
</template>

<script setup lang="ts">
import { onMounted, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { useSceneStore } from '@/components/stores/sceneStore';
import Draggable from 'vuedraggable';
import { useProjectStore } from '@/components/stores/projectStore';
import { useFileStore } from '@/components/stores/fileStore';
import { useCharacterStore } from '@/components/stores/characterStore';
import FolioHeading from '@/components/share/FolioHeading.vue';
import RouteReplay from './RouteReplay.vue';
import DialogueNode from './DialogueNode.vue';
import bus from '@/eventBus';

const { t } = useI18n();
const sceneStore = useSceneStore();
const projectStore = useProjectStore();
const fileStore = useFileStore();
const characterStore = useCharacterStore();

function onAddAct(node) {
  selectDialogue(node, null);
  // 延迟一点确保 NodeEditor 已更新
  setTimeout(() => {
    bus.emit('focus-act-input');
  }, 50);
}

function selectDialogue(d, parent = null) {
  if (typeof sceneStore.selectDialogue === 'function') {
    sceneStore.selectDialogue(d, parent);
  } else {
    sceneStore.currentNode = d;
    sceneStore.nodeParent = parent;
    sceneStore.selectionType = 'dialogue';
  }
}

function selectOption(o, d) {
  if (typeof sceneStore.selectOption === 'function') {
    sceneStore.selectOption(o, d);
  } else {
    sceneStore.currentNode = o;
    sceneStore.nodeParent = d;
    sceneStore.selectionType = 'option';
  }
}

// 允许任意对话节点拖拽
function onMove(evt) {
  try {
    const el = evt?.draggedContext?.element;
    return !!el; 
  } catch { return true; }
}

function saveAfterDrag(evt) {
  if (!fileStore.selectedFile?.path || !projectStore.currentProject) return;
  if (evt && evt.oldIndex === evt.newIndex) return;
  sceneStore.scheduleStorySave({ boundary: true });
}

function onDragEndRoot(evt) {
  saveAfterDrag(evt);
}

onMounted(() => {
  // 项目初始加载时确保角色列表已就绪
  if (projectStore.currentProject) {
    characterStore.load(projectStore.currentProject);
  }
});

// 在项目切换或首次进入时加载角色
watch(() => projectStore.currentProject, (p) => { characterStore.load(p); }, { immediate: true });

function onDragEndOptions(evt, d) {
  saveAfterDrag(evt);
}
</script>

<style scoped>
.dialogue-tree {
  font-size: var(--spark-fs-base);
  flex: 1;
  overflow-y: auto;
  padding-right: 5px;
}

.dialogue-tree-empty {
  width:min(88%,740px);
  margin:clamp(24px,10vh,105px) auto;
  animation:paper-in .32s var(--ease-paper);
}

.sortable-ghost {
  opacity: 0.3;
  background: rgba(52, 152, 219, 0.1);
}

.sortable-drag {
  opacity: 0.8;
  transform: rotate(2deg);
}
</style>
