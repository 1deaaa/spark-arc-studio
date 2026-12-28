<template>
  <ui-drawer v-model:show="visible" class="mobile-node-editor" placement="bottom" :height="drawerHeight" :auto-size="true" :max-height="85">
    <ui-drawer-content closable>
      <template #header>
        <div class="drawer-header-inner">
          <ui-icon :component="headerIcon" size="20" />
          <span class="drawer-header-title">{{ headerTitle }}</span>
          <div class="drawer-history-actions">
            <ui-button
              quaternary
              circle
              size="small"
              :disabled="!sceneStore.canUndo"
              :aria-label="t('components.headerToolbar.undo')"
              @click.stop="sceneStore.undoStoryEdit()"
            >
              <template #icon><ui-icon :component="Undo2" /></template>
            </ui-button>
            <ui-button
              quaternary
              circle
              size="small"
              :disabled="!sceneStore.canRedo"
              :aria-label="t('components.headerToolbar.redo')"
              @click.stop="sceneStore.redoStoryEdit()"
            >
              <template #icon><ui-icon :component="Redo2" /></template>
            </ui-button>
          </div>
        </div>
      </template>

      <!-- 场景编辑 -->
      <div v-if="type === 'scene' && currentScene" class="editor-form">
        <div class="form-item">
          <label>{{ t('mobileNodeEditor.sceneName') }}</label>
          <SceneRename />
        </div>
        <SpeakerRevisions />
        <div class="form-item">
          <label>{{ t('mobileNodeEditor.sceneIntro') }}</label>
          <MobileTextArea
            :value="sceneStore.currentScene?.intro || ''"
            @update:value="sceneStore.updateCurrentScene({ intro: $event })"
            :title="t('mobileNodeEditor.sceneIntro')"
            :placeholder="t('mobileNodeEditor.sceneIntroPlaceholder')"
            :autosize="{ minRows: 2, maxRows: 6 }"
          />
        </div>
        <div class="form-item">
          <label>{{ t('mobileNodeEditor.sceneGuide') }}</label>
          <MobileTextArea
            :value="sceneStore.currentScene?.guide || ''"
            @update:value="sceneStore.updateCurrentScene({ guide: $event })"
            :title="t('mobileNodeEditor.sceneGuide')"
            :placeholder="t('mobileNodeEditor.sceneGuidePlaceholder')"
            :autosize="{ minRows: 2, maxRows: 6 }"
          />
        </div>
        <div class="form-item">
          <label>{{ t('mobileNodeEditor.sceneThought') }}</label>
          <MobileTextArea
            :value="sceneStore.currentScene?.thought || ''"
            @update:value="sceneStore.updateCurrentScene({ thought: $event })"
            :title="t('mobileNodeEditor.sceneThought')"
            :placeholder="t('mobileNodeEditor.sceneThoughtPlaceholder')"
            :autosize="{ minRows: 1, maxRows: 4 }"
          />
          <div v-if="!sceneStore.currentScene?.thought && scriptwriterThought" class="thought-hint">
            <ui-text depth="3" size="small">{{ t('mobileNodeEditor.lastAiThought') }}</ui-text>
            <div class="thought-preview">
              <MarkdownRenderer :content="scriptwriterThought" />
            </div>
          </div>
        </div>

        <!-- 高级配置（折叠） -->
          <details class="story-fold" v-if="sceneStore.currentScene" :key="sceneStore.currentScene.__sid">
            <summary>{{ t('studio.rules') }}</summary>
            <SceneBeats :scene="sceneStore.currentScene" @change="sceneStore.updateCurrentScene" />
          </details>
        <div class="form-actions">
          <ui-button type="primary" block @click="addDialogue">
            <template #icon><ui-icon :component="Plus" /></template>
            {{ t('mobileNodeEditor.addDialogue') }}
          </ui-button>
          <ui-popconfirm @positive-click="deleteScene" :positive-text="t('mobileNodeEditor.delete')" :negative-text="t('mobileNodeEditor.cancel')">
            <template #trigger>
              <ui-button type="error" block>
                <template #icon><ui-icon :component="Trash" /></template>
                {{ t('mobileNodeEditor.deleteScene') }}
              </ui-button>
            </template>
            <template #default>{{ t('mobileNodeEditor.confirmDeleteScene') }}</template>
          </ui-popconfirm>
        </div>
      </div>

      <!-- 对话编辑 -->
      <div v-else-if="type === 'dialogue' && isDialogueNode(currentNode)" class="editor-form">

        <div class="form-item">
          <label>{{ t('mobileNodeEditor.character') }}</label>
          <ui-select
            v-model:value="dialogueDraft.chr"
            :options="characterSelectOptions"
            :placeholder="t('mobileNodeEditor.selectCharacter')"
            filterable
            @update:value="applyDialogue"
          />
        </div>
        <div class="form-item">
          <label>{{ t('mobileNodeEditor.dialogueText') }}</label>
          <MobileTextArea
            v-model:value="dialogueDraft.txt"
            :title="t('mobileNodeEditor.dialogueText')"
            :placeholder="t('mobileNodeEditor.dialogueTextPlaceholder')"
            :autosize="{ minRows: 3, maxRows: 10 }"
            @input="applyDialogue"
          />
        </div>
        <div class="form-item">
          <label>{{ t('mobileNodeEditor.jumpToScene') }}</label>
          <ui-select
            v-model:value="dialogueDraft.next"
            :options="sceneSelectOptions"
            :placeholder="t('mobileNodeEditor.selectJumpScene')"
            clearable
            @update:value="applyDialogue"
          />
        </div>

        <!-- 行为绑定（折叠） -->
        <ui-collapse>
          <ui-collapse-item name="dialogue-act">
            <template #header>
              <ui-space align="center" :size="6">
                <ui-icon :component="Gamepad2" size="16" />
                <span class="collapse-label">{{ t('mobileNodeEditor.actBinding') }}</span>
              </ui-space>
            </template>
            <template #header-extra>
              <SparkTag v-if="currentActCount > 0" type="info" size="small">{{ currentActCount }}</SparkTag>
            </template>
            <ActEditor :node="currentNode" @change="sceneStore.updateCurrentDialogue" />
          </ui-collapse-item>
        </ui-collapse>

        <div class="form-actions">
          <ui-button type="primary" block @click="addOptionToDialogue">
            <template #icon><ui-icon :component="CirclePlus" /></template>
            {{ t('mobileNodeEditor.addOption') }}
          </ui-button>
          <ui-button block @click="addDialogueAfterCurrent">
            <template #icon><ui-icon :component="ArrowDown" /></template>
            {{ t('mobileNodeEditor.addNextDialogue') }}
          </ui-button>
          <ui-popconfirm @positive-click="deleteDialogue" :positive-text="t('mobileNodeEditor.delete')" :negative-text="t('mobileNodeEditor.cancel')">
            <template #trigger>
              <ui-button type="error" block>
                <template #icon><ui-icon :component="Trash" /></template>
                {{ t('mobileNodeEditor.deleteDialogue') }}
              </ui-button>
            </template>
            <template #default>{{ t('mobileNodeEditor.confirmDeleteDialogue') }}</template>
          </ui-popconfirm>
        </div>
      </div>

      <!-- 选项编辑 -->
      <div v-else-if="type === 'option' && isOptionNode(currentNode)" class="editor-form">
        <div class="form-item">
          <label>{{ t('mobileNodeEditor.optionText') }}</label>
          <ui-input v-model:value="optionDraft.optn" :placeholder="t('mobileNodeEditor.optionTextPlaceholder')" @input="applyOption" />
        </div>
        <div class="form-actions">
          <ui-button type="primary" block @click="addDialogueToOption">
            <template #icon><ui-icon :component="Plus" /></template>
            {{ t('mobileNodeEditor.addChildDialogue') }}
          </ui-button>
          <ui-popconfirm @positive-click="deleteOption" :positive-text="t('mobileNodeEditor.delete')" :negative-text="t('mobileNodeEditor.cancel')">
            <template #trigger>
              <ui-button type="error" block>
                <template #icon><ui-icon :component="Trash" /></template>
                {{ t('mobileNodeEditor.deleteOption') }}
              </ui-button>
            </template>
            <template #default>{{ t('mobileNodeEditor.confirmDeleteOption') }}</template>
          </ui-popconfirm>
        </div>
      </div>

      <!-- 无选中 -->
      <div v-else class="no-selection">
        <ui-empty :description="t('mobileNodeEditor.selectNode')" />
      </div>
    </ui-drawer-content>
  </ui-drawer>
