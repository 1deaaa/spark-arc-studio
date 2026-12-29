<template>
  <div class="worldview-workbench" :class="{ auditing: links.issues.length }">
    <!-- 顶部工作台状态与主操作栏 -->
    <header class="workbench-toolbar">
      <div class="workbench-summary">
        <div class="workbench-brand-icon">
          <ui-icon :component="Sparkles" />
        </div>
        <div class="workbench-title-group">
          <span class="workbench-title">{{ t('components.lorebookEditor.worldviewWorkbench') }}</span>
          <span class="section-count-badge">{{ t('components.lorebookEditor.sectionCount', { count: visibleSections.length }) }}</span>
        </div>
      </div>
      <div class="workbench-actions">
        <div class="save-state-pill" :class="`is-${saveStatus}`">
          <span class="save-state-dot" />
          <span class="save-state-text">{{ saveStatusLabel }}</span>
        </div>
        <SeriesWorldDialog :project="project" :source="modelValue" :sections="visibleSections" :active="activeSectionIndex"
          :busy="saveStatus==='saving'" @apply="emitValue" />
        <ui-dropdown :options="templateOptions" trigger="click" @select="addTemplateSection">
          <ui-button size="small" type="primary" class="add-module-btn">
            <template #icon><ui-icon :component="Plus" /></template>
            {{ t('components.lorebookEditor.addModule') }}
          </ui-button>
        </ui-dropdown>
      </div>
    </header>

    <details v-if="links.issues.length" ref="audit" class="world-audit">
      <summary>{{ t('worldAudit.title',{n:links.issues.length}) }}</summary>
      <button v-for="issue in links.issues" type="button" :key="issue.section+'-'+issue.line"
        @click="visitIssue(issue.section,issue.line)">
        <b>{{ visibleSections[issue.section].title }}</b> · {{ issue.name }} → {{ issue.value }}
        <small>{{ t('worldCard.'+issue.reason) }}</small>
      </button>
    </details>
    <div
      ref="main"
      class="workbench-main"
      :style="{ gridTemplateColumns: `${railWidth}px 1px minmax(0, 1fr)` }"
    >
      <!-- 左侧世界观架构导航轨 (Atlas Navigator) -->
      <nav
        class="section-rail"
        :aria-label="t('components.lorebookEditor.sectionNavigation')"
      >
        <div class="section-rail-header">
          <span class="rail-title">{{t('components.lorebookEditor.sectionNavigation')}}</span>
        </div>
        <div class="section-rail-list">
          <button
            v-for="section in visibleSections"
            :key="`${section.index}-${section.title}`"
            type="button"
            class="section-nav-item"
            :class="{ active: section.index === activeSectionIndex }"
            @click="activeSectionIndex = section.index"
          >

            <div class="section-nav-index-box">
              <span class="section-nav-index-num">{{ formatIndex(section.index + 1) }}</span>
            </div>
            <div class="section-nav-copy">
              <strong class="section-nav-title">{{ section.title || t('components.lorebookEditor.legacySection') }}</strong>
              <div class="section-nav-meta">
                <span class="section-nav-tag">{{ sectionSummary(section) }}</span>
              </div>
            </div>
          </button>
        </div>
      </nav>

      <!-- 极简 1px 拖拽分割线 (Slim Resizer Divider) -->
      <div
        class="workbench-resizer"
        :class="{ 'is-active': isResizingRail }"
        title="拖拽调整侧栏宽度，双击恢复默认"
        @mousedown="onResizerMouseDown"
        @dblclick="onResizerDblClick"
      />

      <!-- 右侧工作台画布与属性视窗 (Inspector & Canvas) -->
      <section v-if="activeSection" class="section-editor">
        <!-- 模块头部：无缝大标题与集成操作胶囊 -->
        <div class="section-editor-header">
          <div class="section-heading-copy">
            <div class="section-title-wrap">
              <WorldRename v-if="references.length" :key="activeSection.index"
                :source="modelValue" :sections="visibleSections" :target="activeSection"
                :references="references" :links="links" @apply="emitValue" />
              <input
                v-else-if="!activeSection.legacy"
                :value="activeSection.title"
                class="section-title-hero-input"
                :placeholder="t('components.lorebookEditor.sectionTitlePlaceholder')"
                @input="e => updateSectionTitle((e.target as HTMLInputElement).value)"
              />
              <span v-else class="section-title-hero-text">{{ t('components.lorebookEditor.legacySection') }}</span>
              <slot name="trial" :section="activeSection" />
            </div>
            <p class="section-hint-text">
              <span class="hint-meta-dot" />
              <span>{{ activeSectionMetaText }}</span>
            </p>
          </div>

          <div v-if="!activeSection.legacy" class="section-header-actions-capsule">
            <ui-tooltip trigger="hover">
              <template #trigger>
                <button
                  type="button"
                  class="action-capsule-btn"
                  :disabled="!canMoveUp"
                  @click="moveSection(-1)"
                >
                  <ui-icon :component="ArrowUp" />
                </button>
              </template>
              {{ t('components.lorebookEditor.moveSectionUp') }}
            </ui-tooltip>
            <ui-tooltip trigger="hover">
              <template #trigger>
                <button
                  type="button"
                  class="action-capsule-btn"
                  :disabled="!canMoveDown"
                  @click="moveSection(1)"
                >
                  <ui-icon :component="ArrowDown" />
                </button>
              </template>
              {{ t('components.lorebookEditor.moveSectionDown') }}
            </ui-tooltip>
            <div class="action-capsule-divider" />
            <ui-popconfirm
              :positive-text="t('common.delete')"
              :negative-text="t('common.cancel')"
              @positive-click="removeSection"
            >
              <template #trigger>
                <button type="button" class="action-capsule-btn is-danger">
                  <ui-icon :component="Trash2" />
                </button>
              </template>
              {{ t('components.lorebookEditor.confirmDeleteSection', { title: activeSection.title }) }}
            </ui-popconfirm>
          </div>
        </div>

        <!-- 模块内容滚动区 -->
        <div class="section-editor-scroll" :key="activeSection.index">
          <details class="links" v-if="backlinks.length">
            <summary>{{ t('worldCard.incoming',{n:backlinks.length}) }}</summary>
            <button type="button" v-for="index in backlinks" :key="index" @click="activeSectionIndex=index">
              {{ visibleSections[index].title }}
            </button>
          </details>
          <!-- 设定要素卡片流 (Cardified Property Inspector) -->
          <div v-if="activeFields.length" class="field-editor">
            <div class="subsection-heading">
              <div class="subsection-title-wrap">
                <ui-icon :component="SlidersHorizontal" class="subsection-icon" />
                <span class="subsection-title">{{ t('components.lorebookEditor.structuredFields') }}</span>
                <span class="subsection-badge">{{ t('components.lorebookEditor.fieldCount',{ count:activeFields.length }) }}</span>
              </div>
              <ui-button
                v-if="!activeSection.legacy"
                size="tiny"
                secondary
                type="primary"
                class="add-field-btn"
                @click="appendField"
              >
                <template #icon><ui-icon :component="Plus" /></template>
                {{ t('components.lorebookEditor.addField') }}
              </ui-button>
            </div>

            <div class="property-cards-grid">
              <div
                v-for="field in activeFields"
                :key="field.lineIndex"
                :data-property="field.lineIndex"
                class="field-row property-card"
              >
                <div class="property-card-header">
                  <div class="property-label-pill">
                    <span class="property-label-dot" />
                    <input
                      :value="field.spec.name"
                      class="property-label-input"
                      :placeholder="t('components.lorebookEditor.fieldLabelPlaceholder')"
                      :aria-label="t('components.lorebookEditor.fieldLabelPlaceholder')"
                      @change="e => renameField(field.lineIndex, (e.target as HTMLInputElement))"
                    />
                    <span class="sr-only">{{ field.label }}</span>
                  </div>
                  <div class="property-card-actions">
                    <ui-tooltip trigger="hover">
                      <template #trigger>
                        <button
                          type="button"
                          class="property-card-del-btn"
                          :aria-label="t('common.delete')"
                          @click="removeField(field.lineIndex)"
                        >
                          <ui-icon :component="Trash2" />
                        </button>
                      </template>
                      {{ t('common.delete') }}
                    </ui-tooltip>
                  </div>
                </div>
                <div class="property-card-body">
                  <WorldProperty :key="activeSection.index" :field="field" :spec="field.spec"
                    :titles="links.titles" :active="activeSection.index"
                    @value="updateField(field.lineIndex,$event)" @label="updateFieldLabel(field.lineIndex,$event)"
                    @visit="activeSectionIndex=$event" />
                </div>
              </div>
            </div>
          </div>

          <!-- 深度自由纪事与自由文本区 (Lore Chronicle / Prose Area) -->
          <div class="prose-editor">
            <div class="subsection-heading prose-heading">
              <div class="subsection-title-wrap">
                <ui-icon :component="ScrollText" class="subsection-icon" />
                <span class="subsection-title">{{ activeFields.length ? t('components.lorebookEditor.additionalNotes') : t('components.lorebookEditor.sectionContent') }}</span>
              </div>
              <ui-button
                v-if="!activeFields.length && !activeSection.legacy"
                size="tiny"
                secondary
                type="primary"
                class="add-field-btn"
                @click="appendField"
              >
                <template #icon><ui-icon :component="Plus" /></template>
                {{ t('components.lorebookEditor.addField') }}
              </ui-button>
            </div>
            <div class="prose-card-wrap">
              <StudioSeamlessTextarea
                :value="activeProse"
                :autosize="{ minRows: activeFields.length ? 2 : 5, maxRows: 40 }"
                :placeholder="t('components.lorebookEditor.sectionContentPlaceholder')"
                class="section-prose-input"
                @update:value="updateSectionProse"
              />
            </div>
          </div>
        </div>
      </section>
    </div>

    <!-- 底部原始 Markdown 专家视图 -->
    <ui-collapse v-model:expanded-names="rawExpanded" class="raw-source-collapse">
      <ui-collapse-item name="raw-source">
        <template #header>
          <div class="raw-source-title">
            <ui-icon :component="FileText" />
            <span>{{ t('components.lorebookEditor.rawMarkdown') }}</span>
            <small>{{ t('components.lorebookEditor.rawMarkdownHint') }}</small>
          </div>
        </template>
        <ui-input
          :value="modelValue"
          type="textarea"
          :autosize="{ minRows: 7, maxRows: 18 }"
          :placeholder="t('components.lorebookEditor.worldviewPlaceholder')"
          class="raw-markdown-input"
          @update:value="emitValue"
        />
      </ui-collapse-item>
    </ui-collapse>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import {
  UiButton,
  UiCollapse,
  UiCollapseItem,
  UiDropdown,
  UiIcon,
  UiInput,
  UiPopconfirm,
  UiTooltip,
  type DropdownOption,
} from '@/components/controls';
import {
  ArrowDown,
  ArrowUp,
  FileText,
  Plus,
  ScrollText,
  SlidersHorizontal,
  Sparkles,
  Trash2,
} from '@lucide/vue';
import SeriesWorldDialog from './SeriesWorldDialog.vue';
import WorldRename from './WorldRename.vue';
import WorldProperty from './WorldProperty.vue';
import { cardBody, cardKinds, propertySpec, propertyLabel, worldLinks } from '@/utils/worldviewCards';
import StudioSeamlessTextarea from '../editors/StudioSeamlessTextarea.vue';
import {
  appendWorldviewSection,
  moveWorldviewSection,
  parseWorldviewFields,
  parseWorldviewMarkdown,
  removeWorldviewField,
  removeWorldviewSection,
  updateWorldviewField,
  updateWorldviewSection,
  type WorldviewSection,
} from '@/utils/worldviewMarkdown';

