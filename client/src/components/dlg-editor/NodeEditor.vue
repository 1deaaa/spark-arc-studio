<template>
  <div id="node-editor" class="right-panel-section">
    <ui-card
      :title="title" 
      :segmented="{ content: true }" 
      :bordered="false"
      size="small"
    >
      <template #header-extra>
        <ui-icon
          :component="editorType === 'scene' ? Film : editorType === 'dialogue' ? MessageCircle : editorType === 'option' ? CircleDot : CircleHelp"
          size="18" 
        />
      </template>

      <div id="node-editor-content">
        <!-- 场景编辑器 -->
        <ui-form v-if="editorType === 'scene'" label-placement="top" size="medium">
          <ui-form-item :label="t('nodeEditor.sceneName')">
            <SceneRename />
          </ui-form-item>
          <SpeakerRevisions />


          <ui-form-item :label="t('nodeEditor.sceneGuide')">
            <ui-input
              id="scene-guide"
              :value="sceneStore.currentScene?.guide || ''"
              @update:value="sceneStore.updateCurrentScene({ guide: $event })"
              clearable
              :placeholder="t('nodeEditor.sceneGuidePlaceholder')"
            />
          </ui-form-item>

          <ui-form-item :label="t('nodeEditor.sceneIntro')">
            <ui-input
              id="scene-intro"
              :value="sceneStore.currentScene?.intro || ''"
              @update:value="sceneStore.updateCurrentScene({ intro: $event })"
              type="textarea"
              :autosize="{ minRows: 3, maxRows: 8 }"
              :placeholder="t('nodeEditor.sceneIntroPlaceholder')"
            />
          </ui-form-item>



          <details class="story-fold">
            <summary>{{ t('nodeEditor.sceneThought') }}</summary>
            <ui-input
              :value="sceneStore.currentScene?.thought || ''"
              @update:value="sceneStore.updateCurrentScene({ thought: $event })"
              type="textarea"
              :autosize="{ minRows: 2, maxRows: 10 }"
              :placeholder="t('nodeEditor.sceneThoughtPlaceholder')"
            />
            <div v-if="!sceneStore.currentScene?.thought && scriptwriterThought" class="thought-hint" style="margin-top: 8px; opacity: 0.8;">
              <ui-text depth="3" size="small">{{ t('nodeEditor.latestAiThought') }}</ui-text>
              <div style="padding: 8px; background: rgba(0,0,0,0.05); border-radius: 4px; margin-top: 4px; font-size: var(--spark-fs-xs);">
                <MarkdownRenderer :content="scriptwriterThought" />
              </div>
            </div>
          </details>

          <ui-space vertical style="width: 100%" :size="8">
            <ui-button type="primary" @click="addDialogue" block strong>
              <template #icon>
                <ui-icon :component="Plus" />
              </template>
              {{ t('nodeEditor.addDialogue') }}
            </ui-button>
            </ui-space>
          <details class="story-fold" v-if="sceneStore.currentScene" :key="sceneStore.currentScene.__sid">
            <summary>{{ t('studio.rules') }}</summary>
            <SceneBeats :scene="sceneStore.currentScene" @change="sceneStore.updateCurrentScene" />
          </details>
          <details class="story-fold">
            <summary>{{ t('studio.manage') }}</summary>
            <div class="references"><ArcObjectReferences /><ArcRecut /></div>
          <ui-popconfirm
              @positive-click="deleteScene"
              :positive-text="t('nodeEditor.delete')"
              :negative-text="t('nodeEditor.cancel')"
            >
              <template #trigger>
                <ui-button type="error" block>
                  <template #icon>
                    <ui-icon :component="Trash" />
                  </template>
                  {{ t('nodeEditor.deleteScene') }}
                </ui-button>
              </template>
              <template #default>
                {{ t('nodeEditor.confirmDeleteScene') }}
              </template>
            </ui-popconfirm>
          </details>
        </ui-form>

        <!-- 对话编辑器 -->
        <ui-form v-else-if="editorType === 'dialogue'" label-placement="top" size="medium">
          <ui-form-item :label="t('nodeEditor.character')">
            <ui-select
              id="dialogue-chr"
              v-model:value="dialogueDraft.chr"
              @update:value="applyDialogue"
              :placeholder="t('nodeEditor.selectCharacter')"
              filterable
              :options="characterSelectOptions"
            />
          </ui-form-item>

          <ui-form-item :label="t('nodeEditor.dialogueText')">
            <ui-input
              id="dialogue-txt" 
              v-model:value="dialogueDraft.txt" 
              type="textarea"
              :autosize="{ minRows: 5, maxRows: 12 }"
              @input="applyDialogue" 
              @keydown.enter.prevent="onEnterAddNextDialogue"
              :placeholder="t('nodeEditor.dialogueTextPlaceholder')"
            />
          </ui-form-item>

          <ui-form-item :label="t('nodeEditor.jumpToScene')">
            <ui-select
              id="dialogue-next"
              v-model:value="dialogueDraft.next"
              @update:value="applyDialogue"
              :placeholder="t('nodeEditor.selectJumpScene')"
              filterable
              clearable
              :options="sceneSelectOptions"
            />
          </ui-form-item>

          <!-- 演出画面配置与生图整合模块（背景、立绘、插图、唯一演出构思） -->
          <details class="story-fold">
            <summary>{{ t('studio.picture') }}</summary>
            <NodePresentationSection />
          </details>

          <ui-divider />

          <ui-space vertical style="width: 100%" :size="8">
            <ui-button @click="addOptionToDialogue" block>
              <template #icon>
                <ui-icon :component="CirclePlus" />
              </template>
              {{ t('nodeEditor.addOption') }}
            </ui-button>
            <ui-button @click="addDialogueAfterCurrent" block>
              <template #icon>
                <ui-icon :component="ArrowDown" />
              </template>
              {{ t('nodeEditor.addNextDialogue') }}
            </ui-button>
            <ui-popconfirm
              @positive-click="deleteDialogue"
              :positive-text="t('nodeEditor.delete')"
              :negative-text="t('nodeEditor.cancel')"
            >
              <template #trigger>
                <ui-button type="error" block>
                  <template #icon>
                    <ui-icon :component="Trash" />
                  </template>
                  {{ t('nodeEditor.deleteDialogue') }}
                </ui-button>
              </template>
              <template #default>
                {{ t('nodeEditor.confirmDeleteDialogue') }}
              </template>
            </ui-popconfirm>
          </ui-space>
        </ui-form>

        <!-- 选项编辑器 -->
        <ui-form v-else-if="editorType === 'option'" label-placement="top" size="medium">
          <ui-form-item :label="t('nodeEditor.optionText')">
            <ui-input
              id="option-text" 
              v-model:value="optionDraft.optn" 
              @input="applyOption"
              clearable
              :placeholder="t('nodeEditor.optionTextPlaceholder')"
            />
          </ui-form-item>

          <ui-space vertical style="width: 100%" :size="8">
            <ui-button type="primary" @click="addDialogueToOption" block strong>
              <template #icon>
                <ui-icon :component="Plus" />
              </template>
              {{ t('nodeEditor.addChildDialogue') }}
            </ui-button>
            <ui-popconfirm
              @positive-click="deleteOption"
              :positive-text="t('nodeEditor.delete')"
              :negative-text="t('nodeEditor.cancel')"
            >
              <template #trigger>
                <ui-button type="error" block>
                  <template #icon>
                    <ui-icon :component="Trash" />
                  </template>
                  {{ t('nodeEditor.deleteOption') }}
                </ui-button>
              </template>
              <template #default>
                {{ t('nodeEditor.confirmDeleteOption') }}
              </template>
            </ui-popconfirm>
          </ui-space>
        </ui-form>

        <div v-else class="no-selection">
          <ui-empty :description="t('nodeEditor.selectNode')" />
        </div>
      </div>
    </ui-card>
  </div>
  