</template>

<script setup lang="ts">
import { computed, reactive, watch } from 'vue';
import { UiDrawer, UiDrawerContent, UiInput, UiSelect, UiButton, UiIcon, UiCollapse, UiCollapseItem, UiPopconfirm, UiEmpty, UiSpace, UiText } from '@/components/controls';
import { ArrowDown, CircleDot, CirclePlus, Film, Gamepad2, MessageCircle, Plus, Redo2, Trash, Undo2 } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import { useSceneStore } from '../stores/sceneStore';
import { useProjectStore } from '../stores/projectStore';
import { useFileStore } from '../stores/fileStore';
import { useCharacterStore } from '../stores/characterStore';
import { useActionBindingStore } from '../stores/actionBindingStore';
import type { ArcDialogueNode, ArcOptionNode, ArcScene } from '../../services/arcParser';
import MobileTextArea from '../editors/mobile/MobileTextArea.vue';
import SparkTag from '../share/SparkTag.vue';
import MarkdownRenderer from '../share/MarkdownRenderer.vue';
import SceneRename from './SceneRename.vue';
import SpeakerRevisions from './SpeakerRevisions.vue';
import SceneBeats from './SceneBeats.vue';

import ActEditor from './ActEditor.vue';
import bus from '../../eventBus';

const { t } = useI18n();
const sceneStore = useSceneStore();
const projectStore = useProjectStore();
const fileStore = useFileStore();
const characterStore = useCharacterStore();
const actionBindingStore = useActionBindingStore();