type SaveStatus = 'idle' | 'dirty' | 'saving' | 'saved' | 'error';
type TemplateKey = 'blank' | 'overview' | 'setting' | 'power' | 'economy' | 'society' | 'factions' | 'rules' | 'terms';

const RAIL_WIDTH_STORAGE_KEY = 'spark_worldview_rail_width_v1';
const MIN_RAIL_WIDTH = 160;
const MAX_RAIL_WIDTH = 340;
const DEFAULT_RAIL_WIDTH = 220;

const props = withDefaults(defineProps<{
  modelValue?: string;
  project?: string;
  saveStatus?: SaveStatus;
}>(), {
  modelValue: '',
  saveStatus: 'idle',
});

const emit = defineEmits<{
  'update:modelValue': [value: string];
  input: [value: string];
}>();

const { t } = useI18n();
const activeSectionIndex = ref(0);
const audit = ref<HTMLDetailsElement>();
const main = ref<HTMLElement>();
async function visitIssue(section:number,line:number) {
  if (audit.value) audit.value.open = false;
  activeSectionIndex.value = section;
  await nextTick();
  const field = main.value?.querySelector<HTMLSelectElement>('[data-property="'+line+'"] select');
  field?.focus({ preventScroll:true });
  field?.scrollIntoView({block:'nearest'});
}
const rawExpanded = ref<Array<string | number>>([]);

