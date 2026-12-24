<template>
  <div class="tree-node-wrapper">
    <ui-card
      class="tree-node dialogue-node dialogue-handle" 
      :class="{ selected: isSelected, 'narrator-node': characterName === '旁白' }" 
      size="small"
      hoverable
      @click.stop="$emit('select', node, parent)"
    >
      <div class="node-content">
        <div class="node-title">
          <ui-text strong>ID: {{ node.id }}</ui-text>
          <ui-text depth="3" v-if="characterName === '旁白'"> [旁白]</ui-text>
          <ui-text depth="3" v-else> | 角色: {{ characterName }}</ui-text>
        </div>
        <div class="node-preview">
          <ui-ellipsis :line-clamp="2">{{ node.txt }}</ui-ellipsis>
        </div>
        <ui-space v-if="hasAnyBadge" size="small" class="badges">
          <ui-tag v-if="node.opt?.length" type="success" size="small" :bordered="false">
            选项: {{ node.opt.length }}
          </ui-tag>
          <ui-tooltip v-for="(val, key) in node.act" :key="key" trigger="hover">
            <template #trigger>
              <ui-tag type="warning" size="small" :bordered="false">
                {{ key }}
              </ui-tag>
            </template>
            {{ Array.isArray(val) ? val.join(', ') : val }}
          </ui-tooltip>
          <ui-tooltip v-for="badge in presentationBadges" :key="badge.key" trigger="hover">
            <template #trigger>
              <ui-tag type="info" size="small" :bordered="false" class="presentation-badge">
                {{ badge.label }}
              </ui-tag>
            </template>
            {{ badge.value }}
          </ui-tooltip>
          <ui-button
            v-if="isSelected"
            size="tiny" 
            type="warning" 
            ghost 
            circle
            @click.stop="$emit('add-act', node)"
          >
            <template #icon>+</template>
          </ui-button>
          <ui-tag v-if="node.next" type="info" size="small" :bordered="false">
            跳转至: {{ node.next }}
          </ui-tag>
        </ui-space>
      </div>
    </ui-card>

    <Draggable
      v-if="node.opt?.length"
      class="node-children options-list"
      v-model="node.opt"
      item-key="__oid"
      :group="{ name: 'options-' + node.id, pull: false, put: false }"
      :animation="150"
      handle=".option-handle"
      @end="$emit('drag-end', $event, node)"
    >
      <template #item="{ element: o }">
        <div class="tree-node-wrapper">
          <ui-card
            class="tree-node option-node option-handle" 
            :class="{ selected: isSelectedOption(o) }" 
            size="small"
            hoverable
            @click.stop="$emit('select-option', o, node)"
          >
            <div class="node-content">
              <div class="node-title">
                <ui-text type="success" strong><ui-icon style="vertical-align: -0.15em; margin-right: 2px;"><GitBranch /></ui-icon>选项: {{ o.optn }}</ui-text>
              </div>
            </div>
          </ui-card>
          
          <Draggable
            v-if="o.dia?.length"
            class="node-children"
            v-model="o.dia"
            item-key="id"
            :group="{ name: 'child-' + getOptionKey(o), pull: false, put: false }"
            :animation="150"
            handle=".dialogue-handle"
            @end="$emit('drag-end', $event, o)"
          >
            <template #item="{ element: sd }">
              <DialogueNode 
                :node="sd" 
                :parent="o"
                :selected-node="selectedNode"
                :selection-type="selectionType"
                :character-map="characterMap"
                @select="(n, p) => $emit('select', n, p)"
                @select-option="(opt, n) => $emit('select-option', opt, n)"
                @drag-end="(e, target) => $emit('drag-end', e, target)"
                @add-act="(n) => $emit('add-act', n)"
              />
            </template>
          </Draggable>
        </div>
      </template>
    </Draggable>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiCard, UiText, UiTag, UiSpace, UiEllipsis, UiButton, UiIcon, UiTooltip } from '@/components/controls';
import { GitBranch } from '@lucide/vue';
import Draggable from 'vuedraggable';

type DialogueOption = {
  optn?: string | number;
  dia?: DialogueNodeData[];
  [key: string]: unknown;
};

type DialogueNodeData = {
  id?: string | number;
  txt?: string;
  chr?: string | number;
  speaker?: string;
  opt?: DialogueOption[];
  act?: Record<string, unknown>;
  presentation?: Record<string, unknown>;
  next?: string | number;
  [key: string]: unknown;
};

const props = defineProps<{
  node: DialogueNodeData;
  parent?: Record<string, unknown> | null;
  selectedNode?: unknown;
  selectionType?: string;
  characterMap?: Record<string | number, string>;
}>();