</template>

<script setup lang="ts">
import SceneRename from './SceneRename.vue';
import SpeakerRevisions from './SpeakerRevisions.vue';
import ArcObjectReferences from './ArcObjectReferences.vue';
import ArcRecut from './ArcRecut.vue';
import { computed, reactive, watch, onMounted, onBeforeUnmount } from 'vue';
import { UiCard, UiForm, UiFormItem, UiInput, UiSelect, UiButton, UiIcon, UiDivider, UiSpace, UiPopconfirm, UiEmpty, UiText } from '@/components/controls';
import { ArrowDown, CircleDot, CircleHelp, CirclePlus, Film, MessageCircle, Plus, Trash } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import bus from '@/eventBus';
import SceneBeats from './SceneBeats.vue';

import NodePresentationSection from './NodePresentationSection.vue';
import { useSceneStore } from '@/components/stores/sceneStore';
import { useProjectStore } from '@/components/stores/projectStore';
import { useFileStore } from '@/components/stores/fileStore';
import { useCharacterStore } from '@/components/stores/characterStore';
import { useActionBindingStore } from '@/components/stores/actionBindingStore';
import MarkdownRenderer from '@/components/share/MarkdownRenderer.vue';
import type { ArcDialogueNode, ArcOptionNode } from '@/services/arcParser';