const visible = defineModel<boolean>('show', { default: false });

const drawerHeight = computed(() => {
  if (type.value === 'scene') return '75%';
  return '65%';
});

const type = computed(() => sceneStore.selectionType);
const currentScene = computed(() => sceneStore.currentScene);
const currentNode = computed(() => sceneStore.currentNode);


const headerIcon = computed(() => {
  if (type.value === 'scene') return Film;
  if (type.value === 'dialogue') return MessageCircle;
  if (type.value === 'option') return CircleDot;
  return MessageCircle;
});

const headerTitle = computed(() => {
  if (type.value === 'scene') return t('mobileNodeEditor.sceneEdit');
  if (type.value === 'dialogue') return t('mobileNodeEditor.dialogueEdit');
  if (type.value === 'option') return t('mobileNodeEditor.optionEdit');
  return t('mobileNodeEditor.selectNode');
});

// ── 类型守卫 ──
function isDialogueNode(node: unknown): node is ArcDialogueNode {
  return !!node && typeof node === 'object' && 'id' in node && 'txt' in node;
}

function isOptionNode(node: unknown): node is ArcOptionNode {
  return !!node && typeof node === 'object' && 'optn' in node && 'dia' in node;
}

// ── 角色选项 ──
const characterSelectOptions = computed(() =>
  characterStore.list.map(c => ({
    label: c.name || `角色 ${c.id}`,
    value: c.name || String(c.id)
  }))
);

// ── 场景选项（用于 next 跳转） ──
const sceneSelectOptions = computed(() =>
  (Array.isArray(sceneStore.scriptData) ? sceneStore.scriptData : [])
    .map(s => s?.scene)
    .filter(Boolean)
    .map(name => ({ label: name, value: name }))
);

// ── 自动保存 ──
function debouncedAutoSave() {
  if (!fileStore.selectedFile?.path || !projectStore.currentProject) return;
  sceneStore.scheduleStorySave({ boundary: true });
}

const scriptwriterThought = computed(() => (sceneStore.lastScriptwriterThought || '').trim());