const railWidth = ref(DEFAULT_RAIL_WIDTH);
const isResizingRail = ref(false);
let startX = 0;
let startWidth = 0;

function loadRailWidth() {
  try {
    const saved = localStorage.getItem(RAIL_WIDTH_STORAGE_KEY);
    if (saved) {
      const parsed = Number(saved);
      if (!isNaN(parsed) && parsed >= MIN_RAIL_WIDTH && parsed <= MAX_RAIL_WIDTH) {
        railWidth.value = parsed;
      }
    }
  } catch {
    // ignore
  }
}

function persistRailWidth() {
  try {
    localStorage.setItem(RAIL_WIDTH_STORAGE_KEY, String(railWidth.value));
  } catch {
    // ignore
  }
}

function onResizerMouseDown(e: MouseEvent) {
  if (e.button !== 0) return;
  e.preventDefault();
  e.stopPropagation();

  isResizingRail.value = true;
  startX = e.clientX;
  startWidth = railWidth.value;

  window.addEventListener('mousemove', onResizerMouseMove);
  window.addEventListener('mouseup', onResizerMouseUp);
  document.body.style.cursor = 'col-resize';
  document.body.style.userSelect = 'none';
}

function onResizerMouseMove(e: MouseEvent) {
  if (!isResizingRail.value) return;
  const delta = e.clientX - startX;
  const nextWidth = Math.max(MIN_RAIL_WIDTH, Math.min(MAX_RAIL_WIDTH, startWidth + delta));
  railWidth.value = nextWidth;
}