const { t } = useI18n();
const sceneStore = useSceneStore();
const projectStore = useProjectStore();
const fileStore = useFileStore();
const characterStore = useCharacterStore();
const actionBindingStore = useActionBindingStore();
const characterOptions = computed(() => characterStore.list);

function isDialogueNode(node: unknown): node is ArcDialogueNode {
  return !!node && typeof node === 'object' && 'id' in node && 'txt' in node;
}

function isOptionNode(node: unknown): node is ArcOptionNode {
  return !!node && typeof node === 'object' && 'optn' in node && 'dia' in node;
}


// 角色选项（Naive UI format）
const characterSelectOptions = computed(() => 
  characterOptions.value.map(c => ({
    label: c.name || t('nodeEditor.characterFallback', { id: c.id }),
    value: c.name || String(c.id)
  }))
);

// 场景选项（Naive UI format）
const sceneSelectOptions = computed(() => 
  (Array.isArray(sceneStore.scriptData) ? sceneStore.scriptData : [])
    .map(s => s?.scene)
    .filter(Boolean)
    .map(name => ({ label: name, value: name }))
);
function debouncedAutoSave() {
  if (!fileStore.selectedFile?.path || !projectStore.currentProject) return;
  sceneStore.scheduleStorySave({ boundary: true });
}

const type = computed(() => sceneStore.selectionType);
const editorType = computed<'' | 'scene' | 'dialogue' | 'option'>(() => {
  if (type.value === 'scene' && sceneStore.currentScene) return 'scene';
  if (type.value === 'dialogue' && isDialogueNode(sceneStore.currentNode)) return 'dialogue';
  if (type.value === 'option' && isOptionNode(sceneStore.currentNode)) return 'option';
  return '';
});
const title = computed(() => {
  if (editorType.value === 'scene') return t('nodeEditor.sceneEdit');
  if (editorType.value === 'dialogue') return t('nodeEditor.dialogueEdit');
  if (editorType.value === 'option') return t('nodeEditor.optionEdit');
  return t('nodeEditor.selectNode');
});

const scriptwriterThought = computed(() => (sceneStore.lastScriptwriterThought || '').trim());

function addDialogue() {
  if (!sceneStore.currentScene) return;
  const nextId = (() => {
    // 计算场景内最大 id + 1
    let max = 0;
    const dfs = (dias) => {
      dias?.forEach(d => { max = Math.max(max, Number(d.id) || 0); d.opt?.forEach(o => dfs(o.dia)); });
    };
    dfs(sceneStore.currentScene.dia);
    return max + 1;
  })();
  const node = { id: nextId, chr: '旁白', speaker: '旁白', txt: '新对话内容' };
    sceneStore.currentScene.dia = sceneStore.currentScene.dia || [];
    sceneStore.currentScene.dia.push(node);
    sceneStore.selectDialogue(node);
    debouncedAutoSave();
  }