defineEmits(['select', 'select-option', 'drag-end', 'add-act']);
const { t } = useI18n();

const characterName = computed(() => {
  if (props.node.speaker) return props.node.speaker;
  if (props.node.chr === '旁白' || Number(props.node.chr) === -1) return '旁白';
  if (typeof props.node.chr === 'string' && Number.isNaN(Number(props.node.chr))) return props.node.chr;
  const name = props.characterMap?.[Number(props.node.chr)];
  return name || props.node.chr || '';
});

const isSelected = computed(() => props.selectionType === 'dialogue' && props.selectedNode === props.node);
const isSelectedOption = (o: DialogueOption) => props.selectionType === 'option' && props.selectedNode === o;
const presentationBadges = computed(() => {
  const cue = (props.node.show || props.node.presentation || {}) as Record<string, any>;
  const badges: Array<{ key: string; label: string; value: string }> = [];
  const bg = normalizePresentationValue(cue.bg);
  const sprite = normalizePresentationValue(cue.sprite);
  const illustrationPrompt = normalizePresentationValue(cue.img ?? cue.illustration_prompt);
  const illustration = normalizePresentationValue(cue.illustration);
  const illustrationPending = normalizePresentationValue(cue.pending ?? cue.illustration_pending).toLowerCase() === 'true';
  if (bg) badges.push({ key: 'bg', label: 'BG', value: bg });
  if (sprite) badges.push({ key: 'sprite', label: t('nodeEditor.presentation.spriteBadge'), value: sprite });
  if (illustration) badges.push({ key: 'illustration', label: t('nodeEditor.presentation.illustrationBadge'), value: illustration });
  else if (illustrationPrompt) badges.push({ key: 'img', label: t('nodeEditor.presentation.illustrationPlannedBadge'), value: illustrationPrompt });
  else if (illustrationPending) badges.push({ key: 'pending', label: t('nodeEditor.presentation.illustrationPendingBadge'), value: t('nodeEditor.presentation.illustrationPending') });
  return badges;
});
const hasAnyBadge = computed(() => (props.node?.opt?.length) || (props.node?.act && Object.keys(props.node.act).length) || presentationBadges.value.length || props.node?.next);

function normalizePresentationValue(value: unknown): string {
  const raw = Array.isArray(value) ? value[0] : value;
  return typeof raw === 'string' ? raw.trim() : '';
}

const getOptionKey = (option: DialogueOption) => {
  const optionList = Array.isArray(props.node.opt) ? props.node.opt : [];
  const idx = optionList.indexOf(option);
  return `${props.node.id}-${idx}-${option.optn || 'opt'}`;
};
</script>

<style scoped>
.tree-node-wrapper {
  transition: background-color 0.3s;
  margin: 8px 0;
}

.tree-node {
  cursor: pointer;
  transition: all 0.2s;
  position: relative;
  box-shadow: 0 0 0 1px var(--spark-border);
  background-color: var(--spark-panel-bg);
  color: var(--spark-text);
}

.dialogue-node {
  border-left: 3px solid var(--node-dialogue);
}

.option-node {
  border-left: 3px solid var(--node-option);
  margin-left: 20px;
}

.tree-node.selected {
  box-shadow: 0 0 0 2px var(--node-border-selected) !important;
  background-color: var(--spark-primary-glow);
  z-index: 1;
}

.tree-node:hover {
  box-shadow: 0 0 0 1px var(--node-border-selected);
}

.tree-node:deep(.ui-card-content) {
  padding: 8px 12px !important;
}

.node-children {
  margin-left: 30px;
  position: relative;
}

/* 递归层级的虚线连接 */
.node-children::before {
  content: '';
  position: absolute;
  top: 0;
  left: -15px;
  height: 100%;
  border-left: 1px dashed rgba(128, 128, 128, 0.3);
}

.node-title {
  font-weight: bold;
  margin-bottom: 4px;
  color: var(--spark-primary);
}

.node-preview {
  margin-top: 4px;
  line-height: 1.4;
  opacity: 0.95;
  color: var(--spark-text);
}

.narrator-node {
  background-color: color-mix(in srgb, var(--spark-primary) 8%, transparent) !important;
}

.badges {
  margin-top: 8px;
}

.presentation-badge {
  opacity: 0.82;
}

/* 拖拽态样式 */
.sortable-ghost {
  opacity: 0.3;
  background: rgba(52, 152, 219, 0.1);
}
.sortable-drag {
  opacity: 0.8;
  transform: rotate(2deg);
}

:global(body.dark-mode) .node-preview {
  opacity: 1;
}
</style>