function onResizerMouseUp() {
  if (!isResizingRail.value) return;
  isResizingRail.value = false;
  window.removeEventListener('mousemove', onResizerMouseMove);
  window.removeEventListener('mouseup', onResizerMouseUp);
  document.body.style.cursor = '';
  document.body.style.userSelect = '';
  persistRailWidth();
}

function onResizerDblClick() {
  railWidth.value = DEFAULT_RAIL_WIDTH;
  persistRailWidth();
}

onMounted(() => {
  loadRailWidth();
});

onBeforeUnmount(() => {
  window.removeEventListener('mousemove', onResizerMouseMove);
  window.removeEventListener('mouseup', onResizerMouseUp);
});

const parsedDocument = computed(() => parseWorldviewMarkdown(props.modelValue));
const visibleSections = computed(() => parsedDocument.value.sections);
const activeSection = computed(() => visibleSections.value[activeSectionIndex.value] || visibleSections.value[0]);
const movableSectionIndexes = computed(() => visibleSections.value.filter(section => !section.legacy).map(section => section.index));
const movableSectionPosition = computed(() => movableSectionIndexes.value.indexOf(activeSectionIndex.value));
const canMoveUp = computed(() => movableSectionPosition.value > 0);
const canMoveDown = computed(() => (
  movableSectionPosition.value >= 0
  && movableSectionPosition.value < movableSectionIndexes.value.length - 1
));
const activeFields = computed(() => activeSection.value?.legacy
  ? []
  : parseWorldviewFields(activeSection.value?.body || '').map(field=>({...field,spec:propertySpec(field.label)})));
const links = computed(() => worldLinks(visibleSections.value));
const references = computed(() => {
  const current=activeSection.value;
  if (!current || links.value.titles.get(current.title) !== current.index) return [];
  return links.value.incoming.get(current.title) ?? [];
});
const backlinks = computed(() => [...new Set(references.value.map(ref => ref.section))]);
const activeProse = computed(() => {
  const fieldLines = new Set(activeFields.value.map(field => field.lineIndex));
  return String(activeSection.value?.body || '')
    .split('\n')
    .filter((_, index) => !fieldLines.has(index))
    .join('\n')
    .replace(/^\s+|\s+$/g, '');
});

const templateKeys: TemplateKey[] = ['blank', 'overview', 'setting', 'power', 'economy', 'society', 'factions', 'rules', 'terms'];
const templateOptions = computed<DropdownOption[]>(() => [
  { key:'cards', label:t('worldCard.title'), children:cardKinds.map(key=>({key,label:t('worldCard.'+key)})) },
  ...templateKeys.map(key=>({key,label:t('components.lorebookEditor.moduleTemplates.'+key+'.title')})),
]);

const saveStatusLabel = computed(() => t(`components.lorebookEditor.saveStates.${props.saveStatus}`));

const activeSectionCharCount = computed(() => {
  return (activeSection.value?.body || '').replace(/\s+/g, '').length;
});

const activeSectionMetaText = computed(() => {
  if (activeSection.value?.legacy) {
    return t('components.lorebookEditor.legacySectionHint');
  }
  const fieldCount = activeFields.value.length;
  const chars = activeSectionCharCount.value;
  const label = 'components.lorebookEditor.';
  return [fieldCount ? t(label+'fieldCount',{count:fieldCount}) : '', chars
    ? t(label+'characterCount',{count:chars}) : t(label+'emptySection')].filter(Boolean).join(' · ');
});

function formatIndex(index: number): string {
  return String(index).padStart(2, '0');
}

watch(visibleSections, sections => {
  if (activeSectionIndex.value >= sections.length) {
    activeSectionIndex.value = Math.max(0, sections.length - 1);
  }
});

function emitValue(value: string) {
  emit('update:modelValue', value);
  emit('input', value);
}