function deleteScene() { sceneStore.deleteCurrentScene(); }

// 对话草稿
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
    next: dialogueDraft.next,
  });
  debouncedAutoSave();
}

// 选项草稿
const optionDraft = reactive({ optn: '' });
watch(() => sceneStore.currentNode, (n) => {
  if (sceneStore.selectionType !== 'option' || !isOptionNode(n)) return;
  optionDraft.optn = n.optn ?? '';
}, { immediate: true });

function applyOption() { sceneStore.updateCurrentOption({ optn: optionDraft.optn }); }
watch(() => optionDraft.optn, () => { if (sceneStore.selectionType === 'option') debouncedAutoSave(); });

// 结构操作：与旧前端功能对齐
function nextIdFromScene(scene) {
  let max = 0;
  const dfs = (dias) => dias?.forEach(d => { max = Math.max(max, Number(d.id) || 0); d.opt?.forEach(o => dfs(o.dia)); });
  dfs(scene?.dia);
  return max + 1;
}
function addOptionToDialogue() {
  if (sceneStore.selectionType !== 'dialogue' || !isDialogueNode(sceneStore.currentNode)) return;
  const option: { optn: string; dia: Array<{ id: number; chr: number | string; speaker?: string; txt: string }>; __oid: string } = {
    optn: '新选项',
    dia: [],
    __oid: `oid-${Date.now()}`,
  };
  sceneStore.currentNode.opt = sceneStore.currentNode.opt || [];
  // 默认给选项加一个子对话，便于继续编写
  const nid = nextIdFromScene(sceneStore.currentScene);
  option.dia.push({ id: nid, chr: '旁白', speaker: '旁白', txt: '新选项对话内容' });
  sceneStore.currentNode.opt.push(option);
  sceneStore.selectOption(option, sceneStore.currentNode);
  debouncedAutoSave();
}

function deleteDialogue() {
  if (sceneStore.selectionType !== 'dialogue' || !isDialogueNode(sceneStore.currentNode)) return;
  const node = sceneStore.currentNode;
  const parent = sceneStore.nodeParent; // 若存在则为所属选项
  if (isOptionNode(parent) && Array.isArray(parent.dia)) {
    const idx = parent.dia.indexOf(node);
    if (idx >= 0) parent.dia.splice(idx, 1);
    sceneStore.selectOption(parent, sceneStore.nodeParent || parent); // 回到父选项
  } else if (sceneStore.currentScene?.dia) {
    const idx = sceneStore.currentScene.dia.indexOf(node);
    if (idx >= 0) sceneStore.currentScene.dia.splice(idx, 1);
    sceneStore.selectScene(sceneStore.currentScene);
  }
  debouncedAutoSave();
}

function addDialogueToOption() {
  if (sceneStore.selectionType !== 'option' || !isOptionNode(sceneStore.currentNode)) return;
  const nid = nextIdFromScene(sceneStore.currentScene);
  const dlg = { id: nid, chr: '旁白', speaker: '旁白', txt: '新对话' };
  sceneStore.currentNode.dia = sceneStore.currentNode.dia || [];
  sceneStore.currentNode.dia.push(dlg);
  sceneStore.selectDialogue(dlg, sceneStore.currentNode);
  debouncedAutoSave();
}

function deleteOption() {
  if (sceneStore.selectionType !== 'option' || !isOptionNode(sceneStore.currentNode)) return;
  const option = sceneStore.currentNode;
  const parent = sceneStore.nodeParent; // 父对话
  if (isDialogueNode(parent) && parent.opt) {
    const idx = parent.opt.indexOf(option);
    if (idx >= 0) parent.opt.splice(idx, 1);
    if (parent.opt.length === 0) delete parent.opt;
    sceneStore.selectDialogue(parent, null);
  }
  debouncedAutoSave();
}