// ── 对话草稿 ──
const dialogueDraft = reactive<{ id: number; chr: number | string; txt: string; next: string }>({ id: 0, chr: '旁白', txt: '', next: '' });

watch(
  () => [
    sceneStore.currentNode,
    sceneStore.selectionType,
    isDialogueNode(sceneStore.currentNode) ? sceneStore.currentNode.chr : undefined,
    isDialogueNode(sceneStore.currentNode) ? sceneStore.currentNode.speaker : undefined,
  ],
  ([n]) => {
  if (sceneStore.selectionType !== 'dialogue' || !isDialogueNode(n)) return;
  dialogueDraft.id = n.id ?? 0;
  dialogueDraft.chr = n.speaker || n.chr || '旁白';
  dialogueDraft.txt = n.txt ?? '';
  dialogueDraft.next = n.next ?? '';
}, { immediate: true });

function applyDialogue() {
  sceneStore.updateCurrentDialogue({
    chr: dialogueDraft.chr,
    speaker: typeof dialogueDraft.chr === 'string' ? dialogueDraft.chr : undefined,
    txt: dialogueDraft.txt,
    next: dialogueDraft.next
  });
  debouncedAutoSave();
}

// ── 行为绑定 ──
const currentActCount = computed(() => {
  if (!isDialogueNode(sceneStore.currentNode) || sceneStore.selectionType !== 'dialogue') return 0;
  return Object.keys(sceneStore.currentNode.act || {}).length;
});

// ── 选项草稿 ──
const optionDraft = reactive({ optn: '' });

watch(() => sceneStore.currentNode, (n) => {
  if (sceneStore.selectionType !== 'option' || !isOptionNode(n)) return;
  optionDraft.optn = n.optn ?? '';
}, { immediate: true });

function applyOption() {
  sceneStore.updateCurrentOption({ optn: optionDraft.optn });
  debouncedAutoSave();
}

// ── 结构操作 ──
function nextIdFromScene(scene: ArcScene | null) {
  let max = 0;
  const dfs = (dias: ArcDialogueNode[] | undefined) => {
    dias?.forEach(d => { max = Math.max(max, Number(d.id) || 0); d.opt?.forEach(o => dfs(o.dia)); });
  };
  dfs(scene?.dia);
  return max + 1;
}

function addDialogue() {
  if (!sceneStore.currentScene) return;
  const nid = nextIdFromScene(sceneStore.currentScene);
  const node = { id: nid, chr: '旁白', speaker: '旁白', txt: t('mobileNodeEditor.newDialogueContent') };
  sceneStore.currentScene.dia = sceneStore.currentScene.dia || [];
  sceneStore.currentScene.dia.push(node);
  sceneStore.selectDialogue(node);
  debouncedAutoSave();
}

function deleteScene() {
  sceneStore.deleteCurrentScene();
  visible.value = false;
}

function addOptionToDialogue() {
  if (sceneStore.selectionType !== 'dialogue' || !isDialogueNode(sceneStore.currentNode)) return;
  const nid = nextIdFromScene(sceneStore.currentScene);
  const option: { optn: string; dia: ArcDialogueNode[]; __oid: string } = {
    optn: t('mobileNodeEditor.newOption'),
    dia: [{ id: nid, chr: '旁白', speaker: '旁白', txt: t('mobileNodeEditor.newOptionDialogue') }],
    __oid: `oid-${Date.now()}`,
  };
  sceneStore.currentNode.opt = sceneStore.currentNode.opt || [];
  sceneStore.currentNode.opt.push(option);
  sceneStore.selectOption(option, sceneStore.currentNode);
  debouncedAutoSave();
}