function sectionSummary(section: WorldviewSection): string {
  if (section.legacy) return t('components.lorebookEditor.legacySectionSummary');
  const fields = parseWorldviewFields(section.body);
  if (fields.length) return t('components.lorebookEditor.fieldCount', { count: fields.length });
  const characters = section.body.replace(/\s+/g, '').length;
  return characters
    ? t('components.lorebookEditor.characterCount', { count: characters })
    : t('components.lorebookEditor.emptySection');
}

function updateSectionTitle(title: string) {
  emitValue(updateWorldviewSection(props.modelValue, activeSectionIndex.value, { title }));
}

function renameField(lineIndex: number, input: HTMLInputElement) {
  const field = activeFields.value.find(item=>item.lineIndex===lineIndex);
  if (!field) return;
  const name = input.value.trim();
  if (!name || /[：:]/.test(name)) {
    input.value = field.spec.name;
    return;
  }
  updateFieldLabel(lineIndex,propertyLabel({...field.spec,name}));
}

function updateFieldLabel(lineIndex: number, label: string) {
  if (!activeSection.value) return;
  const body = updateWorldviewField(activeSection.value.body, lineIndex, { label });
  emitValue(updateWorldviewSection(props.modelValue, activeSectionIndex.value, { body }));
}

function updateField(lineIndex: number, value: string) {
  if (!activeSection.value) return;
  const body = updateWorldviewField(activeSection.value.body, lineIndex, { value });
  emitValue(updateWorldviewSection(props.modelValue, activeSectionIndex.value, { body }));
}

function removeField(lineIndex: number) {
  if (!activeSection.value) return;
  const body = removeWorldviewField(activeSection.value.body, lineIndex);
  emitValue(updateWorldviewSection(props.modelValue, activeSectionIndex.value, { body }));
}

function updateSectionProse(prose: string) {
  if (!activeSection.value) return;
  if (activeSection.value.legacy) {
    emitValue(updateWorldviewSection(props.modelValue, activeSectionIndex.value, { body: prose }));
    return;
  }
  const fieldLines = activeFields.value.map(field => `- ${field.label}：${field.value ? ` ${field.value}` : ''}`);
  const body = [...fieldLines, prose.trim()].filter(Boolean).join('\n\n');
  emitValue(updateWorldviewSection(props.modelValue, activeSectionIndex.value, { body }));
}

function appendField() {
  if (!activeSection.value || activeSection.value.legacy) return;
  const nextLabel = t('components.lorebookEditor.newFieldLabel', { count: activeFields.value.length + 1 });
  const body = `${activeSection.value.body.trimEnd()}${activeSection.value.body.trim() ? '\n' : ''}- ${nextLabel}：`;
  emitValue(updateWorldviewSection(props.modelValue, activeSectionIndex.value, { body }));
}

function addTemplateSection(rawKey: string | number) {
  const kind = cardKinds.find(value=>value===rawKey);
  if (kind) {
    const base = t('worldCard.'+kind);
    let title = base;
    for (let n = 2; links.value.titles.has(title); n++) title = base+' '+n;
    const body = cardBody(kind, key=>t(key));
    const next = appendWorldviewSection(props.modelValue,title,body);
    emitValue(next);
    activeSectionIndex.value = parseWorldviewMarkdown(next).sections.length - 1;
    return;
  }
  const key = String(rawKey) as TemplateKey;
  const title = t(`components.lorebookEditor.moduleTemplates.${key}.title`);
  const fields = t(`components.lorebookEditor.moduleTemplates.${key}.fields`);
  const body = fields === `components.lorebookEditor.moduleTemplates.${key}.fields` ? '' : fields;
  const next = appendWorldviewSection(props.modelValue, title, body);
  emitValue(next);
  activeSectionIndex.value = parseWorldviewMarkdown(next).sections.length - 1;
}

function moveSection(direction: -1 | 1) {
  const next = moveWorldviewSection(props.modelValue, activeSectionIndex.value, direction);
  if (next === props.modelValue) return;
  emitValue(next);
  activeSectionIndex.value = movableSectionIndexes.value[movableSectionPosition.value + direction] ?? activeSectionIndex.value;
}

function removeSection() {
  const next = removeWorldviewSection(props.modelValue, activeSectionIndex.value);
  emitValue(next);
  activeSectionIndex.value = Math.max(0, activeSectionIndex.value - 1);
}
</script>

<style scoped>
.worldview-workbench {
  display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto;
  width: 100%;
  height: 100%;
  min-height: 0;
  overflow: hidden;
 background:var(--paper);
}

/* ==========================================================================
   顶部工具栏 (Header Toolbar)
   ========================================================================== */
.workbench-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 48px;
  padding: 8px 16px;
  border-bottom: 1px solid var(--spark-border);
  background: color-mix(in srgb, var(--spark-panel-bg), var(--spark-bg) 20%);
}

.workbench-summary {
  display: flex;
  align-items: center;
  gap: 10px;
}