// 在当前对话节点后面添加一个新的对话并选中
function addDialogueAfterCurrent() {
  if (sceneStore.selectionType !== 'dialogue' || !isDialogueNode(sceneStore.currentNode)) return;
  const nid = nextIdFromScene(sceneStore.currentScene);
  const dlg = { id: nid, chr: '旁白', speaker: '旁白', txt: '' };
  const parent = sceneStore.nodeParent; // 如果存在则为选项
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

function onEnterAddNextDialogue() {
  // 已通过 .prevent 阻止换行，这里直接添加下一对话
  addDialogueAfterCurrent();
}

// 监听 AI 面板生成文本的追加事件，只更新编辑器草稿与 store
function onAiAppend(e) {
  if (sceneStore.selectionType !== 'dialogue') return;
  const chunk = e?.chunk ?? '';
  dialogueDraft.txt = (dialogueDraft.txt || '') + chunk;
  applyDialogue();
}

onMounted(() => {
  bus.on('ai-append-text', onAiAppend);
  // 确保加载角色列表
  characterStore.load(projectStore.currentProject);
  // 加载 action bindings（供 ActEditor 动态预设使用）
  actionBindingStore.load(projectStore.currentProject);
});
onBeforeUnmount(() => {
  bus.off('ai-append-text', onAiAppend);
});

// 切换项目时重新加载 action bindings
watch(
  () => projectStore.currentProject,
  (proj) => {
    if (proj) actionBindingStore.load(proj);
  }
);

</script>

<style scoped>
.story-fold { padding:12px 0; border-top:1px solid var(--spark-border); }
.story-fold > summary { cursor:pointer; font-size:16px; color:var(--spark-primary); padding:5px 0; }
.references { display:flex; flex-wrap:wrap; gap:8px 16px; margin:12px 0; }
.right-panel-section {
  padding: 0;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

/* 让 n-card 本体填满右侧面板（flex 子项必须用 flex: 1 而非 height: 100%） */
#node-editor :deep(.ui-card) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

/* 让 n-card header 固定，content 区域可滚动 */
#node-editor :deep(.ui-card-content) {
  flex: 1;
  overflow-y: auto;
  min-height: 0;
}

/* 内容区域底部留白，防止内容被滚动条遮住 */
#node-editor-content {
  padding: 4px 0 20px;
}

#node-editor :deep(.ui-card-header__main) {
  font-weight: 700;
}

#node-editor :deep(.ui-form) {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

#node-editor :deep(.ui-form-item) {
  margin:0; padding:3px 0; border:0; background:transparent;
}
#node-editor-content { padding-inline:6px; }
#node-editor :deep(.ui-form-item-label) { color:var(--spark-text-muted); font-size:14px; }
#node-editor :deep(.ui-form-item-label) {
  padding-bottom: 6px !important;
}

#node-editor :deep(.ui-form-item-feedback-wrapper) {
  min-height: 0;
}

#node-editor :deep(.ui-collapse-item) {
  overflow: hidden;
  border: 1px solid color-mix(in srgb, var(--spark-border), transparent 6%);
  border-radius: 14px;
  background: color-mix(in srgb, var(--spark-panel-bg), var(--spark-primary) 2%);
}

#node-editor :deep(.ui-collapse-item__header) {
  padding: 10px 12px;
}

#node-editor :deep(.ui-collapse-item__content-inner) {
  padding: 0 12px 12px;
}

.action-item {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
}
.action-item :deep(.ui-input) {
  flex: 1;
}
.no-selection {
  padding: 20px 0;
}

/* Unity 配置区：collapse 标题横向排列，窄宽度下不压缩 */
.unity-collapse-title {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: var(--spark-fs-sm);
  font-weight: 500;
  white-space: nowrap;
}

.presentation-cue-panel {
  width: 100%;
  min-width: 0;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.toolbox-toggle-btn {
  font-size: var(--spark-fs-xs, 12px);
  border-radius: 6px;
  transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
  color: var(--spark-text-muted);
}

.toolbox-toggle-btn:hover {
  color: var(--spark-primary);
  background: color-mix(in srgb, var(--spark-primary) 10%, transparent);
}

.toolbox-toggle-btn.is-active {
  color: var(--spark-primary);
  background: color-mix(in srgb, var(--spark-primary) 16%, transparent);
  font-weight: 600;
}
</style>