function addDialogueAfterCurrent() {
  if (sceneStore.selectionType !== 'dialogue' || !isDialogueNode(sceneStore.currentNode)) return;
  const nid = nextIdFromScene(sceneStore.currentScene);
  const dlg = { id: nid, chr: '旁白', speaker: '旁白', txt: '' };
  const parent = sceneStore.nodeParent;
  if (isOptionNode(parent) && Array.isArray(parent.dia)) {
    const arr = parent.dia;
    const idx = arr.indexOf(sceneStore.currentNode);
    if (idx >= 0) arr.splice(idx + 1, 0, dlg); else arr.push(dlg);
    sceneStore.selectDialogue(dlg, parent);
  } else if (sceneStore.currentScene?.dia) {
    const arr = sceneStore.currentScene.dia;
    const idx = arr.indexOf(sceneStore.currentNode);
    if (idx >= 0) arr.splice(idx + 1, 0, dlg); else arr.push(dlg);
    sceneStore.selectDialogue(dlg, null);
  }
  debouncedAutoSave();
}

function deleteDialogue() {
  if (sceneStore.selectionType !== 'dialogue' || !isDialogueNode(sceneStore.currentNode)) return;
  const node = sceneStore.currentNode;
  const parent = sceneStore.nodeParent;
  if (isOptionNode(parent) && Array.isArray(parent.dia)) {
    const idx = parent.dia.indexOf(node);
    if (idx >= 0) parent.dia.splice(idx, 1);
    sceneStore.selectOption(parent, sceneStore.nodeParent || parent);
  } else if (sceneStore.currentScene?.dia) {
    const idx = sceneStore.currentScene.dia.indexOf(node);
    if (idx >= 0) sceneStore.currentScene.dia.splice(idx, 1);
    sceneStore.selectScene(sceneStore.currentScene);
  }
  visible.value = false;
  debouncedAutoSave();
}

function addDialogueToOption() {
  if (sceneStore.selectionType !== 'option' || !isOptionNode(sceneStore.currentNode)) return;
  const nid = nextIdFromScene(sceneStore.currentScene);
  const dlg = { id: nid, chr: '旁白', speaker: '旁白', txt: t('mobileNodeEditor.newDialogue') };
  sceneStore.currentNode.dia = sceneStore.currentNode.dia || [];
  sceneStore.currentNode.dia.push(dlg);
  sceneStore.selectDialogue(dlg, sceneStore.currentNode);
  debouncedAutoSave();
}

function deleteOption() {
  if (sceneStore.selectionType !== 'option' || !isOptionNode(sceneStore.currentNode)) return;
  const option = sceneStore.currentNode;
  const parent = sceneStore.nodeParent;
  if (isDialogueNode(parent) && parent.opt) {
    const idx = parent.opt.indexOf(option);
    if (idx >= 0) parent.opt.splice(idx, 1);
    if (parent.opt.length === 0) delete parent.opt;
    sceneStore.selectDialogue(parent, null);
  }
  visible.value = false;
  debouncedAutoSave();
}

// ── 加载角色和 action bindings ──
watch(() => projectStore.currentProject, (proj) => {
  if (proj) {
    characterStore.load(proj);
    actionBindingStore.load(proj);
  }
}, { immediate: true });
</script>

<style scoped>
.story-fold { padding:12px 0; border-top:1px solid var(--spark-border); }
.story-fold > summary { cursor:pointer; font-size:16px; color:var(--spark-primary); padding:5px 0; }
.references { display:flex; flex-wrap:wrap; gap:8px 16px; margin:12px 0; }
.drawer-header-inner {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
  font-size: var(--spark-fs-md);
}

.drawer-header-title {
  min-width: 0;
  flex: 1;
}

.drawer-history-actions {
  display: flex;
  flex: 0 0 auto;
  gap: 2px;
}

.editor-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding-bottom: 40px;
}

.form-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-item label {
  font-size: var(--spark-fs-sm);
  font-weight: 600;
  color: var(--spark-text-muted);
}

.form-item.inline {
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
}

.form-item.inline label {
  margin: 0;
}

.collapse-label {
  font-size: var(--spark-fs-sm);
  font-weight: 500;
}

.thought-hint {
  margin-top: 6px;
  opacity: 0.8;
}

.thought-preview {
  padding: 8px;
  background: rgba(0,0,0,0.04);
  border-radius: 6px;
  margin-top: 4px;
  font-size: var(--spark-fs-xs);
  max-height: 120px;
  overflow-y: auto;
}

.form-actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 8px;
}

.no-selection {
  padding: 40px 0;
}
</style>