.workbench-brand-icon {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  border-radius: 6px;
  background: color-mix(in srgb, var(--spark-primary) 15%, transparent);
  color: var(--spark-primary);
  font-size: 14px;
}

.workbench-title-group {
  display: flex;
  align-items: center;
  gap: 8px;
}

.workbench-title {
  color: var(--spark-text);
  font-size: var(--spark-fs-sm, 13px);
  font-weight: 700;
  letter-spacing: 0.02em;
}

.section-count-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 7px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--spark-text-muted) 15%, transparent);
  color: var(--spark-text-muted);
  font-size: var(--spark-fs-3xs, 10px);
  font-weight: 600;
}

.workbench-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.save-state-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 9px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--spark-bg), var(--spark-panel-bg) 60%);
  border: 1px solid var(--spark-border);
  font-size: var(--spark-fs-3xs, 11px);
  font-weight: 500;
  color: var(--spark-text-muted);
}

.save-state-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--spark-text-muted);
  transition: background-color 0.2s ease;
}

.save-state-pill.is-dirty .save-state-dot,
.save-state-pill.is-saving .save-state-dot {
  background: var(--spark-warning, #d99a2b);
  box-shadow: 0 0 6px var(--spark-warning, #d99a2b);
}

.save-state-pill.is-saved .save-state-dot {
  background: var(--spark-success, #2e9b62);
  box-shadow: 0 0 6px var(--spark-success, #2e9b62);
}

.save-state-pill.is-error .save-state-dot {
  background: var(--spark-danger, #d84c4c);
  box-shadow: 0 0 6px var(--spark-danger, #d84c4c);
}

.add-module-btn {
  font-weight: 600;
}

/* ==========================================================================
   主体布局 (Main Workbench Grid)
   ========================================================================== */
.workbench-main {
  display: grid;
  grid-template-columns: max-content minmax(0, 1fr);
  min-height: 0;
  overflow: hidden;
}

/* ==========================================================================
   左侧导航轨 (The Atlas Navigator Rail)
   ========================================================================== */
.section-rail {
  display: flex;
  flex-direction: column;
  min-width: 0;
  width: 100%;
  background:var(--paper);
  overflow-y: auto;
  overflow-x: hidden;
}

.section-rail-header{font-size:14px;color:var(--spark-text-muted);padding:18px 16px 8px}
.section-rail-list{padding:0 9px 18px}
.section-nav-item{display:flex;position:relative;align-items:baseline;text-align:left;width:100%;gap:14px;padding:13px 11px;border-bottom:1px solid var(--spark-border);color:var(--ink)}
.section-nav-index-num{font:italic 17px Georgia;color:var(--spark-primary)}
.section-nav-copy{min-width:0;display:grid;gap:3px}
.section-nav-title{font-size:16px;font-weight:400;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.section-nav-meta{font-size:13px;color:var(--spark-text-muted)}
.section-nav-item:is(:hover,.active){background:linear-gradient(110deg,var(--soft),transparent);color:var(--spark-primary)}
.section-nav-item.active:after{content:'';position:absolute;bottom:-1px;height:3px;width:85%;background:currentColor;clip-path:polygon(0 70%,45% 10%,100% 50%,16% 88%);animation:paper-draw .4s var(--ease-paper)}
.workbench-resizer {
  position: relative;
  width: 1px;
  height: 100%;
  cursor: col-resize;
  background: var(--spark-border);
  z-index: 10;
  user-select: none;
  transition: background-color 0.18s ease, box-shadow 0.18s ease;
}

.workbench-resizer::before {
  content: '';
  position: absolute;
  top: 0;
  bottom: 0;
  left: -4px;
  right: -4px;
  cursor: col-resize;
}

.workbench-resizer:hover,
.workbench-resizer.is-active {
  background: var(--spark-primary);
  box-shadow: 0 0 6px var(--spark-primary);
}

/* ==========================================================================
   右侧工作台画布 (Inspector & Canvas)
   ========================================================================== */
.section-editor {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  overflow: hidden;
  background: var(--spark-bg);
}

.section-editor-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  min-height: 64px;
  padding: 12px 20px;
  border-bottom: 1px solid var(--spark-border);
  background: var(--spark-panel-bg);
}

.section-heading-copy {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
  flex: 1;
}

.section-title-wrap {
  display: flex;
  align-items: center;
}

.section-title-hero-input {
  min-width: 0;
  width: 100%;
  max-width: 480px;
  padding: 2px 0;
  border: none;
  border-bottom: 1px solid transparent;
  background: transparent;
  color: var(--spark-text);
  font-family: var(--spark-font, inherit);
  font-size: 18px;
  font-weight: 750;
  outline: none;
  transition: border-color 0.2s ease;
}

.section-title-hero-input:focus {
  border-bottom-color: var(--spark-primary);
}

.section-title-hero-input::placeholder {
  color: var(--spark-text-muted);
  font-weight: 500;
  opacity: 0.6;
}

.section-title-hero-text {
  font-size: 18px;
  font-weight: 750;
  color: var(--spark-text);
}

.section-hint-text {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 0;
  color: var(--spark-text-muted);
  font-size: var(--spark-fs-xs, 12px);
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.hint-meta-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--spark-primary);
  flex-shrink: 0;
}

.section-header-actions-capsule {
  display: flex;
  align-items: center;
  padding: 3px 4px;
  border-radius: 8px;
  border: 1px solid var(--spark-border);
  background: color-mix(in srgb, var(--spark-panel-bg), var(--spark-bg) 40%);
  gap: 2px;
  flex-shrink: 0;
}

.action-capsule-btn {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--spark-text-muted);
  font-size: 14px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.action-capsule-btn:not(:disabled):hover {
  color: var(--spark-text);
  background: color-mix(in srgb, var(--spark-text-muted) 16%, transparent);
}

.action-capsule-btn:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}

.action-capsule-btn.is-danger:not(:disabled):hover {
  color: var(--spark-danger, #ff5555);
  background: color-mix(in srgb, var(--spark-danger, #ff5555) 15%, transparent);
}

.action-capsule-divider {
  width: 1px;
  height: 16px;
  background: var(--spark-border);
  margin: 0 2px;
}

/* ==========================================================================
   内容滚动区与设定要素卡片 (Inspector Body & Cards)
   ========================================================================== */
.section-editor-scroll {
  flex: 1;
  min-height: 0;
  padding: 16px 20px 24px;
  overflow-y: auto;
}

.field-editor,
.prose-editor {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.field-editor + .prose-editor {
  margin-top: 20px;
  padding-top: 20px;
  border-top: 1px solid var(--spark-border);
}

.subsection-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.subsection-title-wrap {
  display: flex;
  align-items: center;
  gap: 6px;
}

.subsection-icon {
  font-size: 14px;
  color: var(--spark-primary);
}

.subsection-title {
  color: var(--spark-text);
  font-size: var(--spark-fs-xs, 12px);
  font-weight: 700;
  letter-spacing: 0.02em;
}

.subsection-badge {
  display: inline-block;
  padding: 1px 6px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--spark-primary) 15%, transparent);
  color: var(--spark-primary);
  font-size: 10px;
  font-weight: 600;
}

.add-field-btn {
  font-weight: 600;
}

.property-cards-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
  gap: 12px;
}

.property-card {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid var(--spark-border);
  background: var(--spark-panel-bg);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
  transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
}

.property-card:hover,
.property-card:focus-within {
  border-color: color-mix(in srgb, var(--spark-primary) 40%, var(--spark-border));
  box-shadow: 0 4px 14px color-mix(in srgb, var(--spark-primary) 8%, transparent);
}

.property-card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.property-label-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 8px;
  border-radius: 4px;
  background: color-mix(in srgb, var(--spark-text-muted) 10%, transparent);
  border: 1px solid transparent;
  transition: border-color 0.18s ease, background-color 0.18s ease;
}

.property-label-pill:hover,
.property-label-pill:focus-within {
  border-color: color-mix(in srgb, var(--spark-primary) 30%, var(--spark-border));
  background: color-mix(in srgb, var(--spark-primary) 8%, transparent);
}

.property-label-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--spark-primary);
  flex-shrink: 0;
}

.property-label-input {
  border: none;
  background: transparent;
  color: var(--spark-text);
  font-family: inherit;
  font-size: var(--spark-fs-xs, 12px);
  font-weight: 650;
  outline: none;
  padding: 0;
  width: auto;
  min-width: 60px;
  max-width: 200px;
}

.property-label-input::placeholder {
  color: var(--spark-text-muted);
  font-weight: normal;
  opacity: 0.5;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

.property-card-actions {
  display: flex;
  align-items: center;
  opacity: 0.6;
  transition: opacity 0.15s ease;
}

.property-card:hover .property-card-actions,
.property-card:focus-within .property-card-actions {
  opacity: 1;
}

.property-card-del-btn {
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: var(--spark-text-muted);
  font-size: 13px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.property-card-del-btn:hover {
  color: var(--spark-danger, #ff5555);
  background: color-mix(in srgb, var(--spark-danger, #ff5555) 15%, transparent);
}

.property-card-body :deep(.ui-input) {
  border: 1px solid var(--spark-border) !important;
  border-radius: 6px !important;
  background: var(--spark-bg) !important;
  transition: all 0.18s ease;
}

.property-card-body :deep(.ui-input:hover) {
  border-color: var(--spark-border-hover) !important;
}

.property-card-body :deep(.ui-input.ui-input--focus) {
  border-color: var(--spark-primary) !important;
  box-shadow: 0 0 0 2px color-mix(in srgb, var(--spark-primary) 20%, transparent) !important;
}

.property-card-body :deep(.ui-input__textarea-el) {
  font-size: var(--spark-fs-xs, 12px);
  line-height: 1.6;
}

.prose-card-wrap {
  padding: 2px;
}

.section-prose-input :deep(.ui-input) {
  border: 1px solid var(--spark-border) !important;
  border-radius: 8px !important;
  background: var(--spark-panel-bg) !important;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
}

.section-prose-input :deep(.ui-input:hover) {
  border-color: var(--spark-border-hover) !important;
}

.section-prose-input :deep(.ui-input.ui-input--focus) {
  border-color: var(--spark-primary) !important;
  box-shadow: 0 0 0 2px color-mix(in srgb, var(--spark-primary) 20%, transparent) !important;
}

/* ==========================================================================
   原始 Markdown 抽屉 (Raw Markdown)
   ========================================================================== */
.raw-source-collapse {
  padding: 0 16px;
  border-top: 1px solid var(--spark-border);
  background: color-mix(in srgb, var(--spark-panel-bg), var(--spark-bg) 20%);
}

.raw-source-collapse :deep(.ui-collapse-item__header) {
  min-height: 38px;
  padding: 0 !important;
}

.raw-source-collapse :deep(.ui-collapse-item__content-inner) {
  padding: 0 0 12px !important;
}

.raw-source-title {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  font-size: var(--spark-fs-xs, 12px);
  color: var(--spark-text-muted);
  font-weight: 600;
}

.raw-source-title small {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: normal;
  opacity: 0.7;
}

.raw-markdown-input :deep(.ui-input__textarea-el) {
  font-family: var(--spark-mono, monospace);
  font-size: var(--spark-fs-xs, 12px);
  line-height: 1.6;
}

@media (max-width: 720px) {
  .workbench-toolbar {
    flex-wrap:wrap;
    padding: 6px 10px;
  }

  .workbench-brand-icon,
  .section-count-badge,
  .save-state-pill:not(.is-error) {
    display: none;
  }

  .workbench-main {
    grid-template-columns: minmax(0, 1fr) !important;
    grid-template-rows: auto minmax(0, 1fr);
  }

  .section-rail { overflow:visible; }
  .section-rail-header,.section-nav-meta { display:none; }
  .section-rail-list { display:flex; gap:4px; overflow-x:auto; padding:0 6px 4px; }
  .section-nav-item { flex:0 0 auto; width:auto; max-width:70vw; padding-block:10px; gap:6px; }
  .property-card-del-btn { width:34px; height:34px; }

  .workbench-resizer {
    display: none;
  }

  .section-editor-header {
    padding: 10px 12px;
  }

  .section-hint-text {
    display: none;
  }

  .property-cards-grid {
    grid-template-columns: 1fr;
  }
}

.worldview-workbench.auditing { grid-template-rows:auto auto minmax(0,1fr) auto; }
.world-audit { flex:none; max-height:28dvh; overflow:auto; padding:6px 14px; color:var(--spark-revision-mark);
  border-block-end:1px dashed var(--spark-revision-rule); background:linear-gradient(105deg,var(--spark-revision-wash),transparent); }
.world-audit summary {cursor:pointer; padding-block:4px}
.world-audit button {width:100%; color:inherit; font:inherit; text-align:start; cursor:pointer; padding:8px; overflow-wrap:anywhere;
  border:0; border-top:1px solid var(--spark-revision-rule); background:none}
.world-audit button:hover {background:var(--spark-revision-wash)}
.world-audit small {display:block; color:var(--spark-text-muted)}
.links {margin-bottom:14px; color:var(--spark-revision-mark); overflow-wrap:anywhere}
.links summary {cursor:pointer}
.links button {cursor:pointer; border:none; padding:7px 12px; color:inherit; font:inherit; background:linear-gradient(110deg,var(--spark-revision-wash),transparent)}
.workbench-toolbar{background:var(--paper);padding-inline:12px;border-block:1px solid var(--spark-border)}
.section-editor-scroll,.section-editor-header,.section-editor{background:var(--paper)}
.section-editor-header{padding:20px 5% 16px}
.section-editor-scroll{padding:16px 5%}
.section-title-hero-input{font-size:26px;font-weight:400}
.section-header-actions-capsule,.action-capsule-btn,.property-card{box-shadow:none;background:transparent}
.section-prose-input :deep(textarea){font-size:18px;line-height:2}
</style>
